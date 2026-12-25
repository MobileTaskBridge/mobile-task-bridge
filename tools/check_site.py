"""Check the read-only static site under a project subpath using Playwright Chromium."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb import community
from mtb.cases import case_index
from tools import build_site

REPOSITORY = 'https://github.com/example/mobile-task-bridge'
LOCAL_ACTIONS = ('history guide pick edit settings import save setup starter export example fixed originals '
                 'download-sample case-preview case-zip community-download community-prompt share-task').split()
LOCAL_CONTROLS = ','.join(f'[data-act="{key}"]' for key in LOCAL_ACTIONS) + ',input[type=file],a[download]'


class StaticFiles(SimpleHTTPRequestHandler):
    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except ConnectionError:
            if not self.path.endswith('.mp4'):
                raise  # Closing the player cancels an in-flight video transfer.

    def log_message(self, *args):
        pass


def check(browser, address, screens, root):
    problems = []
    media = []
    context = browser.new_context()
    context.set_default_timeout(6000)

    def restrict(route):
        req = route.request
        if '/about/demo/' in req.url:
            media.append(req.url)
        if req.method != 'GET' or not req.url.startswith(address) or 'api' in urlsplit(req.url).path.split('/'):
            problems.append(f'{req.method} {req.url}')
            return route.abort()
        route.continue_()

    context.route('**/*', restrict)
    context.on('page', lambda p: p.on('pageerror', lambda error: problems.append(str(error))))
    context.on('console', lambda msg: problems.append(msg.text) if msg.type == 'error' else None)
    context.on('response', lambda r: problems.append(f'{r.status} {r.url}') if not r.ok else None)
    page = context.new_page()
    # Scope the fake clipboard to the catalog. The preview popup and its
    # sandboxed frame run in the same context but never copy catalog text.
    page.add_init_script("""if (window === window.top) {
        Object.defineProperty(navigator, 'clipboard', {
            configurable: true,
            value: {writeText: async text => { window.copied = text }}
        })
    }""")
    one = page.locator
    entries = case_index()
    prices = next(c for c in entries if c['id'] == 'prices')
    collection = community.Collection()

    def inspect(name):
        expect(one(LOCAL_CONTROLS)).to_have_count(0)
        expect(one('#workbench')).to_be_hidden()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (name, width)
        assert not problems, problems
        if screens:
            page.screenshot(path=screens / f'site-{name}-{lang}.png')

    def reference(key, task):
        item = collection.get(key, task)
        digest = collection.version_digest(item)
        action = 'export' if task else 'get'
        command = f"python3 -m mtb community {action} {key} --revision {digest} --out out/{item.meta['id']}"
        expect(one('#results')).to_contain_text(command)
        one('[data-reference]').click()
        assert page.evaluate('window.copied') == command
        inspect('task' if task else 'component')

    for index, (lang, width) in enumerate([('en', 1280), ('zh', 320)]):
        page.set_viewport_size({'width': width, 'height': 900})
        media.clear()
        page.goto(address)
        if lang == 'zh':
            one('#locale').click()
        expect(one('html')).to_have_attribute('lang', 'zh-CN' if index else 'en')
        expect(one('#overview #intro-task')).to_be_visible()
        expect(one('#top .repo-link')).to_have_attribute('href', REPOSITORY)
        expect(one('nav .current')).to_have_text('项目介绍' if index else 'Overview')
        # The task, phone screens and verdict form one example. Counts belong to the catalog.
        expect(one('.intro-trial #intro-task')).to_be_visible()
        expect(one('.intro-trial .intro-results')).to_be_visible()
        expect(one('.intro-inventory .intro-numbers dd')).to_have_count(4)
        assert one('.intro-trial').evaluate("""trial=>{
            const box=s=>trial.querySelector(s).getBoundingClientRect()
            const task=box('.intro-request'), phone=box('.intro-figure'), grade=box('.intro-results')
            const stats=document.querySelector('.intro-numbers').getBoundingClientRect()
            const separate=stats.top>trial.getBoundingClientRect().bottom
            if(innerWidth<=900) return separate && task.bottom<=phone.top && phone.bottom<=grade.top
            return separate && task.bottom<=grade.top && grade.right<=phone.left &&
                phone.top<=task.top && grade.bottom<=phone.bottom
        }""")
        inspect('overview')
        watch = one('.intro-watch')
        expect(watch).to_contain_text('观看演示' if index else 'Watch demo')
        expect(watch).to_be_in_viewport(ratio=1)
        expect(watch.locator('span')).to_be_visible()
        assert watch.evaluate("""el=>{
            const r=el.getBoundingClientRect()
            return r.height>=44 && r.bottom<=document.querySelector('.intro-stories').getBoundingClientRect().top
        }""")
        expect(one('video')).to_have_count(0)
        assert not media, media
        movie = address + 'about/demo/' + lang + '.mp4'
        with page.expect_request(movie):
            watch.press('Enter')
        player = one('dialog.intro-player')
        expect(player).to_be_visible()
        expect(player.locator('small')).to_contain_text('静音版' if index else 'English narration')
        expect(player.locator('video')).to_have_js_property('src', movie)
        assert player.evaluate('el=>el.scrollWidth <= el.clientWidth')
        if index:
            player.locator('button').click()
        else:
            page.keyboard.press('Escape')
        expect(player).to_have_count(0)
        expect(watch).to_be_focused()
        assert one('.intro-kicker span').first.evaluate('el=>el.scrollWidth <= el.offsetWidth + 1')
        for code in ('#browse-cmd', '.intro-transcript code'):
            assert one(code).evaluate('el=>getComputedStyle(el).color === getComputedStyle(el.parentElement).color')
        expect(one('#intro-detail')).to_have_attribute('data-case', 'pickup-two')
        assert [parse_qs(urlsplit(url).query)['source'][0] for url in
                one('.intro-sources a').evaluate_all('links=>links.map(a=>a.href)')] == ['ScaleWoB', 'MobileGym++']
        expect(one('.intro-tree button')).to_have_count(7)
        for entry in one('.intro-tree button').all():
            entry.click()
            expect(one('.intro-snippet b')).to_have_text(entry.get_attribute('data-file'))
            assert len(one('.intro-snippet code').text_content()) > 30
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        # The artwork, verdict, copy target and detail must describe the same saved trial.
        for key, stages in [('pickup-two', [1, 0, 2, 3]), ('prices', [3, 1, 2, 0]),
                            ('sms', [4, 1, 3, 0]), ('diary', [2, 1, 3, 0])]:
            case = next(c for c in entries if c['id'] == key)
            one(f'[data-story="{key}"]').click()
            expect(one('#intro-detail')).to_have_attribute('data-case', key)
            levels = case['levels']
            expected = levels[0] if len(levels) == 1 else levels[0] + '–' + levels[-1]
            expect(one('.intro-explain strong')).to_have_text(expected)
            expect(one('#intro-task')).to_contain_text(case['task'][index])
            one('[data-copy=intro-prompt]').click()
            copied = page.evaluate('window.copied')
            assert json.loads(copied.splitlines()[-1]) == {'task': case['task'][index]}
            assert '--ask --review ask' in copied
            for app in case['apps']:
                assert ('mtb/sms-tables' if app == 'local/sms-tables' else app) in copied
            buttons = one('.intro-tabs button')
            assert buttons.evaluate_all('els=>els.map(el=>Number(el.dataset.check))') == stages
            frames = set()
            controls_top = buttons.first.evaluate('el=>el.getBoundingClientRect().top+scrollY')
            for pos, stage in enumerate(stages):
                check_result = case['checks'][stage]
                assert check_result['kind'] == 'device'
                buttons.nth(pos).click()
                expect(buttons.nth(pos)).to_have_attribute('aria-pressed', 'true')
                score = int(check_result['result'] == 'pass')
                expect(one('.intro-verdict b')).to_contain_text(f'{score} / 1')
                assert abs(buttons.first.evaluate('el=>el.getBoundingClientRect().top+scrollY') - controls_top) < 1
                frames.add(one('.intro-trial .mtb-scene').inner_html())
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert len(frames) == len(stages)
        if width >= 901:
            for level in range(5):
                button = one(f'[data-layer="{level}"]')
                button.evaluate('el=>el.scrollIntoView({block:"center"})')
                button.click()
                expect(one('.intro-sticky')).to_have_attribute('data-selected', str(level))
        else:
            expect(one('.intro-inline:visible')).to_have_count(5)
            expect(one('.intro-sticky')).to_be_hidden()
        one('#overview .intro-actions [data-act=catalog]').click()
        assert parse_qs(urlsplit(page.url).query)['view'] == ['catalog']
        page.reload()
        one('#query').fill('行信' if index else 'SMS Tables')
        row = one('[data-row="mtb/sms-tables"]')
        expect(row.locator('.preview')).to_have_attribute('href', './preview/sms-tables/')
        inspect('catalog')
        with page.expect_popup() as popup:
            row.locator('.preview').click()
        preview = popup.value
        expect(preview).to_have_url(address + 'preview/sms-tables/')
        expect(preview.locator('iframe')).to_have_attribute('sandbox', 'allow-scripts')
        expect(preview.frame_locator('iframe').locator('main')).to_contain_text('收到新短信时')
        preview.close()
        row.locator('.open-version').click()
        expect(one('#dialog')).to_contain_text('mtb/sms-tables')
        inspect('details')
        page.keyboard.press('Escape')
        row.locator('.source-jump').click()
        expect(one('.source-card.highlighted')).to_contain_text('Mobile Task Bridge')
        one('nav [data-act=sources]').click()
        page.reload()
        one('#source-query').fill('MAI-Gym')
        expect(one('.source-card .source-links a').first).to_be_visible()
        inspect('sources')

        one('nav [data-act=examples]').click()
        expect(one('.case-card')).to_have_count(len(entries))
        expect(one('.case-card .case-cover')).to_have_count(0)
        expect(one('.case-card:has(.case-apps svg.badge)')).to_have_count(len(entries))
        expect(one('.case-card:has([data-case="brief"]) .case-apps small')).to_have_text(
            ['MobileGym++', 'MobileGym', 'DigiWorld', 'FoldMobileGym'])
        inspect('examples')
        one('.case-card [data-case=prices]').click()
        page.reload()
        expect(one('.case-request')).to_contain_text(prices['task'][index])
        expect(one('.case-checks li')).to_have_count(len(prices['checks']))
        expect(one('.case-detail')).to_contain_text('python3 -m mtb.cases prices')
        inspect('case')
        one('nav [data-act=community]').click()
        expect(one('#community-query')).to_be_visible()
        expect(one('.community-tasks .case-cover')).to_have_count(0)
        expect(one('.community-tasks .case-card:has([data-key="diary@1"]) .case-apps small')).to_have_text(
            ['MAI-Gym', 'MobileGym++'])
        # A missing component count or wrapping text must not move the check to the left.
        statuses = one('.community-tasks .community-status')
        expect(statuses).to_have_count(len(community.index()['tasks']))
        for test_width in (width, 1150, 320):
            page.set_viewport_size({'width': test_width, 'height': 900})
            assert statuses.evaluate_all("""rows => rows.every((row, i) => {
                const tag = row.querySelector('.check-status').getBoundingClientRect()
                const box = row.getBoundingClientRect()
                const previous = rows[i - 1]?.getBoundingClientRect()
                if (previous && Math.abs(previous.bottom - box.bottom) < 1 &&
                    Math.abs(previous.top - box.top) >= 1) return false
                return tag.width > 0 && Math.abs(tag.right - box.right) < 1 &&
                       Math.abs(tag.bottom - box.bottom) < 1
            })"""), (test_width, lang)
        page.set_viewport_size({'width': width, 'height': 900})
        inspect('community')
        one('[data-key="prices@1"]').click()
        page.reload()
        reference('prices@1', True)
        one('.community-related[data-key="button-contrast@1"]').click()
        expect(one('.community-related[data-key="prices@1"]')).to_be_visible()
        reference('button-contrast@1', False)
    page.goto(address + '?view=community&task=prices%401&revision=invalid')
    expect(one('#title h1')).to_have_text('Version unavailable')
    expect(one('[data-reference]')).to_have_count(0)
    page.goto(address + '?view=history')
    expect(one('#overview')).to_be_visible()
    expect(one(LOCAL_CONTROLS)).to_have_count(0)
    context.close()
    assert not problems, problems

    # Test a subpath HTTPS origin with local files only. No request leaves the machine.
    published = 'https://preview.invalid/mobile-task-bridge/'
    with browser.new_context() as hosted:
        def local_asset(route):
            url = route.request.url
            assert route.request.method == 'GET' and url.startswith(published)
            name = urlsplit(url[len(published):]).path or 'index.html'
            assert name in (*build_site.ASSETS, 'index.html', 'catalog.json'), name
            route.fulfill(path=root / name)

        hosted.route('**/*', local_asset)
        tab = hosted.new_page()
        for param, key in [('task', 'prices@1'), ('component', 'button-contrast@1')]:
            tab.goto(f'{published}?view=community&{param}={key}&lang=zh&unknown=private')
            entry = collection.get(key, param == 'task')
            control = tab.locator('[data-reference]')
            expect(control).to_have_text('复制版本链接')
            url = control.get_attribute('data-text')
            assert url.startswith(published + '?')
            assert parse_qs(urlsplit(url).query) == {
                'view': ['community'], param: [key], 'lang': ['zh'],
                'revision': [collection.version_digest(entry)]}
            tab.goto(url)
            expect(tab.locator('[data-reference]')).to_have_attribute('data-text', url)
            tab.goto(url + '0')
            expect(tab.locator('#title h1')).to_have_text('找不到这个版本')
        hosted.unroute_all(behavior='wait')


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', default=os.environ.get('BROWSER'))
    parser.add_argument('--screens', type=Path)
    args = parser.parse_args()
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp, sync_playwright() as p:
        root = Path(tmp) / 'mobile-task-bridge'
        build_site.build(root, repository=REPOSITORY)
        handler = partial(StaticFiles, directory=tmp)
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            worker = Thread(target=server.serve_forever, args=(.05,), daemon=True)
            worker.start()
            try:
                with p.chromium.launch(headless=True, executable_path=args.browser) as browser:
                    check(browser, f'http://127.0.0.1:{server.server_port}/{root.name}/', args.screens, root)
            finally:
                server.shutdown()
                worker.join()
    print('Static site passed. English desktop, Chinese mobile, read-only navigation and local requests.')


if __name__ == '__main__':
    run()
