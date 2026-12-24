"""Transform the selected frozen page into an offline WebView with closed dependencies."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from .assets import verify_asset


def scale_inputs(source, ref):
    if not source:
        raise ValueError('Supply an authorized local environment root via --scalewob-dir or MTB_SCALEWOB_DIR.')
    if not re.fullmatch(r'[A-Za-z0-9]+', ref):
        raise ValueError('Unexpected ScaleWoB identifier')
    root = Path(source).expanduser().resolve(strict=True)
    folder = ref
    source_hashes, site, packages = {}, {}, set()
    total = 0

    def local(name, dest):
        nonlocal total
        if not re.fullmatch(r'[\w./(),-]+', name, re.ASCII) or set(name.split('/')) & {'', '.', '..'}:
            raise ValueError('Unexpected local resource path')
        path = root / name
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError('Linked file or non-file in ScaleWoB bundle')
        total += path.stat().st_size
        if total > 80 << 20 or path.stat().st_size > 12 << 20:
            raise ValueError('Unexpected ScaleWoB input size')
        data = path.read_bytes()
        source_hashes[name] = hashlib.sha256(data).hexdigest()
        site[dest] = data
        return data

    def stylesheet(name):
        return '<link rel="stylesheet" href="vendor/' + name + '">'

    def script(name):
        return '<script src="vendor/' + name + '"></script>'

    def replace(match):
        whole, url = match[0], match['url']
        if not url.startswith('https://'):
            if not re.fullmatch(r'[\w./-]+\.(?:css|js)', url, re.ASCII):
                raise ValueError('Unrecognized local dependency in ' + ref)
            local(folder + '/' + url, url)
            return whole
        if url in ('https://niumascript.com/scalewob-env/scalewob-bridge.js',
                   'https://niumascript.com/scalewob-env/event-recorder.js'):
            return ''  # Disable upstream recorder and host messaging in the isolated build.
        if url == 'https://cdn.tailwindcss.com':
            packages.add('cdn/tailwind.js')
            return script('tailwind.js')
        if url == 'https://cdnjs.cloudflare.com/ajax/libs/animate.css/4.1.1/animate.min.css':
            packages.add('cdn/animate.min.css')
            return stylesheet('animate.min.css')
        if url == 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css':
            packages.add('cdn/fontawesome.min.css')
            for style in ('solid-900', 'regular-400', 'brands-400', 'v4compatibility'):
                path = 'webfonts/fa-' + style + '.woff2'
                packages.add('cdn/' + path)
            return stylesheet('css/all.min.css')
        if url == 'https://cdn.jsdelivr.net/npm/remixicon@3.5.0/fonts/remixicon.css':
            packages.update(['remixicon.css', 'remixicon.woff2'])
            return stylesheet('remixicon.css')
        if url == 'https://unpkg.com/@phosphor-icons/web':
            links = []
            for weight in ('regular', 'thin', 'light', 'bold', 'fill', 'duotone'):
                suffix = '' if weight == 'regular' else '-' + weight.capitalize()
                packages.update([weight + '/style.css', weight + '/Phosphor' + suffix + '.woff2'])
                links.append(stylesheet(weight + '/style.css'))
            return ''.join(links)
        if url == 'https://unpkg.com/lucide@latest':
            packages.add('lucide.js')
            return script('lucide.js')
        if url == 'https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4':
            packages.add('tailwind4.js')
            return script('tailwind4.js')
        if url.startswith(('https://fonts.googleapis.com/', 'https://fonts.gstatic.com')):
            css = ''
            for family, filename in [('Material Icons Round', 'icons-round.woff2'),
                                     ('Material Icons Outlined', 'icons-outline.woff2'),
                                     ('Material Symbols Rounded', 'symbols.woff2')]:
                if family.replace(' ', '+') in url:
                    packages.add(filename)
                    css += f'@font-face{{font-family:"{family}";src:url("vendor/{filename}") format("woff2")}}'
                    css += ('.' + family.lower().replace(' ', '-') + '{font-family:"' + family +
                            '";font-size:24px;line-height:1;letter-spacing:normal;white-space:nowrap;'
                            'text-transform:none;font-style:normal;font-weight:400;display:inline-block;}')
            return '<style>' + css + '</style>' if css else ''
        if url == 'https://fonts.googleapis.com':
            return ''
        raise ValueError('Unreviewed external library in ' + ref)

    html = local(folder + '/index.html', 'index.html').decode('utf-8')
    pattern = (r'<(?:script|link)\b[^>]*?\b(?:src|href)\s*=\s*["\'](?P<url>[^"\']+)["\'][^>]*>'
               r'(?:\s*</script>)?')
    html = re.sub(pattern, replace, html, flags=re.IGNORECASE)
    html, removed = re.subn(r'window\.scalewobBridge\s*=\s*new ScaleWoBBridge\(\);', '', html)
    if removed != 1:
        raise ValueError('Unexpected ScaleWoB host bootstrap in ' + ref)
    if 'js/main.js' not in site or 'js/store.js' not in site or 'js/router.js' not in site:
        raise ValueError('Incomplete ScaleWoB entry point ' + ref)
    if ref in ('googlemaps', 'qqmusic'):
        # Both bootstrap files append the task script at runtime instead of including a script tag.
        local(folder + '/js/task_logic.js', 'js/task_logic.js')
    site['index.html'] = html.encode('utf-8')

    digest = hashlib.sha256(json.dumps(source_hashes, sort_keys=True).encode()).hexdigest()
    return dict(sha256=digest, files=len(source_hashes), size=total), sorted(packages), site


def scale_site(plan, source, files):
    lock, libraries, site = scale_inputs(source, plan['ref'])
    if lock != plan['page_lock'] or libraries != sorted(plan['files']) or libraries != sorted(files):
        raise ValueError('Unexpected ScaleWoB resource set or checksum for ' + plan['ref'])
    for role, file in files.items():
        name = role.removeprefix('cdn/')
        if name == 'fontawesome.min.css':
            name = 'css/all.min.css'
        site['vendor/' + name] = verify_asset(file, plan['files'][role]).read_bytes()
    if plan.get('wechat_fixture'):
        # The price example starts in a signed-in mock. Use its own login, with no external account.
        start = b'window.AppStore.init();'
        if site['js/main.js'].count(start) != 1:
            raise ValueError('Unrecognized WeChat bootstrap')
        site['js/main.js'] = site['js/main.js'].replace(start, start + b' window.AppStore.login();')
    return site
