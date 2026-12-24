"""Build a selected, offline debug WebView with the Android SDK. The task stays on the host."""
from pathlib import Path
import hashlib
import json
import os
import secrets
import shutil
from tempfile import TemporaryDirectory
from xml.sax.saxutils import quoteattr
import zipfile

from .patches import apply_extensions
from .local_web import local_site, stage_local_site
from .assets import atomic_bytes, digest, note, run_command, sdk_root, verify_asset
from .mobilegym import mobilegym_site, theme_files
from .scale_web import scale_site
from .scale_freeze import freeze_scale, frozen_photos


def sdk_paths():
    sdk = sdk_root()
    platform = os.getenv('MTB_ANDROID_API', '36')
    jar = sdk / 'platforms' / ('android-' + platform) / 'android.jar'
    tools = sdk / 'build-tools' / os.getenv('MTB_BUILD_TOOLS', '36.0.0')
    if not jar.is_file() or not tools.is_dir():
        raise RuntimeError(f'Need {jar} and {tools} (MTB_ANDROID_API and MTB_BUILD_TOOLS can override).')
    return jar, tools


def sdk_executable(folder, name):
    for suffix in ('', '.exe', '.bat'):
        candidate = folder / (name + suffix)
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(str(folder / name))


def compile_apk(base, package, label, java, destination):
    jar, tools = sdk_paths()
    source = base / 'Sample.java'
    source.write_text(java, encoding='utf-8')
    manifest = base / 'AndroidManifest.xml'
    manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
              package="{package}" android:versionCode="1" android:versionName="0.1">
          <uses-sdk android:minSdkVersion="33" android:targetSdkVersion="33"/>
          <application android:label={quoteattr(label)} android:allowBackup="false"
                 android:debuggable="true" android:theme="@android:style/Theme.Material.Light.NoActionBar">
            <activity android:name="org.mtb.probe.Sample" android:exported="true"
                      android:launchMode="singleTask" android:screenOrientation="portrait">
              <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
              </intent-filter>
            </activity>
          </application>
        </manifest>''', encoding='utf-8')
    classes = base / 'classes'
    classes.mkdir()
    run_command(['javac', '-encoding', 'UTF-8', '-source', '8', '-target', '8',
                 '-bootclasspath', jar, '-d', classes, source])
    run_command([sdk_executable(tools, 'd8'), '--min-api', 33, '--lib', jar, '--output', base,
                 *sorted(classes.rglob('*.class'))])
    run_command([sdk_executable(tools, 'aapt2'), 'link', '-I', jar, '--manifest', manifest,
                 '-A', base / 'assets', '-o', base / 'raw.apk'])
    # All paths below are private intermediates of this temporary build.
    with zipfile.ZipFile(base / 'raw.apk', 'a') as apk:
        apk.write(base / 'classes.dex', 'classes.dex')
    run_command([sdk_executable(tools, 'zipalign'), '4', base / 'raw.apk', base / 'aligned.apk'])
    (base / 'raw.apk').unlink()
    password = secrets.token_hex(16)
    key = base / 'temp.p12'
    run_command(['keytool', '-genkeypair', '-keystore', key, '-storepass', password, '-alias',
                 'local', '-dname', 'CN=MTB local debug', '-keyalg', 'RSA', '-validity', 3650])
    signer = sdk_executable(tools, 'apksigner')
    run_command([signer, 'sign', '--ks', key, '--ks-pass', 'pass:' + password,
                 '--out', destination, base / 'aligned.apk'])
    run_command([signer, 'verify', destination])


def mai_probe(template, plan, files):
    script = verify_asset(files['trajectory'], plan['files']['trajectory'])
    if digest(script) != '305e494d08bd459bcc9d0ccdd3c29a7570bea3a135c787985a94540d41ce9a43':
        raise ValueError('Unreviewed MAI trajectory script')
    return template.replace('__MAI_TRAJECTORY__', script.read_text(encoding='utf-8'))


def build_web(plan, files, cache, templates, offline, mg_source, cert_pin=None):
    driver = plan['driver']
    if 'initializer' in plan and driver in ('mobilegym', 'local_web'):  # initializer
        templates = dict(templates, java=templates['initializer_java'])  # initializer
    probe = mai_probe(templates[driver], plan, files) if driver == 'maigym' else templates[driver]
    identity = [plan['package'], plan['name'], plan['version'], plan['files'].get('html'),
                templates['java'], probe]
    if driver == 'scale_web':
        root = freeze_scale(plan, templates['scale_pages'][plan['ref']], cache, mg_source, offline, cert_pin)
        site = scale_site(plan, root, files)
        site.update(frozen_photos(cache, templates['scale_media'][plan['ref']], offline, mg_source, root))
        probe = probe.replace('__APP_ID__', plan['ref']).replace('__SCALE_FIELDS__', json.dumps(plan['queries']))
        identity[-1] = probe
        identity.append({name: hashlib.sha256(data).hexdigest() for name, data in site.items()})
    if driver == 'local_web':  # local-web
        site = local_site(plan, templates)  # local-web
        probe = probe.replace('__APP_ID__', plan['ref'])  # local-web
        identity[-1] = probe  # local-web
        identity.append(plan['local_files'])  # local-web
    if driver == 'mobilegym':
        family = plan.get('gym_family')
        if plan['ref'] == 'alipay' and not family:
            inputs = templates['alipay']
        else:
            ref = plan['ref']
            if family:
                config = {**templates['gyms'], **templates['gyms'][family]}
            else:
                config = templates['single']
            if ref == 'theme_store':
                config = {**config, **templates['themes']}
            app = config['apps'][ref]
            probe = config['probe'].replace('__APP_ID__', ref)
            if 'initializer' in plan:  # initializer
                probe = probe.replace('registered: Object.keys(state.apps), app,',  # initializer
                                      'registered: Object.keys(state.apps), app, provider: state.os.providers?.[id],')  # initializer
            identity[-1] = probe
            entry = config['entry.tsx'].replace('__APP_ID__', ref).replace('__COMPONENT__', app['component'])
            inputs = {k: config[k] for k in ('package.json', 'package-lock.json', 'build.mjs')}
            inputs.update({'entry.tsx': entry, 'directory': app['directory'],
                           'inventory': {'base': config['base'], 'blobs': {**config['common'], **app['blobs']}}})
            if family:
                inputs.update(family=family, optional=app['optional'])
            if ref == 'theme_store':
                inputs['themes'] = config['files']
        if 'extensions' in plan:  # local-extension
            inputs = dict(inputs, extensions=plan['extensions'])  # local-extension
        identity.append(inputs)
    if 'extensions' in plan and driver != 'mobilegym':  # local-extension
        identity.append(plan['extensions'])  # local-extension
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    out = cache / 'built' / key
    marker = out / 'sha256'
    target = out / 'local.apk'
    if marker.is_file():
        if not target.is_file() or digest(target) != marker.read_text(encoding='ascii'):
            raise ValueError(f'Local WebView cache mismatch. Check or remove {out}')
        return target
    out.mkdir(parents=True, exist_ok=True)
    note('Building ' + plan['id'])
    with TemporaryDirectory(dir=out) as work:
        base = Path(work)
        assets = base / 'assets'
        assets.mkdir()
        if driver == 'scale_web':
            for name, data in site.items():
                path = assets / 'site' / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(data)
        elif driver == 'local_web':  # local-web
            stage_local_site(assets / 'site', site)  # local-web
        elif driver == 'maigym':
            (assets / 'site').mkdir()
            shutil.copyfile(files['html'], assets / 'site/index.html')
        else:
            stage = base / 'mobilegym'
            stage.mkdir()
            shutil.move(mobilegym_site(inputs, stage, cache, offline, mg_source), assets / 'site')
            if 'themes' in inputs:
                theme_files(assets / 'site', inputs['themes'], cache, offline)
        if driver != 'mobilegym':  # local-extension
            apply_extensions(plan, assets / 'site')  # local-extension
        (assets / 'probe.txt').write_text(probe, encoding='utf-8')
        built = base / 'debug.apk'
        compile_apk(base, plan['package'], plan['name'], templates['java'], built)
        os.replace(built, target)
        atomic_bytes(marker, digest(target).encode('ascii'))
    return target
