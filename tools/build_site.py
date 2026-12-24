"""Build a read-only, relocatable public site from reviewed inputs only."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtb import community
from mtb.cases import case_index
from mtb.catalog import public_catalog, read
from mtb.server import sms_preview
from tools.build_release import DEMO_MEDIA, verify_demo

# No recursive copy. In particular, out/, history, local extensions, review
# tokens, device inputs, and generated Python files are never site assets.
INDEX_ASSETS = ('app.js', 'icons.js', 'search.js', 'labels.js', 'samples.js', 'sources.js',
                'tasks.js', 'cases.js', 'community.js', 'cases.css', 'style.css', 'community.css',
                'logo.svg', 'about/style.css', 'about/scenes.css', 'about/scenes.js', 'about/site.js')
# The overview chooses the language at runtime. Keep both versions under the project subpath.
ASSETS = INDEX_ASSETS + tuple('about/' + name.removeprefix('site/') for name in sorted(DEMO_MEDIA))
CSP = "default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'"


def _read(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError('Expected a regular site asset ' + path.name)
    return path.read_bytes()


def snapshot(repository=''):
    if repository and not re.fullmatch(r'https://github\.com/[a-zA-Z0-9-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*',
                                       repository):
        raise ValueError('Expected a GitHub repository URL without a query or credentials')
    community.check()
    catalog = public_catalog()
    # Omit the upstream task browser, editor presets, selections and server state.
    return dict(version=catalog['version'], groups=catalog['groups'], records=catalog['records'],
                initial={'apps': [], 'task': ''}, repository=repository, examples={}, samples=[],
                mai={}, cases=case_index(), sources=read('sources.json'), community=community.index())


def _index():
    html = _read(ROOT / 'mtb/web/index.html').decode()
    html = re.sub(r'^.*(?:/history\.js|/share\.css|id="import").*\n', '', html, flags=re.M)
    html = html.replace('<html lang="en">', '<html lang="en" data-public>')
    html = html.replace('<title>App catalog', '<title>Overview')
    html = html.replace('  <title>', f'  <meta http-equiv="Content-Security-Policy" content="{CSP}">\n'
                        '  <meta name="description" content="Explore Android apps, GUI agent tasks, '
                        'evaluators and reusable components in Mobile Task Bridge.">\n  <title>')
    html = html.replace('使用本地目录', '浏览应用目录')
    html = re.sub(r'(src|href)="/', r'\1="./', html)
    if set(re.findall(r'(?:src|href)="\./([^"]+)"', html)) != set(INDEX_ASSETS):
        raise ValueError('Review the static asset list after changing the page')
    return html.encode()


def _preview():
    # Keep the same isolated, memory-only mock as on localhost. srcdoc plus
    # sandbox removes access to the parent page and its origin's storage.
    policy = "default-src 'none'; script-src data:; style-src data: 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    return (f'<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>行信 · SMS Tables</title><style>body{margin:0}iframe{border:0;width:100%;'
            'height:100dvh;display:block}</style><body><iframe sandbox="allow-scripts" '
            f'title="行信 · SMS Tables" srcdoc="{escape(sms_preview().decode())}"></iframe></body></html>').encode()


def build(out, repository=''):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise ValueError('Choose a new site directory')
    payload = json.dumps(snapshot(repository), ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / 'public'
        for name in ASSETS:
            asset = ROOT / 'site' / name[6:] if name.startswith('about/') else ROOT / 'mtb/web' / name
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            data = _read(asset)
            if name.startswith('about/demo/'):
                verify_demo(asset.relative_to(ROOT).as_posix(), data)
            target.write_bytes(data)
        (stage / 'index.html').write_bytes(_index())
        (stage / 'catalog.json').write_bytes(payload.encode())
        preview = stage / 'preview/sms-tables'
        preview.mkdir(parents=True)
        (preview / 'index.html').write_bytes(_preview())
        for name in ('LICENSE', 'NOTICE.md'):
            (stage / name).write_bytes(_read(ROOT / name))
        (stage / '.nojekyll').touch()
        stage.rename(out)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', required=True, type=Path, help='A new standalone directory for static hosting')
    cli.add_argument('--repository', default='', help='Optional https://github.com/OWNER/REPO link')
    args = cli.parse_args()
    try:
        build(args.out, args.repository)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    print('Static files only ·', args.out)
