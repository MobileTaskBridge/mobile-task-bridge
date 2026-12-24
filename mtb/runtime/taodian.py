"""Build and inspect the pinned MobileWorld Taodian H5 client in an isolated WebView."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from .assets import atomic_bytes, digest, get_asset, note
from .webbuild import compile_apk


TAODIAN_REVISION = 'a2f25aaf3907946ebc8a093bfab1f4c974675eff'
TAODIAN_SOURCE = {
    'url': 'https://codeload.github.com/qykong/mall_fork/tar.gz/' + TAODIAN_REVISION,
    'size': 9556276,
    'sha256': '2b9d4f258098f565d5f5d898faeb8525fa275e0ccaa9e2855e0e8cf8c579b845',
}
TAODIAN_LOCK = '4c2938d3d2812d393453ee190d92f9305aa02b601ec30e2b0b2d0ce0167f040a'
TAODIAN_CONFIG = {'requireLogin': False, 'defaultUserId': 'mashu001', 'showSplashAd': False, 'mockOrders': []}


def taodian_replace(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError('Unexpected Taodian source or WebView template')
    return text.replace(anchor, replacement)


def taodian_configure(project):
    # Keep config reads on the local origin. The offline host has no SMS or order callback service.
    for name in ('configReader.js', 'hostServices.js'):
        script = project / 'src/utils' / name
        code = taodian_replace(script.read_text(encoding='utf-8'),
                               "const HOST_BASE_URL = 'http://10.0.2.2:6800'",
                               "const HOST_BASE_URL = 'https://appassets.androidplatform.net'")
        script.write_bytes(code.encode())
    # MobileWorld auto-login clears and reseeds the whole basket on every launch.
    # Run that operation once per fresh WebView profile, including after an explicit reset.
    script = project / 'src/utils/http.js'
    code = taodian_replace(script.read_text(encoding='utf-8'),
                           'const addedCount = mockData.cartManager.addAllProductsToCart()',
                           """let addedCount = 0
      if (localStorage.getItem('mtb.taodian.profile') === null) {
        addedCount = mockData.cartManager.addAllProductsToCart()
        const bytes = crypto.getRandomValues(new Uint8Array(16))
        localStorage.setItem('mtb.taodian.profile', Array.from(bytes, b => b.toString(16).padStart(2, '0')).join(''))
      }""")
    script.write_bytes(code.encode())


def taodian_tree(root):
    h = hashlib.sha256()
    for entry in sorted(root.rglob('*')):
        if entry.is_symlink():
            raise ValueError('Unexpected symlink in the Taodian build')
        if entry.is_file():
            h.update(entry.relative_to(root).as_posix().encode() + b'\0' + bytes.fromhex(digest(entry)))
    return h.hexdigest()

TAODIAN_TREE = 'a43069a3db197c586dd0a8d9889b7556f7be04b0203c19e60c2a76538503b6d8'


def taodian_unpack(source, project):
    # Never use extractall on an upstream tarball. No links, special files or registry overrides.
    with tarfile.open(source, 'r:gz') as archive:
        prefix = 'mall_fork-' + TAODIAN_REVISION
        for entry in archive:
            if entry.isdir():
                continue
            root, _, relative = entry.name.partition('/')
            if (root != prefix or not entry.isfile() or ':' in relative or '\\' in relative
                    or {'', '.', '..'} & set(relative.split('/'))):
                raise ValueError('Unsafe Taodian archive member')
            if relative == '.npmrc':
                continue
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(entry) as src, target.open('xb') as dst:
                shutil.copyfileobj(src, dst)


def taodian_compile(project, cache, offline):
    npm, node = shutil.which('npm'), shutil.which('node')
    if not npm or not node:
        raise RuntimeError('Taodian requires Node and npm on PATH. Tested with Node 24.11.1 and npm 11.11.')
    home = project.parent / 'home'
    home.mkdir()
    # Do not pass the developer's tokens or personal npm configuration to a third-party build.
    env = {k: v for k, v in os.environ.items()
           if k.upper() in ('PATH', 'LANG', 'LC_ALL', 'SYSTEMROOT', 'PATHEXT', 'COMSPEC')}
    npmrc = home / '.npmrc'
    npmrc.touch()
    env.update(CI='1', HOME=str(home), USERPROFILE=str(home), TMPDIR=str(home), TMP=str(home),
               TEMP=str(home), npm_config_userconfig=str(npmrc), npm_config_cache=str(cache / 'npm'))
    install = [npm, 'ci', '--ignore-scripts', '--legacy-peer-deps', '--no-audit', '--no-fund',
               '--registry=https://registry.npmjs.org/', '--offline' if offline else '--prefer-offline']
    build = [node, 'node_modules/@dcloudio/vite-plugin-uni/bin/uni.js', 'build']
    for command in (install, build):
        if command is build:
            env.update(NODE_ENV='production', npm_config_offline='true')
        result = subprocess.run(command, cwd=project, env=env, timeout=360, capture_output=True, check=False)
        if result.returncode:
            tail = (result.stderr or result.stdout).decode('utf-8', 'replace')[-1000:]
            raise RuntimeError(f'Taodian {Path(command[0]).name} failed: {tail}')
    site = project / 'dist/build/h5'
    if taodian_tree(site) != TAODIAN_TREE:
        raise ValueError('Unexpected Taodian H5 build. Check Node 24.11.1 and npm 11.11.0.')
    return site


def taodian_java(java):
    # Taodian uses the History API. Allow reads on local routes only and serve the local
    # index on a route reload. No network permission or executable input is added.
    java = taodian_replace(java, '''if (url == null || !(ORIGIN + "/index.html?bare=1").equals(
                    scaleWeb() ? url.split("#", 2)[0] : url)) return;''',
                            'if (url == null || !url.startsWith(ORIGIN + "/")) return;')
    java = taodian_replace(java, 'String mime = path.endsWith(".js") ?', '''if (path.equals("/") ||
                            (r.isForMainFrame() && path.startsWith("/pages/"))) path = "/index.html";
                    if (path.equals("/config/callback") && "GET".equals(r.getMethod()))
                        path = "/config/callback.json";
                    String mime = path.endsWith(".js") ?''')
    return taodian_replace(java, 'web.loadUrl(ORIGIN + "/index.html?bare=1");', 'web.loadUrl(ORIGIN + "/");')


def build_taodian(plan, cache, templates, offline):
    if (plan['id'] != 'mobileworld/mall' or plan['version'] != TAODIAN_REVISION
            or plan['package'] != 'org.mtb.mobileworld.taodian'):
        raise ValueError('Unexpected Taodian plan')
    lock = templates['taodian_lock'].encode()
    if hashlib.sha256(lock).hexdigest() != TAODIAN_LOCK:
        raise ValueError('Unexpected Taodian dependency lock')
    java = taodian_java(templates['java'])
    probe = templates['taodian']
    identity = [plan['package'], plan['name'], plan['version'], TAODIAN_LOCK, TAODIAN_TREE,
                TAODIAN_SOURCE, TAODIAN_CONFIG, java, probe]
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    out = cache / 'built' / key
    marker, target = out / 'sha256', out / 'local.apk'
    if marker.is_file():
        if not target.is_file() or digest(target) != marker.read_text(encoding='ascii'):
            raise ValueError(f'Taodian APK cache mismatch. Check or remove {out}')
        return target
    source = get_asset(TAODIAN_SOURCE, cache, offline)
    out.mkdir(parents=True, exist_ok=True)
    note('Building MobileWorld Taodian locally from the pinned web source...')
    with TemporaryDirectory(dir=out) as work:
        base = Path(work)
        project = base / 'project'
        project.mkdir()
        taodian_unpack(source, project)
        (project / 'package-lock.json').write_bytes(lock)
        taodian_configure(project)
        assets = base / 'assets'
        assets.mkdir()
        taodian_compile(project, cache, offline).rename(assets / 'site')
        (assets / 'site/config').mkdir()
        (assets / 'site/config/callback.json').write_bytes(json.dumps(TAODIAN_CONFIG).encode())
        (assets / 'probe.txt').write_bytes(probe.encode())
        built = base / 'debug.apk'
        compile_apk(base, plan['package'], plan['name'], java, built)
        os.replace(built, target)
        atomic_bytes(marker, digest(target).encode('ascii'))
    return target


def check_taodian_snapshot(plan, data):
    if (not isinstance(data, dict) or not data.get('epoch') or data.get('ref') != plan['ref']
            or not isinstance(data.get('profile'), str) or not re.fullmatch('[0-9a-f]{32}', data['profile'])
            or not isinstance(data.get('app'), dict) or set(data['app']) != {'cart'}):
        raise ValueError('Unexpected Taodian WebView or profile')
    cart = data['app']['cart']
    if (not isinstance(cart, dict)
            or any(not isinstance(k, str) or not re.fullmatch('[1-9][0-9]{0,11}', k)
                   or type(v) is not int or not 1 <= v < 2**53 for k, v in cart.items())):
        raise ValueError('Invalid Taodian cart')


def check_taodian_initial(data):
    check_taodian_snapshot({'ref': 'mall'}, data)
    expected = {str(n * 1000 + 1): 1 for n in range(1, 23) if n not in (8, 20)}
    if data['app']['cart'] != expected:
        raise ValueError('Taodian requires its initial cart with 20 different SKUs')
