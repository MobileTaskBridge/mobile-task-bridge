"""Build and test a portable local ZIP. No device or external service is used."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtb.catalog import VERSION
from mtb.samples import ADAPTER_GROUPS

NAME = f'mobile-task-bridge-{VERSION}'
MANIFEST = ROOT / 'tools/release-files.txt'
TOP = {'AGENTS.md', 'CLAUDE.md', 'LICENSE', 'NOTICE.md', 'README.md', 'README.zh-CN.md',
       'CONTRIBUTING.md', 'extensions/README.md', 'CITATION.cff', 'CHANGELOG.md'}
PREFIXES = ('mtb/', 'examples/', 'docs/', 'site/', '.agents/skills/mtb-build-task/',
            '.agents/skills/mtb-review-evaluator/', '.agents/skills/mtb-share-task/', 'community/')
TYPES = set('cff css gradle html java js json md mjs properties py svg tsx txt xml yaml'.split())


UI_IMAGES = {'docs/images/agent-prompt-en.png', 'docs/images/agent-prompt-zh.png'}
DEMO_MEDIA = {f'site/demo/{lang}.{ext}' for lang in ('en', 'zh') for ext in ('jpg', 'mp4')}

# The development and public checkouts have different ignore files. Generate
# this one from fixed rules so neither checkout can leak local paths into a ZIP.
PORTABLE_IGNORE = b"""# Local history, exports, drafts and private extensions
/out/
/extensions/*
!/extensions/README.md
.mtb-runs/
.mtb-cache/
/selection.json
/evidence*.json
/local-evidence.json
/setup.py
/evaluator.py
/judge.py
/initializer.py
/mobile-task.zip
/mobile-starter.zip

# Credentials, app builds and databases
.env
.env.*
!.env.example
*.jks
*.p12
*.apk
*.aab
*.jar
*.db
*.sqlite*
*.tar.gz

# Local tooling
.DS_Store
/.scratch/
.venv/
__pycache__/
*.py[cod]
node_modules/
.pytest_cache/
.ruff_cache/
"""


def verify_demo(name, payload):
    """Check the same pinned bytes for the portable ZIP and the static site."""
    approved = json.loads((ROOT / 'tools/fixtures/demos.json').read_bytes())
    valid = payload.startswith(b'\xff\xd8\xff') if name.endswith('.jpg') else payload[4:8] == b'ftyp'
    if (name not in DEMO_MEDIA or approved.keys() != DEMO_MEDIA or not valid
            or sha256(payload).hexdigest() != approved[name]):
        raise ValueError(f'Unreviewed demo asset {name}')


def inputs():
    paths = MANIFEST.read_text(encoding='utf-8').splitlines()
    if paths != sorted(set(paths)) or not TOP.issubset(paths):
        raise ValueError('Review the release manifest and required notices')
    for name in paths:
        path = ROOT / name
        if (name not in TOP and not name.startswith(PREFIXES) or '\\' in name
                or path.resolve() != path or not path.is_relative_to(ROOT)
                or name != path.relative_to(ROOT).as_posix()
                or name != 'LICENSE' and name not in UI_IMAGES | DEMO_MEDIA and path.suffix[1:] not in TYPES):
            raise ValueError(f'Unexpected release input {name}')
        payload = path.read_bytes()
        if name in DEMO_MEDIA:
            verify_demo(name, payload)
            yield name, payload
            continue
        if name in UI_IMAGES:
            approved = json.loads((ROOT / 'tools/fixtures/screens.json').read_bytes())
            if not payload.startswith(b'\x89PNG\r\n\x1a\n') or sha256(payload).hexdigest() != approved.get(name):
                raise ValueError(f'Unreviewed project screenshot {name}')
            yield name, payload
            continue
        text = payload.decode('utf-8')
        if '\x00' in text:
            raise ValueError(f'Binary content {name}')
        if name.endswith('.md') and not name.startswith('community/'):
            payload = portable_doc(name, text, paths).encode('utf-8')
        yield name, payload
    yield '.gitignore', PORTABLE_IGNORE


def portable_doc(name, text, paths):
    """Leave references to checkout-only material readable without broken local links."""
    def replace(match):
        image, label, url = match.groups()
        link = url.split('#')[0]
        if not link or '://' in link or link.startswith('mailto:'):
            return match.group()
        target = posixpath.normpath(posixpath.join(posixpath.dirname(name), link))
        if target in paths or any(p.startswith(target + '/') for p in paths):
            return match.group()
        if target.split('/')[0] not in {'studies', 'tests', 'tools', 'LOG.md'}:
            raise ValueError(f'Unresolved local link in {name}: {target}')
        if image:
            return ''
        return f'{label} (`{target}`)'

    if name == 'AGENTS.md':
        text = text.partition('\n## 继续探索时')[0]
    text = re.sub(r'(!?)\[([^\]\n]+)\]\(([^)\n]+)\)', replace, text)
    return text.rstrip() + '\n'


def build():
    stream = BytesIO()
    with ZipFile(stream, 'w') as z:
        for name, payload in inputs():
            info = ZipInfo(f'{NAME}/{name}', (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, payload, compress_type=ZIP_DEFLATED, compresslevel=9)
    return stream.getvalue()


CHECK_CATALOG = """
import json, threading
from urllib.request import build_opener, ProxyHandler, Request
from mtb.server import create_server
get = build_opener(ProxyHandler({})).open
with create_server() as server:
    url = 'http://127.0.0.1:' + str(server.server_port)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with get(url + '/api/catalog', timeout=10) as response:
            catalog = json.load(response)
        assert catalog['records'] and catalog['samples'] and catalog['sources']
        for path in ['/', '/about/site.js', '/about/scenes.js', '/about/scenes.css', '/about/style.css', '/app.js', '/preview/sms-tables/']:
            with get(url + path, timeout=10) as response:
                assert response.read()
        for lang in ('en', 'zh'):
            for ext, mime in [('mp4', 'video/mp4'), ('jpg', 'image/jpeg')]:
                with get(Request(f'{url}/about/demo/{lang}.{ext}', method='HEAD'), timeout=10) as response:
                    assert response.headers.get_content_type() == mime and int(response.headers['Content-Length']) > 0
        print(catalog['version'])
    finally:
        server.shutdown()
        worker.join()
"""


def smoke(payload):
    with TemporaryDirectory() as tmp:
        # macOS aliases the temporary root via /var. Keep the same no-symlink
        # rule for private drafts and checked source trees on all platforms.
        base = Path(tmp).resolve()
        with ZipFile(BytesIO(payload)) as z:
            if z.testzip() is not None:
                raise ValueError('Corrupt archive')
            z.extractall(base)
        root = base / NAME
        for required in ('docs/evaluator-review.md', '.agents/skills/mtb-review-evaluator/SKILL.md'):
            if not (root / required).is_file():
                raise ValueError('Missing review guide ' + required)
        # Resolve launcher symlinks so venv records the real Python home. Use the
        # platform venv defaults to keep relocatable macOS builds linked to libpython.
        subprocess.run([Path(sys.executable).resolve(), '-I', '-B', '-m', 'venv',
                        '--without-pip', base / 'venv'], check=True, timeout=45)
        python = base / 'venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        env = {k: v for k, v in os.environ.items() if not k.startswith(('PYTHON', 'MTB_'))}
        env.update(PYTHONNOUSERSITE='1', PYTHONUTF8='1', MTB_CACHE=str(base / 'cache'))

        def run(*args, cwd=root):
            return subprocess.check_output([python, '-B', *args], cwd=cwd, env=env, timeout=45,
                                           encoding='utf-8').strip()

        def cli(*args):
            return run('-m', 'mtb', *args)

        if cli('--version') != VERSION or run('-c', CHECK_CATALOG) != VERSION:
            raise ValueError('Unexpected CLI or catalog version')
        if not json.loads(cli('search', 'Mail', '--json'))['groups']:
            raise ValueError('Empty catalog')
        cli('export', '--example', 'music-handoff', '--out', base / 'music')
        cli('export', '--sample', 'pickup-note/plus-one', '--out', base / 'pickup')
        pending = json.loads(cli('batch', 'examples/initial-state/batch.json'))
        if pending['counts'] != {'unresolved': 2}:
            raise ValueError('The portable CLI did not require approval')
        cli('batch', 'examples/initial-state/batch.json', '--allow', 'L1', '--out', base / 'seeded')
        expected = json.loads((ROOT / 'tools/fixtures/initializer-pairs.json').read_bytes())
        cli('batch', 'examples/custom-initializer/batch.json', '--allow', 'L1', '--out', base / 'custom')
        shutil.copytree(root / 'examples/local-web/parcel-desk', root / 'extensions/local/parcel-desk')
        cli('batch', 'examples/local-web/batch.json', '--allow', 'L4', '--out', base / 'local')
        demo = root / 'examples/patch-business'
        extension = run(demo / 'register.py')
        result = json.loads(cli('export', '--selection', demo / 'selection.json', '--initializer',
                                demo / 'initializer.py', '--allow', 'L1', '--allow', 'L3',
                                '--extension', extension, '--judge', demo / 'judge.py', '--out', base / 'copy'))
        (root / 'extensions').rename(base / 'detached')
        cli('community', 'check')
        cli('community', 'get', 'sms@1', '--task', '--out', base / 'sms-source')
        cli('community', 'export', 'sms@1', '--root', base / 'sms-source', '--out', base / 'sms-task')
        if json.loads(cli('audit', 'queue', result['attempt']))[0]['next'] != 'wait_for_basic':
            raise ValueError('An export alone cannot trigger a review')
        cli('history', 'restore', result['attempt'], '--rebuild', '--out', base / 'restored')
        for name in ('setup.py', 'evaluator.py'):
            if (base / 'restored' / name).read_bytes() != (base / 'copy' / name).read_bytes():
                raise ValueError('Archived task differs from the original export')
        cases = ['music', 'pickup', 'seeded/c05', 'seeded/receipt', 'custom/recording', 'local/pickup', 'copy']
        for name in ADAPTER_GROUPS:
            cli('export', '--sample', name + '/selection', '--out', base / name)
            cases.append(name)
        for key in json.loads((root / 'mtb/data/case-lock.json').read_bytes()):
            folder = 'examples/' + key
            run('-m', 'mtb.cases', key, '--out', base / folder)
            cases.append(folder)
        for case in cases:
            directory = base / case
            if {p.name for p in directory.iterdir()} != {'setup.py', 'evaluator.py'}:
                raise ValueError(f'Incomplete script pair in {case}')
            if case.startswith('seeded/'):
                actual = {p.name: sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()}
                if actual != expected[directory.name]:
                    raise ValueError(f'Initial task differs from device-tested pair in {case}')
            info = json.loads(run('-I', 'setup.py', 'describe', cwd=directory))
            if not info['task'] or '--replay' not in run('-I', 'evaluator.py', '--help', cwd=directory):
                raise ValueError(f'Bad entry points in {case}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    out = parser.parse_args().out
    if out.exists() and any(out.iterdir()):
        parser.error('use an empty output directory')
    payload = build()
    if payload != build():
        raise ValueError('Builds differ')
    smoke(payload)
    out.mkdir(parents=True, exist_ok=True)
    name = NAME + '.zip'
    receipt = f'{sha256(payload).hexdigest()}  {name}\n'
    with (out / name).open('xb') as stream:
        stream.write(payload)
    with (out / 'SHA256SUMS').open('x', encoding='ascii', newline='\n') as stream:
        stream.write(receipt)
    print('Clean install, catalog and script pairs including all downloadable cases passed.')
    print(receipt, end='')


if __name__ == '__main__':
    main()
