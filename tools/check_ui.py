"""Exercise the local web interface with optional Playwright + its Chromium, without device access."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from contextlib import contextmanager
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb import artifacts, audit, history
from mtb.catalog import ALIPAY, AMAZON, EXAMPLES, SONORA, TASKS, WECHAT, public_catalog, records, search, suggest
from mtb.cases import case_index, reviewed_pair
from mtb.export import scripts
from mtb.samples import TESTED_MAI, sample_index, sample_inputs
from mtb.server import Choice, create_server


SHOWCASE = {'day-brief': 4, 'music-mirror': 3, 'refund-log': 2, 'pickup-log': 2}
TEMPLATE_GROUPS = {'refund-log': 'refund', 'pickup-log': 'pickup-one', 'day-brief': 'brief'}


def width_ok(page):
    sizes = page.evaluate('''() => [document.documentElement.scrollWidth,window.innerWidth]''')
    if sizes[0] > sizes[1]:
        raise AssertionError(f'Unexpected horizontal overflow {sizes}')


def check_search(page):
    names = {a['name'] for a in records().values()}
    sources = {a['source'] for a in records().values()}
    cases = [(text, '', '', False) for text in sorted(set(records()) | names | sources)]
    cases += [(e[key].format(value=e.get('parameter', {}).get('default', '')), '', '', True)
              for e in EXAMPLES.values() for key in ('task', 'task_en')]
    cases += [(text, '', '', False) for text in sorted({a['english_name'] for a in records().values()} - names)]
    cases += [(text, '', '', True) for text in (
        '用 ScaleWoB 支付宝', '用 MobileGym++ 支付宝', '微信文件传输助手', '网易云音乐', 'Sonora Music',
        'ＡＬＩＰＡＹ', '用 jd 查订单', '未匹配的测试词 xyz', 'Amazon 上的价格发给微信文件传输助手')]
    cases += [('', '', level, False) for level in ('', 'public', 'verified', 'plan')]
    cases += [('文件传输助手', '', 'public', True), ('支付宝', 'ScaleWoB', '', False)]
    results = page.evaluate('cases => cases.map(args => catalogSearch(...args))', cases)
    assert len(results) == len(cases)
    for (q, source, level, intent), actual in zip(cases, results):
        groups = search(q, source, level == 'plan', level == 'verified', intent=intent, public_only=level == 'public')
        assert actual['groups'] == groups, (q, source, level, intent)
        assert actual['suggestions'] == suggest(q, public_only=level == 'public'), (q, source, level, intent)
    print(len(cases), 'browser lookups match the Python catalog.')


@contextmanager
def listener(port=0, *, review=None):
    with create_server(port, review[0] if review else '', review[1] if review else ()) as server:
        if review:
            server.review = Choice(*review)
        worker = threading.Thread(target=server.serve_forever, args=(.04,), daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def url(server):
    return f'http://127.0.0.1:{server.server_port}/'


def save_json(page):
    with page.expect_download() as pending:
        page.click('[data-act=save]')
    assert pending.value.suggested_filename == 'selection.json'
    return json.loads(pending.value.path().read_bytes())


def assert_resources(modal, apps):
    text = modal.inner_text()
    assert 'python3 setup.py prepare' in text and 'python3 setup.py init --offline' in text
    assert '--scalewob-apk' not in text and '--phoneworld-src' not in text and '--scalewob-dir' not in text
    if any(key.startswith('scalewob/') for key in apps):
        assert 'ScaleWoB' in text and 'certificate' in text
    if any(key.startswith('phoneworld/') for key in apps):
        assert 'PhoneWorld' in text and 'non-commercial academic research' in text


def assert_zip(page, selection):
    task = selection.get('example') or selection.get('mai_task')
    if not task:
        expect(page.locator('#selection [data-act=export],#selection .sample-links')).to_have_count(0)
        with page.expect_download() as setup:
            page.click('[data-act=setup]')
        assert setup.value.suggested_filename == 'setup.py'
        assert setup.value.path().read_bytes() == scripts(selection)['setup.py'].encode()
        expect(page.locator('#dialog')).to_contain_text('setup.py init')
        expect(page.locator('#dialog')).not_to_contain_text('evaluator.py')
        page.keyboard.press('Escape')
        page.click('#task-start [data-act=guide]')
        page.click('.advanced summary')
    else:
        expect(page.locator('#workbench')).to_be_hidden()
        expect(page.locator('[data-act=setup]')).to_have_count(0)
    with page.expect_download() as pending:
        page.click('[data-act=export]' if task else '[data-act=starter]')
    assert pending.value.suggested_filename == ('mobile-task.zip' if task else 'mobile-starter.zip')
    with ZipFile(pending.value.path()) as z:
        assert sorted(z.namelist()) == ['evaluator.py', 'setup.py']
        for name, contents in scripts(selection).items():
            assert z.read(name) == contents.encode(), (name, selection)
    modal = page.locator('#dialog')
    expect(modal).to_contain_text('setup.py prepare')
    apps = EXAMPLES[selection['example']]['apps'] if 'example' in selection else selection['apps']
    assert_resources(modal, apps)
    if not selection.get('example') and not selection.get('mai_task'):
        expect(modal).to_contain_text('--capture-only')
        expect(modal).not_to_contain_text('--replay')
    width_ok(page)
    page.keyboard.press('Escape')


def open_examples(one):
    one('nav [data-act=examples]').click()


def edit_template(one, key):
    group = TEMPLATE_GROUPS.get(key, 'example/' + key)
    button = one(f'.case-card[data-sample="{group}"] .case-config')
    button.click()
    if button.get_attribute('data-act') == 'fixed':
        one('#setup-variant').select_option('example/' + key)


def check_detail_downloads(page, shot):
    """Verify that the task-tested label always has a launchable, matching task."""
    one = page.locator
    originals = [('maigym/sonora_music', 'T08_query_album_length', True),
                 ('maigym/marlin_mail', 'T12_undo_archive', False), ('maigym/grid_puzzle', 'T11_check', True)]
    assert {(r['app'], r['id']) for r in TESTED_MAI} == {(app, key) for app, key, _ in originals}
    tasks = [(e['apps'][0], 'example/' + k, {'example': k, 'instruction_lang': 'en'}, False)
             for k, e in public_catalog()['examples'].items() if e.get('tested_default')]
    tasks.extend((app, 'mai/' + key, {'apps': [app], 'mai_task': key}, answer) for app, key, answer in originals)
    for app, name, raw, answer in tasks:
        one('#query').fill(app)
        one(f'[data-row="{app}"] .open-version').click()
        group = TEMPLATE_GROUPS.get(raw.get('example'), name)
        one(f'#dialog .sample-links [data-group="{group}"]').click()
        if group != name:
            one('#sample-version').select_option(name)
        if group in TEMPLATE_GROUPS.values():
            expect(one('#dialog .setup-reason')).to_contain_text('Why this combination?')
        expected_apps = EXAMPLES[raw['example']]['apps'] if 'example' in raw else raw['apps']
        for app_id in expected_apps:
            expect(one('#dialog .fixed-rows')).to_contain_text(app_id)
        with page.expect_download() as pending:
            one('#dialog [data-act=download-sample]').click()
        with ZipFile(pending.value.path()) as z:
            assert sorted(z.namelist()) == ['evaluator.py', 'setup.py']
            for filename, source in scripts(raw).items():
                assert z.read(filename) == source.encode('utf-8'), (name, filename)
        expect(one('#dialog')).to_contain_text('setup.py prepare')
        expect(one('#dialog')).not_to_contain_text('--capture-only')
        text = one('#dialog').inner_text()
        assert 'python3 evaluator.py --replay evidence.json' in text
        assert text.count('--answer') == (2 if answer else 0)
        assert_resources(one('#dialog'), expected_apps)
        page.keyboard.press('Escape')
    expect(one('.chosen-row')).to_have_count(0)
    for key in ('mobilegym/alipay', 'foldmobilegym/notes'):
        one('#query').fill(key)
        one(f'[data-row="{key}"] .add').click()
    expect(one('#selection .sample-links')).to_have_count(0)
    open_examples(one)
    one('#editor .sample-links [data-group=refund]').click()
    expect(one('#dialog [data-act=download-sample]')).to_have_attribute('data-id', 'refund-note/classic-fold')
    expect(one('#sample-version option')).to_have_count(2)
    page.keyboard.press('Escape')
    open_examples(one)
    assert 'view=examples' in page.url
    expect(one('[data-mode]')).to_have_count(0)
    edit_template(one, 'refund-log')
    one('#parameter').fill('Reimbursement')
    one('#setup-variant').select_option('refund-note/control')
    expect(one('#editor .source-count')).to_have_text('2 apps · 1 source')
    expect(one('[data-sample=refund] .source-count')).to_have_text('2 apps · 1 or 2 sources')
    expect(one('#editor .setup-reason')).to_contain_text('same project')
    one('#setup-variant').select_option('refund-note/classic-fold')
    expect(one('#editor .fixed-rows')).to_contain_text('mobilegym/alipay')
    expect(one('#editor .source-count')).to_have_text('2 apps · 2 sources')
    expect(one('[data-sample=refund] .source-count')).to_have_text('2 apps · 1 or 2 sources')
    expect(one('#editor .setup-reason')).to_contain_text('nine fixed')
    shot('fixed-pair')
    one('#setup-variant').select_option('example/refund-log')
    expect(one('#parameter')).to_have_value('Reimbursement')
    one('[data-act=empty]').click()
    one('nav [data-act=catalog]').click()
    one('[data-act=empty]').click()
    one('#query').fill('')
    return len(tasks)


def check_fixed_downloads(page, shot):
    """Check source-specific detail links, every fixed ZIP and the user's in-progress selection."""
    one = page.locator
    one('nav [data-act=catalog]').click()
    before = save_json(page)
    open_examples(one)
    expect(one('#dialog')).not_to_be_visible()
    all_samples = sample_index()
    samples = [s for s in all_samples if not s.get('adapter')]
    for name in {s['group'] for s in samples}:
        expect(one(f'[data-sample="{name}"]')).to_have_count(1)
    for sample in samples:
        group, key = sample['group'], sample['id']
        card = one(f'[data-sample="{group}"]')
        card.locator('.case-config').click()
        if one('#setup-variant').count():
            one('#setup-variant').select_option(key)
        for app in sample['apps']:
            expect(one('#editor .fixed-rows')).to_contain_text(app)
        expect(one('#editor #instruction')).to_have_text(sample['task'])
        if len(sample['apps']) > 1:
            expect(one('#editor .setup-reason')).to_contain_text('Why this combination?')
            sources = {records()[key]['source'] for key in sample['apps']}
            label = f"{len(sources)} source" + ('s' if len(sources) > 1 else '')
            expect(one('#editor .source-count')).to_contain_text(label)
        else:
            expect(one('#editor .setup-reason')).to_have_count(0)
        with page.expect_download() as pending:
            one('#editor [data-act=download-sample]').click()
        assert pending.value.suggested_filename == 'mobile-task.zip'
        with ZipFile(pending.value.path()) as z:
            raw, rule = sample_inputs(key)
            assert sorted(z.namelist()) == ['evaluator.py', 'setup.py']
            for name, text in scripts(raw, judge=rule).items():
                assert z.read(name) == text.encode('utf-8'), (name, key)
        expect(one('#dialog')).to_contain_text('setup.py prepare')
        expect(one('#dialog')).not_to_contain_text('--capture-only')
        body = one('#dialog').inner_text()
        assert 'python3 evaluator.py --replay evidence.json' in body
        assert body.count('--answer') == (2 if sample['answer'] else 0)
        assert_resources(one('#dialog'), sample['apps'])
        page.keyboard.press('Escape')
        one('[data-act=dismiss-fixed]').click()
        if one('#editor [data-act=empty]').count():
            one('#editor [data-act=empty]').click()
    one('nav [data-act=catalog]').click()
    assert before == save_json(page)
    open_examples(one)
    one('#locale').click()
    for width in (320, 390, 768, 1100, 1440):
        page.set_viewport_size({'width': width, 'height': 874})
        width_ok(page)
        edit_template(one, 'refund-log')
        expect(one('#editor')).to_contain_text('应用组合')
        one('#setup-variant').select_option('refund-note/plus-fold')
        width_ok(page)
        if width == 390:
            shot('fixed-mobile-zh')
        one('#setup-variant').select_option('example/refund-log')
        one('#editor [data-act=empty]').click()
    page.set_viewport_size({'width': 1440, 'height': 950})
    one('#locale').click()
    one('nav [data-act=catalog]').click()
    assert before == save_json(page)
    open_examples(one)
    for sample in all_samples:
        if not sample.get('adapter'):
            continue
        app, = sample['apps']
        page.evaluate('key => details(key)', app)
        one('#dialog .sample-links button').click()
        expect(one('#dialog [lang=en]')).to_have_text(sample['task'])
        with page.expect_download() as pending:
            one('#dialog [data-act=download-sample]').click()
        with ZipFile(pending.value.path()) as z:
            raw, rule = sample_inputs(sample['id'])
            assert sorted(z.namelist()) == ['evaluator.py', 'setup.py']
            for name, text in scripts(raw, judge=rule).items():
                assert z.read(name) == text.encode('utf-8'), (name, app)
        expect(one('#dialog')).to_contain_text('python3 setup.py prepare')
        assert_resources(one('#dialog'), [app])
        help_text = one('#dialog').inner_text()
        assert ('python3 setup.py stop --serial SERIAL' in help_text) == app.startswith('gma/')
        if app.startswith('gma/'):
            assert 'Docker' in help_text and 'Android SDK' in help_text
        page.keyboard.press('Escape')
    return len(all_samples)


def check_reconnect(browser, screenshots):
    """Stop a real temporary listener. Keep the same tab and rebind the same port."""
    page = browser.new_page(viewport={'width': 1190, 'height': 860})
    page.set_default_timeout(6000)
    one = page.locator
    problems, requests = [], []
    page.on('pageerror', lambda err: problems.append(str(err)))
    with listener() as server:
        port = server.server_port
        page.goto(url(server))
        expect(one('#results .card')).to_have_count(12)
    page.on('request', lambda req: requests.append(req.url) if req.url.startswith('http') else None)
    one('#query').fill('Amazon')
    one(f'[data-row="{AMAZON}"] .add').click()
    one('#query').fill('微信')
    one(f'[data-row="{WECHAT}"] .add').click()
    one('#locked').check()
    raw = save_json(page)
    assert raw['apps'] == [AMAZON, WECHAT] and raw['locked']
    assert not requests, requests
    one('[data-act=setup]').click()
    expect(one('#connection')).to_contain_text(f'--no-open --port {port}')
    if screenshots:
        page.screenshot(path=screenshots / 'reconnect.png')
    with listener(port):
        one('[data-act=reconnect]').click()
        expect(one('#connection')).to_be_hidden()
        expect(one('#locked')).to_be_checked()
        expect(one('#query')).to_have_value('微信')
        assert raw == save_json(page)
        assert_zip(page, raw)
    assert not problems, problems
    page.close()


def check_choice(browser, screenshots):
    """A user actively returns a selection or cancels. Only the proposing agent gets the result."""
    task = '查京东上次买水的订单，把同款再加一箱到购物车，告诉我上次实付金额。不要下单。'
    first, alt = 'phoneworld/mjd', 'appsim/jd'
    for cancel in (False, True):
        notes = [(first, '可核对历史金额、新增购物车条目和订单是否不变。仅限非商业学术研究。'),
                 (alt, '能启动。历史订单和加购结果仍需核实。')]
        if cancel:
            notes[1] = (alt, '<img src=x>')
        with listener(review=(task, [first], [alt], notes)) as server:
            problems = []
            page = browser.new_page(viewport={'width': 390 if cancel else 1250, 'height': 890})
            page.on('pageerror', lambda error: problems.append(str(error)))
            page.set_default_timeout(4500)
            page.goto(url(server)+'?lang=zh&view=samples#review='+server.review.token)
            one = page.locator
            expect(one('.task-line')).to_contain_text(task)
            one(f'[data-row="{first}"] .open-version').click()
            expect(one('.sample-links, [data-act=download-sample]')).to_have_count(0)
            page.keyboard.press('Escape')
            expect(one('.reason')).to_have_count(2)
            expect(one('.reason').last).to_contain_text(notes[1][1])
            expect(one('.task-line img,.reason img,nav,[data-act=export],[data-act=setup],[data-act=guide],[data-act=save],[data-act=import]')).to_have_count(0)
            expect(one('.source-jump')).to_have_count(0)
            expect(one('[data-row]')).to_have_count(2)
            expect(one('.chosen-row')).to_have_count(1)
            expect(one(f'[data-row="{first}"] .add')).to_have_attribute('aria-pressed', 'true')
            width_ok(page)
            if screenshots and not cancel:
                page.screenshot(path=screenshots / 'review.png')
            one('#locale').click()
            assert '#review=' in page.url
            if cancel:
                one('[data-act=jump]').click()
                one('[data-act=cancel]').click()
            else:
                one(f'[data-row="{alt}"] .add').click()
                one(f'[data-row="{first}"] .add').click()
                one('[data-act=confirm]').click()
            expect(one('#completion')).to_be_visible()
            assert '#review=' not in page.url
            assert server.review.done.wait(1)
            result = server.review.result
            if cancel:
                assert result == {'cancelled': True}
            else:
                assert 'notes' not in result
                assert result['apps'] == [alt] and result['task'] == task and result['locked']
                assert result['fingerprints'] == {alt: records()[alt]['fingerprint']}
            assert not problems, problems
            page.close()


def check_prompt(browser, address, screenshots):
    page = browser.new_page()
    page.set_default_timeout(4500)
    one = page.locator
    problems = []
    page.on('pageerror', lambda exc: problems.append(str(exc)))
    page.on('request', lambda req: problems.append(req.url) if (
        not req.url.startswith(address) or (req.method != 'GET' and req.url != address + 'api/prompt')) else None)

    def generate(flags):
        expect(one('[data-act=copy-prompt]')).to_be_hidden()
        expect(one('#prompt-text')).to_have_value('')
        one('[data-act=generate]').click()
        expect(one('[data-act=copy-prompt]')).to_be_visible()
        expect(one('#prompt-summary')).to_be_in_viewport()
        prompt = one('#prompt-text').input_value()
        steps, data = prompt.split('{', 1)
        assert json.loads('{' + data)['task'] == task
        assert flags in steps and steps.count('--review ') == 1
        assert one('#prompt-summary').inner_text() in steps
        assert '@.agents/skills/mtb-review-evaluator/SKILL.md' in steps and '@docs/evaluator-review.md' in steps
        expect(one('#dialog img')).to_have_count(0)

    def shot(stage):
        width_ok(page)
        assert one('#dialog').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        if screenshots:
            page.screenshot(path=screenshots / f'prompt-{language}-{stage}.png')

    for language, width in [('en', 1280), ('zh', 390)]:
        page.set_viewport_size({'width': width, 'height': 1024 if width > 660 else 844})
        page.goto(address + '?lang=' + language)
        one('#task-start [data-act=guide]').click()
        expect(one('#dialog')).to_contain_text('in your coding agent' if language == 'en' else '用 Coding Agent 打开项目')
        task = ('Copy the pickup code from the latest delivery text to a new note named Parcel. Keep my other notes.'
                if language == 'en' else '把最新一条快递短信里的取件码写入新笔记「快递」，保留其他笔记。')
        one('#task-text').fill(task)
        expect(one('#prompt-preset')).to_have_value('ask')
        expect(one('#prompt-review')).to_have_value('ask')
        expect(one('#prompt-custom')).to_be_hidden()
        shot('default')
        generate('--ask --review ask')
        one('#prompt-review').select_option('standard')
        generate('--ask --review standard')
        one('#prompt-preset').select_option('original')
        generate('--forbid L1 --forbid L2 --forbid L3 --forbid L4 --review standard')
        one('#prompt-preset').select_option('extend')
        generate('--allow L1 --allow L2 --allow L3 --forbid L4 --review standard')
        one('#prompt-preset').select_option('data')
        generate('--allow L1 --review standard')
        one('#prompt-preset').select_option('custom')
        expect(one('#prompt-L1')).to_have_value('allow')
        expect(one('#prompt-design option[value=allow]')).to_have_js_property('disabled', True)
        one('#prompt-L4').select_option('allow')
        one('#prompt-design').select_option('allow')
        generate('--allow L1 --allow L4 --allow-design --review standard')
        one('#prompt-L4').select_option('forbid')
        expect(one('#prompt-design')).to_have_value('ask')
        expect(one('#prompt-design option[value=allow]')).to_have_js_property('disabled', True)
        generate('--allow L1 --forbid L4 --ask-design --review standard')
        one('#prompt-review').select_option('enhanced')
        one('#prompt-L2').select_option('allow')
        one('#prompt-design').select_option('forbid')
        if width > 660:
            one('#dialog').evaluate('el=>el.scrollTop=0')
        else:
            one('#prompt-settings').evaluate('el=>el.scrollIntoView({block:"center"})')
        shot('custom')
        generate('--allow L1 --allow L2 --forbid L4 --review enhanced')
        shot('summary')
        for size in (320, 390, 580, 1280):
            page.set_viewport_size({'width': size, 'height': 844})
            assert one('#dialog').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        page.keyboard.press('Escape')
        one('#task-start [data-act=guide]').click()
        expect(one('#prompt-preset')).to_have_value('ask')
        expect(one('#prompt-review')).to_have_value('ask')

        # A response arriving after an edit must not restore stale permissions.
        pending = []
        page.route('**/api/prompt', lambda route: pending.append(route), times=1)
        with page.expect_request('**/api/prompt'):
            one('[data-act=generate]').click()
        one('#prompt-review').select_option('standard')
        with page.expect_request_finished(lambda req: req.url == address + 'api/prompt'):
            pending[0].continue_()
        expect(one('[data-act=copy-prompt]')).to_be_hidden()
        expect(one('#prompt-summary')).to_be_empty()
        page.keyboard.press('Escape')
    page.close()
    assert not problems, problems


def check_history(browser, address, screenshots):
    """Use synthetic history only. Browser visits must not create, approve or export tasks."""
    stamp = '2026-12-22T09:45:00Z'
    task_id = 'ed30af28b2db41ef'
    paths = ['out/notes/setup.py', 'out/notes/evaluator.py']
    change = dict(app='local/voicemail', level='L4', problem='No playable audio', size='large',
                  scope='New WebView with a list and player', design='Search and archive other messages',
                  reuse=False, impact='Requires audio playback tests')
    proposal = dict(at=stamp, status='pending', action='propose', proposed=['L4'], changes=[change])
    task = dict(id=task_id, task='Listen to a new voicemail', status='declined', updated=stamp,
                attempts=[dict(id=task_id + '-1', status='superseded', events=[
                    dict(at=stamp, action='start', status='analyzing', policy_source='ask', allowed=[]),
                    dict(at=stamp, action='propose', status='pending', proposed=['L4']),
                    dict(at=stamp, action='approve', status='building'),
                    dict(at=stamp, action='draft', status='analyzing', files=['old/setup.py']),
                    dict(at=stamp, action='superseded', status='superseded')]),
                    dict(id=task_id + '-2', status='declined', events=[
                        dict(at=stamp, action='retry', status='analyzing', policy_source='inherit', allowed=[],
                             forbidden=['L4'], design_mode='ask'),
                        proposal, dict(at=stamp, status='declined', action='decline', note='Outside budget')])])
    other = dict(id='548d26cb8ccdfa43', task='Record the price in Notes', status='completed', updated=stamp,
                 attempts=[dict(id='548d26cb8ccdfa43-1', status='completed', events=[
                     dict(at=stamp, action='start', status='analyzing', policy_source='default', allowed=[]),
                     dict(at=stamp, action='policy', status='analyzing', policy_source='file', allowed=['L1']),
                     dict(at=stamp, action='instance', status='analyzing',
                          params={'<img src=x>': '<svg onload=alert(1)>', 'price': 0, 'inStock': False}),
                     dict(at=stamp, action='propose', status='building', proposed=['L1']),
                     dict(at=stamp, action='draft', status='analyzing', files=paths),
                     dict(at=stamp, action='export', status='exported', apps=['mobilegym-plusplus/notes'],
                          actual=['L1'], resources=['initializer@' + 'f' * 64], files=paths),
                     dict(at=stamp, action='update', status='completed', evidence=['private/notes.json']),
                     dict(at=stamp, action='rebuild', status='completed', artifact='b' * 64,
                          files=['copy/setup.py', 'copy/evaluator.py'])])])
    batch = dict(id='53dd2406ff144c24', task='Record a delivery date', status='exported', updated=stamp,
                 attempts=[dict(id='53dd2406ff144c24-1', status='exported', events=[
                     dict(at=stamp, action='start', status='analyzing', policy_source='flags', allowed=['L1']),
                     dict(at=stamp, action='batch', status='exported', params={'item': 'chocolates'},
                          digests={}, files=['date/setup.py', 'date/evaluator.py'],
                          preauthorized=['inventory'], approved=['shipment'])])])
    page = browser.new_page(viewport={'width': 1280, 'height': 980})
    one = page.locator
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard',
        {value: {writeText: async text => { window.copied = text }}})""")
    # Keep UI fixtures independent of the on-disk review format. Exercise legacy defaults too.
    read_summary = audit.summary

    def summary(attempt):
        if attempt['id'] == other['attempts'][0]['id']:
            return dict(mode='enhanced', status='needs_fix', event=6, cases=8, mismatches=1, skipped=2)
        return read_summary(attempt)

    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, MTB_HISTORY_DIR=tmp), \
            patch('mtb.audit.summary', side_effect=summary), patch('mtb.history.list_tasks', return_value=[]) as local:
        # Archive two different synthetic pairs at the same recorded paths. Leave the rebuild missing.
        attempt = other['attempts'][0]
        with history._transaction() as rollback:
            for event in attempt['events']:
                if 'files' not in event:
                    continue
                data = b'# draft' if event['action'] == 'draft' else b'# final'
                files = {name: data for name in artifacts.PAIR}
                event['digests'] = {name: sha256(data).hexdigest() for name in files}
                if event['action'] != 'rebuild':
                    event['artifact'] = artifacts.save(attempt['id'], artifacts.Snapshot(files),
                                                       event['digests'], rollback)
        page.goto(address)
        one('#query').fill(AMAZON)
        one(f'[data-row="{AMAZON}"] .add').click()
        local.assert_not_called()
        one('[data-act=history]').click()
        expect(one('.no-results')).to_contain_text('No tasks recorded yet')
        expect(one('.no-results [data-act=guide]')).to_be_visible()
        expect(one('.no-results [data-act=examples]')).to_be_visible()
        page.on('request', lambda req: errors.append(req.url) if req.method != 'GET' else None)
        page.on('download', lambda download: errors.append(download.suggested_filename))
        local.return_value = [task, other, batch]
        one('[data-act=history-refresh]').click()
        expect(one('.history-task')).to_have_count(3)
        expect(one('#counts')).to_contain_text('3 of 3 requests · 4 attempts · 1 rebuild')
        one('.history-task summary').first.click()
        expect(one('.history-attempt')).to_have_count(4)
        expect(one('.history-attempt').first).to_contain_text('Attempt 2')
        expect(one('.history-attempt').first).to_contain_text('Previous attempt')
        expect(one('.history-attempt').first).to_contain_text('L4 · Reuse')
        expect(one('.history-attempt').first).to_contain_text('Ask first')
        expect(one('.history-attempt').nth(1)).to_contain_text('Superseded')
        expect(one('.history-attempt').nth(1)).to_contain_text('Approved by user')
        expect(one('.history-attempt').nth(1)).to_contain_text('None')
        expect(one('.history-attempt').nth(1)).to_contain_text('Legacy record without an archive')
        expect(one('.history-task summary').nth(1)).to_contain_text('1 attempt · 1 rebuild')
        note_task = one('.history-task').nth(1)
        note_task.locator('summary').click()
        expect(note_task).to_contain_text('Policy file')
        expect(note_task.locator('summary')).to_contain_text('Completed')
        expect(one('.history-review').first).to_contain_text('Ask at delivery')
        expect(one('.history-review').first).to_contain_text('No independent review')
        expect(note_task.locator('.history-review')).to_contain_text('Review after checks pass')
        expect(note_task.locator('.history-review')).to_contain_text('Fix needed · Event 6 · 8 cases, 1 mismatch · 2 skipped')
        expect(note_task).to_contain_text('Initial policy added later')
        expect(note_task).to_contain_text('Preauthorized proposal')
        expect(note_task).not_to_contain_text('Approved by user')
        expect(note_task.locator('li').last).to_contain_text('Rebuilt identical scripts')
        expect(note_task.locator('li').last).not_to_contain_text('Completed')
        expect(note_task).to_contain_text('<img src=x> = "<svg onload=alert(1)>"')
        expect(note_task).to_contain_text('price = 0')
        expect(note_task).to_contain_text('inStock = false')
        expect(note_task.locator('li img,li svg:not(.command svg)')).to_have_count(0)
        expect(note_task.locator('summary')).to_contain_text('Multiple versions list the same paths')
        expect(note_task).to_contain_text('python3 -m mtb history artifacts 548d26cb8ccdfa43-1')
        draft, final = (note_task.locator('li').nth(i) for i in (4, 5))
        expect(draft).to_contain_text('Archive verified')
        expect(draft).to_contain_text('Verify the files before use.')
        expect(final).to_contain_text('Verify the files before use.')
        expect(note_task.locator('li').last).to_contain_text('Archive missing')
        expect(note_task.locator('li').last).to_contain_text('The scripts at these paths are unverified.')
        expect(one('.history-attempt').last).to_contain_text('Archive failed verification')
        expect(one('#results a,#results button:not([data-act=copy])')).to_have_count(0)
        expect(one('#results button')).to_have_count(2)
        expect(one('.history-attempt').last.locator('dt').filter(has_text='Preauthorized').last
               .locator('+ dd')).to_have_text('inventory')
        expect(one('.history-attempt').last.locator('dt').filter(has_text='User approved')
               .locator('+ dd')).to_have_text('shipment')
        expect(one('.history-task summary').first).to_contain_text('Applied —')
        expect(one('.history-change')).to_contain_text('Search and archive other messages')
        expect(one('.history-task').first).to_contain_text('Outside budget')
        for language in ('en', 'zh'):
            if language == 'zh':
                one('#locale').click()
                expect(one('#title h1')).to_have_text('我的任务')
                expect(one('.history-change')).to_contain_text('应用设计')
                expect(one('#counts')).to_contain_text('3 / 3 条需求 · 4 次尝试 · 1 次重建')
                expect(note_task).to_contain_text('补录原始授权')
                expect(note_task.locator('.history-review')).to_contain_text('基础验收通过后自动审查')
                expect(note_task.locator('.history-review')).to_contain_text('需要修复 · 事件 6 · 8 个用例，1 个与预期不符 · 跳过 2 个')
                expect(note_task).to_contain_text('方案已获预授权')
                expect(note_task).to_contain_text('实例参数')
                expect(note_task).to_contain_text('重建相同脚本')
                expect(draft).to_contain_text('不同版本登记了相同的脚本路径，使用前请先核验。')
                expect(final).to_contain_text('归档校验通过')
                expect(final).to_contain_text('不同版本登记了相同的脚本路径，使用前请先核验。')
                expect(final).to_contain_text('命令行恢复')
                expect(note_task.locator('li').last).to_contain_text('归档缺失')
                expect(one('.history-attempt').last).to_contain_text('归档校验失败')
                expect(one('.history-attempt').nth(1)).to_contain_text('用户单独确认')
                expect(one('.history-attempt').nth(1)).to_contain_text('已被新尝试取代')
            for width in (320, 390, 768, 921, 1280):
                page.set_viewport_size({'width': width, 'height': 980})
                width_ok(page)
                assert one('nav button').evaluate_all('els => els.every(el => el.scrollWidth <= el.clientWidth + 1)')
                if screenshots and width in (390, 1280):
                    page.screenshot(path=screenshots / f'history-{language}-{width}.png', full_page=True)
        for index, event in enumerate((draft, final), 5):
            cmd = (f'python3 -m mtb history restore 548d26cb8ccdfa43-1 --event {index} '
                   f'--out out/restored/548d26cb8ccdfa43-1-{index}')
            expect(event.locator('.command code')).to_have_text(cmd)
            event.locator('[data-act=copy]').click()
            assert page.evaluate('window.copied') == cmd
        one('#history-status').select_option('declined')
        expect(one('.history-task')).to_have_count(1)
        expect(one('#counts')).to_contain_text('1 / 3 条需求 · 2 次尝试 · 0 次重建')
        one('#history-level').select_option('actual-L4')
        expect(one('.no-results')).to_be_visible()
        one('#history-level').select_option('proposed-L4')
        expect(one('.history-task')).to_have_count(1)
        one('#history-app').select_option('mobilegym-plusplus/notes')
        expect(one('.no-results')).to_be_visible()
        one('[data-act=history-clear]').click()
        one('#history-query').fill('chocolates')
        expect(one('.history-task')).to_have_count(1)
        expect(one('.history-task')).to_contain_text('Record a delivery date')
        one('#history-query').fill('inStock')
        expect(one('.history-task')).to_have_count(1)
        expect(one('.history-task')).to_contain_text('Record the price in Notes')
        one('#history-query').fill('initializer')
        expect(one('.history-task')).to_have_count(1)
        one('.history-task summary').click()
        expect(one('.history-attempt')).to_contain_text('private/notes.json')
        assert 'initializer' not in page.url
        one('[data-act=catalog]').click()
        expect(one('.history-task')).to_have_count(0)
        expect(one('.chosen-row')).to_have_count(1)
        hostile = '<img src=untrusted>'
        local.return_value = [dict(other, id=f'{i:016x}', task=hostile) for i in range(13)]
        local.return_value[0]['attempts'] = [dict(other['attempts'][0], id=other['id'] + '-1 && echo unsafe')]
        page.goto(address + '?view=history')
        expect(one('.history-task')).to_have_count(12)
        one('[data-act=history-more]').click()
        expect(one('.history-task')).to_have_count(13)
        expect(one('.history-task').first).to_contain_text(hostile)
        expect(one('.history-task').first.locator('.command')).to_have_count(0)
        expect(one('#results img')).to_have_count(0)
        local.side_effect = ValueError('private path')
        one('[data-act=history-refresh]').click()
        expect(one('#counts')).to_contain_text('Could not read task history')
        expect(one('body')).not_to_contain_text('private path')
        page.close()
    assert not errors, errors


def check_share(browser, address, screenshots):
    """Export in an isolated history. Preview and copy must leave the archive and history untouched."""
    from mtb import __main__ as cli, extensions, share

    demo = Path(__file__).resolve().parents[1] / 'examples' / 'initial-state'
    task = 'Private UI test request'
    page = browser.new_page(viewport={'width': 1280, 'height': 920})
    page.set_default_timeout(5000)
    one = page.locator
    errors, posts = [], []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('download', lambda download: errors.append(download.suggested_filename))
    page.on('request', lambda req: posts.append((req.url, req.post_data_json)) if req.method == 'POST' else None)
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard',
        {value: {writeText: async text => { window.copied = text }}})""")
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, MTB_HISTORY_DIR=str(Path(tmp).resolve() / 'history')), \
            patch.object(extensions, 'REGISTRY', Path(tmp).resolve() / 'extensions'):
        # Small synthetic dependent patches, plus a real initializer. No device or live extensions.
        for name, level, deps in [('parent', 'L2', []), ('child', 'L3', ['parent'])]:
            folder = extensions.REGISTRY / SONORA / name
            folder.mkdir(parents=True)
            meta = dict(summary=name, capabilities=[name], base=records()[SONORA]['fingerprint'], level=level, requires=deps)
            (folder / 'manifest.json').write_text(json.dumps(meta), encoding='utf-8')
            changes = [dict(path='index.html', before=name, after='edit')]
            (folder / 'changes.json').write_text(json.dumps(changes), encoding='utf-8')
        apps = json.loads((demo / 'selection.json').read_bytes())['apps'] + [SONORA]
        args = ['export', *[item for key in apps for item in ('--app', key)], '--task', task,
                '--initializer', str(demo / 'initializer.py'), '--extension', SONORA + '/child',
                '--judge', str(demo / 'judge.py'), '--out', str(Path(tmp) / 'export'),
                '--allow', 'L1', '--allow', 'L2', '--allow', 'L3']
        with patch.object(cli, 'print_json') as output:
            assert cli.export_task(cli.parser().parse_args(args)) == 0
        attempt = output.call_args.args[0]['attempt']
        before = history.list_tasks()
        event = len(before[0]['attempts'][0]['events'])
        info = share.preview(attempt, event)
        ids = {item['level']: item['id'] for item in info['components']}
        command = f"python3 -m mtb share draft {attempt} --event {event} --revision {info['revision']}"
        for lang, width in [('en', 1280), ('zh', 320)]:
            page.set_viewport_size({'width': width, 'height': 920})
            page.goto(address + '?view=history&lang=' + lang)
            one('.history-task summary').click()
            button = one('[data-act=share-task]')
            expect(button).to_have_attribute('data-attempt', attempt)
            expect(button).to_have_attribute('data-event', str(event))
            button.click()
            expect(one('#share-whole')).to_be_checked()
            expect(one('#dialog-title')).to_have_text('Share your task' if lang == 'en' else '分享任务')
            expect(one('#dialog')).to_contain_text(info['revision'][:12])
            expect(one('#share-files')).to_contain_text('judge.py')
            one('#share-generate').click()
            prompt = one('#share-prompt').input_value()
            assert command in prompt and '--only' not in prompt and task not in prompt and tmp not in prompt
            for item in ('@AGENTS.md', '@.agents/skills/mtb-share-task/SKILL.md', '@docs/community.md'):
                assert item in prompt
            one('#share-parts').check()
            expect(one('#share-prompt')).to_be_hidden()
            expect(one('#share-copy')).to_be_hidden()
            expect(one('#share-files')).to_be_hidden()
            expect(one('#share-generate')).to_be_disabled()
            for level in ('L3', 'L1'):
                one(f'#share-components input[value="{ids[level]}"]').check()
            expect(one('#share-dependencies')).to_contain_text(ids['L2'])
            one('#share-generate').click()
            one('#share-copy').click()
            copied = page.evaluate('window.copied')
            assert copied == one('#share-prompt').input_value() and command in copied
            assert copied.count('--only ') == 2 and ids['L2'] not in copied and task not in copied and tmp not in copied
            assert all('--only ' + ids[level] in copied for level in ('L3', 'L1'))
            width_ok(page)
            assert one('#dialog').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            if screenshots:
                page.screenshot(path=screenshots / f'share-{lang}-{width}.png')
            one('#dialog [data-act=close]').click()
        assert posts == [(address + 'api/share-preview', dict(attempt=attempt, event=event, lang=lang))
                         for lang in ('en', 'zh')]
        assert history.list_tasks() == before and share.preview(attempt, event) == info
        page.close()
    assert not errors, errors


def check_community(browser, address, screenshots):
    """Browse versioned submissions, follow dependencies, reuse via prompt and compare ZIPs to the CLI."""
    from mtb import community

    approved = community.Collection()
    page = browser.new_page(viewport={'width': 1280, 'height': 940})
    page.set_default_timeout(6000)
    one = page.locator
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard',
        {value: {writeText: async text => { window.copied = text }}})""")

    def download(kind, slug):
        item = approved.get(slug + '@1', kind != 'component')
        with page.expect_download() as waiting:
            one(f'[data-act=community-download][data-kind={kind}]').click()
        assert waiting.value.suggested_filename == f'mtb-{kind}-{slug}-v1.zip'
        with ZipFile(waiting.value.path()) as archive:
            expected = ({name: data.encode() for name, data in approved.build(item).items()}
                        if kind == 'task' else approved.sources(item))
            assert sorted(archive.namelist()) == sorted(expected)
            for name, data in expected.items():
                assert archive.read(name) == data, name

    def reuse(ref):
        one('[data-act=community-prompt]').click()
        one('#community-change').fill('Make a new task for this app.')
        one('[data-act=community-copy]').click()
        prompt = page.evaluate('window.copied')
        assert prompt == one('#community-prompt').input_value()
        for item in (ref, '@docs/community.md', '@.agents/skills/mtb-build-task/SKILL.md', 'L1–L4',
                     'Make a new task for this app.'):
            assert item in prompt
        assert one('#dialog').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        one('#dialog [data-act=close]').click()
        one('[data-reference]').click()
        shared = page.evaluate('window.copied')
        item = approved.get(ref, ref == 'sms@1')
        operation = 'export' if item.task else 'get'
        assert shared == (f'python3 -m mtb community {operation} {ref} --revision '
                          f'{approved.version_digest(item)} --out out/{item.meta["id"]}')

    for lang, width in [('en', 1280), ('zh', 320)]:
        page.set_viewport_size({'width': width, 'height': 940})
        page.goto(address + '?lang=' + lang)
        one('nav [data-act=community]').click()
        expect(one('#title h1')).to_have_text('Community' if lang == 'en' else '社区')
        expect(one('#title [data-act=history]')).to_be_visible()
        for tab, keys in [('extensions', ['button-contrast', 'checkout-preview', 'class-schedule', 'matching-phones']),
                          ('apps', ['sms-tables']), ('tasks', ['sms', 'prices', 'classes', 'diary'])]:
            one(f'[data-act=community-tab][data-tab={tab}]').click()
            for key in keys:
                expect(one(f'[data-act=community-open][data-key="{key}@1"]')).to_be_visible()
            width_ok(page)
        if screenshots:
            page.screenshot(path=screenshots / f'community-{lang}-{width}.png', full_page=True)
        one('#community-query').fill('no-such-community-task-1234')
        expect(one('[data-act=community-open]')).to_have_count(0)
        one('[data-act=community-reset]').click()
        one('[data-act=community-open][data-key="sms@1"]').click()
        assert parse_qs(urlsplit(page.url).query)['task'] == ['sms@1']
        width_ok(page)
        reuse('sms@1')
        if lang == 'en':
            download('task', 'sms')
            download('source', 'sms')
        one('[data-act=community-open][data-key="sms-tables@1"]').click()
        assert parse_qs(urlsplit(page.url).query)['component'] == ['sms-tables@1']
        width_ok(page)
        reuse('sms-tables@1')
        if lang == 'zh':
            download('component', 'sms-tables')
        page.reload()
        expect(one('[data-act=community-download][data-kind=component]')).to_be_visible()
        expect(one('[data-act=community-open][data-key="sms@1"]')).to_be_visible()
    page.close()
    assert not errors, errors


def check_cases(browser, address, screenshots):
    """The public reports have their own URLs, allowlisted outputs and editor state."""
    page = browser.new_page(viewport={'width': 1440, 'height': 940})
    page.set_default_timeout(5000)
    one = page.locator
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.goto(address + '?view=overview')
    expect(one('nav button')).to_have_text(['Overview', 'Examples', 'App Catalog', 'Sources', 'Community', 'My Tasks'])
    expect(one('#intro-detail')).to_have_attribute('data-case', 'pickup-two')
    one('#overview [data-story=diary]').click()
    one('#intro-detail[data-case=diary]').click()
    expect(one('.case-detail')).to_be_visible()
    assert 'case=diary' in page.url
    page.go_back()
    expect(one('#overview')).to_be_visible()
    one('nav [data-act=examples]').click()
    entries = case_index()
    expect(one('.case-card')).to_have_count(len(entries))
    expect(one('[data-act=more-l0]')).to_have_count(0)
    for level in ['L0', 'L1', 'L2', 'L3', 'L4', '']:
        one(f'.case-filters [data-level="{level}"]').click()
        expect(one('.case-card')).to_have_count(sum(not level or level in c['levels'] for c in entries))
    count = 0
    for c in entries:
        key = c['id']
        one(f'.case-card [data-case="{key}"]').click()
        page.reload()
        expect(one('#title h1')).to_have_text(c['title'][0])
        expect(one('.case-checks li')).to_have_count(len(c['checks']))
        expect(one('.case-step')).to_have_count(len(c['changes']))
        expect(one('.case-request')).to_contain_text(c['task'][0])
        if key == 'prices':
            one('#locale').click()
            expect(one('.case-request')).to_contain_text(c['task'][1])
            if screenshots:
                page.screenshot(path=screenshots / 'prices-zh.png', full_page=True)
            for width in (320, 390, 760, 921, 1440):
                page.set_viewport_size({'width': width, 'height': 900})
                width_ok(page)
            one('#locale').click()
        if c['revision']:
            expect(one('.case-version')).to_have_count(int(c.get('historical', False)))
            expect(one('.case-recheck')).to_have_count(int(bool(c.get('rechecked'))))
            pair = reviewed_pair(dict(id=key, revision=c['revision']))
            one('.case-detail details summary').first.click()
            expect(one('.case-detail details').first).to_contain_text(c['instruction'])
            one('[data-act=case-preview]').click()
            for name, value in pair.items():
                one('.case-tabs button').filter(has_text=name).click()
                assert one('.case-code').text_content() == value
            if key == 'diary' and screenshots:
                page.screenshot(path=screenshots / 'case-files.png')
            with page.expect_download() as pending:
                one('#dialog [data-act=case-zip]').click()
            assert pending.value.suggested_filename == f'mtb-{key}.zip'
            with ZipFile(pending.value.path()) as z:
                assert sorted(z.namelist()) == sorted(pair)
                for name, value in pair.items():
                    assert z.read(name) == value.encode()
            page.keyboard.press('Escape')
            count += 1
        else:
            expect(one('[data-act=case-zip], [data-act=case-preview]')).to_have_count(0)
            expect(one('.case-detail')).to_contain_text('Only the test report')
        one('#title [data-act=examples]').click()
        assert 'case=' not in page.url
    for width in (320, 390, 1440):
        page.set_viewport_size({'width': width, 'height': 900})
        width_ok(page)
        if screenshots and width == 390:
            page.screenshot(path=screenshots / 'cases-mobile.png')
    one('#case-query').fill('行信')
    expect(one('.case-card')).to_have_count(1)
    one('.case-card [data-case=sms]').click()
    expect(one('.case-detail')).to_contain_text('does not read Android messages')
    one('#locale').click()
    expect(one('.case-detail .case-apps')).to_contain_text('行信')
    one('#title [data-act=examples]').click()
    expect(one('#case-query')).to_have_value('行信')
    one('#case-query').fill('语音信箱')
    expect(one('.case-card [title="local/voicemail"] .case-app-name')).to_have_text('语音信箱')
    expect(one('.case-card [title="local/voicemail"] small')).to_have_text('本地原型 · 仅报告')
    one('#case-query').fill('parcel-desk')
    expect(one('.case-card [title="local/parcel-desk"] .case-app-name')).to_have_text('包裹代收处')
    expect(one('.case-card [title="local/parcel-desk"] small')).to_have_text('案例自带模拟应用')
    one('#case-query').fill('nonexistent-case')
    expect(one('.case-grid .no-results')).to_be_visible()
    one('#case-query').fill('')
    one('#locale').click()
    one('.case-card [data-case=brief]').click()
    one('.case-detail .case-config').click()
    expect(one('#setup-variant')).to_have_value('example/day-brief')
    assert 'case=' not in page.url
    page.goto(address)
    one('#query').fill(AMAZON)
    one(f'[data-row="{AMAZON}"] .add').click()
    one('nav [data-act=examples]').click()
    one('.case-card [data-case=brief]').click()
    one('nav [data-act=catalog]').click()
    expect(one('.chosen-row')).to_have_count(1)
    assert not errors, errors
    page.close()
    return count


def check_overview_levels(page):
    """Each level needs its own full row, even inside the local catalog's stylesheet."""
    rows = page.locator('.intro-levels > div')
    expect(rows.locator('dt span')).to_have_text(['L0', 'L1', 'L2', 'L3', 'L4'])
    boxes = rows.evaluate_all('els => els.map(el => el.getBoundingClientRect().toJSON())')
    for prev, curr in zip(boxes, boxes[1:]):
        assert curr['top'] >= prev['bottom'] and curr['left'] == prev['left'], boxes


def check_home(browser, address, screenshots):
    for src in [address + 'about/', (Path(__file__).resolve().parents[1] / 'site/index.html').as_uri()]:
        page = browser.new_page(viewport={'width': 1400, 'height': 940})
        page.set_default_timeout(4500)
        one = page.locator
        problems = []
        page.on('pageerror', lambda err: problems.append(str(err)))
        page.on('request', lambda req: problems.append(req.url) if not req.url.startswith(src.rsplit('/', 1)[0] + '/') else None)
        page.goto(src)
        expect(one('html')).to_have_attribute('lang', 'en')
        expect(one('#intro-prompt')).to_contain_text('@.agents/skills/mtb-build-task/SKILL.md')
        expect(one('#browse-cmd')).to_have_text('python3 -m mtb browse')
        expect(one('video')).to_have_count(0)
        one('.intro-watch').click()
        expect(one('.intro-player video')).to_have_attribute('src', './demo/en.mp4')
        page.keyboard.press('Escape')
        expect(one('.intro-player')).to_have_count(0)
        expect(one('#intro-task')).to_be_visible()
        expect(one('#intro-prompt')).to_be_hidden()
        # A direct file: visit can lack clipboard permissions. Exercise the manual path.
        page.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined})")
        one('[data-story=prices]').click()
        one('[data-copy=intro-prompt]').click()
        expect(one('#intro-prompt')).to_be_visible()
        assert page.evaluate('getSelection().toString()') == one('#intro-prompt').text_content()
        expect(one('#intro-prompt')).to_contain_text('mobilegym-plusplus/jingdong')
        one('.intro-example summary').click()
        one('[data-story=diary]').click()
        one('.intro-example summary').click()
        expect(one('#intro-prompt')).to_be_visible()
        one('.intro-example summary').click()
        expect(one('.intro-how li')).to_have_count(3)
        expect(one('form, input, [data-act=export], [data-act=history]')).to_have_count(0)
        if screenshots and src.startswith('http'):
            page.screenshot(path=screenshots / 'homepage.png', full_page=True)
        descriptions = set()
        for index, score in enumerate((0, 0, 1, 0)):
            one(f'[data-stage="{index}"]').click()
            expect(one('#score')).to_have_text(f'{score} / 1')
            descriptions.add(one('#stage-detail').inner_text())
        assert len(descriptions) == 4
        for lang in ('zh-CN', 'en'):
            one('#locale').click()
            expect(one('html')).to_have_attribute('lang', lang)
            expect(one('#export-cmd')).to_contain_text('--instruction-lang ' + lang[:2])
            for required in ('@docs/review.md', 'python3 -m mtb history start --task', 'L1–L4',
                             '--ask --review ask', '@.agents/skills/mtb-review-evaluator/SKILL.md', '@docs/evaluator-review.md'):
                expect(one('#intro-prompt')).to_contain_text(required)
            for width in (320, 390, 660, 790, 800, 1024, 1440):
                page.set_viewport_size({'width': width, 'height': 880})
                width_ok(page)
                check_overview_levels(page)
        assert not problems, problems
        page.close()


def check_source_jump(page, link, target, *, keyboard=False, screenshot=None):
    """Visit a source card and return to the same selected apps and catalog location."""
    one = page.locator
    expect(link).to_have_attribute('data-source', target)
    expect(link).to_have_attribute('aria-label', 'View source for ' + target)
    params = parse_qs(urlsplit(link.get_attribute('href')).query)
    assert params['view'] == ['sources'] and params['source'] == [target]
    query = one('#query').input_value()
    source = one('#source').input_value()
    selection = one('.chosen-row').all_text_contents()
    link.scroll_into_view_if_needed()
    scroll = page.evaluate('window.scrollY')
    if keyboard:
        link.press('Enter')
    else:
        link.locator('.source-symbol').click()

    card = one('.source-card.highlighted')
    expect(card).to_be_focused()
    expect(card).to_be_in_viewport()
    expect(card.locator('h2')).to_have_text(target)
    expect(one('#source-query')).to_have_value('')
    expect(one('#papers-only')).not_to_be_checked()
    expect(one('#dialog')).not_to_be_visible()
    assert parse_qs(urlsplit(page.url).query)['source'] == [target]
    if screenshot:
        screenshot()
    if keyboard:
        page.go_back()
        expect(link).to_be_focused()
        page.go_forward()
        expect(card).to_be_focused()
        expect(card.locator('h2')).to_have_text(target)
    card.locator('[data-act=source-back]').click()
    expect(link).to_be_focused()
    expect(link).to_be_in_viewport()
    expect(one('#query')).to_have_value(query)
    expect(one('#source')).to_have_value(source)
    assert one('.chosen-row').all_text_contents() == selection
    assert abs(page.evaluate('window.scrollY') - scroll) <= 1
    assert 'source' not in parse_qs(urlsplit(page.url).query)


def check_handoff(page, shot):
    one = page.locator
    one('nav [data-act=sources]').click()
    assert 'view=sources' in page.url
    expect(one('#workbench')).to_be_hidden()
    expect(one('#task-start')).to_be_hidden()
    sources = json.loads((Path(__file__).resolve().parents[1] / 'mtb/data/sources.json').read_text('utf-8'))
    expect(one('.source-card')).to_have_count(len(sources))
    for name, meta in sources.items():
        card = one('.source-card').filter(has=one(f'[data-source="{name}"]'))
        if meta['title']:
            expect(card).to_contain_text(meta['title'])
        urls = {meta[field] for field in ('paper', 'code', 'home', 'data') if meta[field]}
        urls.update(item['url'] for item in meta.get('related', []))
        assert set(card.locator('.source-links a').evaluate_all('els => els.map(el=>el.getAttribute("href"))')) == urls
    shot('sources')
    one('#papers-only').check()
    expect(one('.source-card')).to_have_count(sum(bool(m['paper']) for m in sources.values()))
    one('#source-query').fill('openmobile-2')
    expect(one('.source-card')).to_have_count(1)
    for width in (320, 390, 768, 921, 1440):
        page.set_viewport_size({'width': width, 'height': 880})
        width_ok(page)
    one('#source-query').fill('ScaleWoB')
    one('[data-source=ScaleWoB]').click()
    expect(one('#source')).to_have_value('ScaleWoB')
    one('[data-by=source]').click()
    expect(one('.source-links')).to_contain_text('Paper')
    check_source_jump(page, one('.group-title a.source-jump'), 'ScaleWoB',
                      keyboard=True, screenshot=lambda: shot('source-jump'))
    one('[data-by=app]').click()
    one('#query').fill('scalewob/taobao')
    row = one('[data-row="scalewob/taobao"]')
    row.locator('.open-version').click()
    expect(one('#dialog .source-links')).to_contain_text('Paper')
    page.keyboard.press('Escape')
    btn = row.locator('.add')
    for width in (1121, 1440):
        page.set_viewport_size({'width': width, 'height': 880})
        if btn.get_attribute('aria-pressed') == 'true':
            btn.click()
        before = btn.bounding_box()
        btn.click()
        expect(btn.locator('span')).to_have_text('Added')
        after = btn.bounding_box()
        assert (before['width'], before['height']) == (after['width'], after['height'])
        assert btn.evaluate('el => el.scrollWidth <= el.clientWidth && el.querySelector("span").clientHeight < 24')
    shot('setup')
    page.set_viewport_size({'width': 390, 'height': 844})
    check_source_jump(page, row.locator('a.source-jump'), 'ScaleWoB', screenshot=lambda: shot('source-mobile'))
    page.set_viewport_size({'width': 1440, 'height': 880})
    expect(one('#selection [data-act=settings]')).to_have_count(0)
    expect(one('#selection')).not_to_contain_text('taobao.cart')
    assert 'observe' not in save_json(page)
    for language, name in [('en', 'Web snapshot'), ('zh-CN', '网页冻结')]:
        if language == 'zh-CN':
            one('#locale').click()
        row.locator('.open-version').click()
        one('#dialog .evidence summary').click()
        expect(one('#dialog')).to_contain_text(name)
        expect(one('#dialog')).to_contain_text('certificate' if language == 'en' else '证书')
        expect(one('#dialog')).not_to_contain_text('taobao.cart')
        expect(one('#dialog input,#dialog select,#dialog [data-act=settings]')).to_have_count(0)
        if language == 'zh-CN':
            shot('capabilities-zh')
        page.keyboard.press('Escape')
    one('#locked').check()
    one('nav [data-act=examples]').click()
    expect(one('#task-start [data-act=guide]')).to_be_in_viewport()
    one('#task-start [data-act=guide]').click()
    task = '请比较购物车中的数量 <img src=x>'
    expect(one('#dialog')).to_contain_text('我的任务')
    one('#task-text').fill(task)
    one('[data-act=generate]').click()
    expect(one('#prompt-text')).to_be_visible()
    prompt = one('#prompt-text').input_value()
    for reference in ['@AGENTS.md', '@.agents/skills/mtb-build-task/SKILL.md', '@docs/authoring.md',
                      '@docs/initial.md', '@docs/review.md']:
        assert reference in prompt
    payload = json.loads(prompt[prompt.index('{'):])
    assert payload['selection'] == 'required' and payload['task'] == task
    assert 'observe' not in payload['plan'] and 'taobao.cart' not in prompt
    assert 'python3 -m mtb show' in prompt and '按需配置 observe' in prompt
    expect(one('#dialog img')).to_have_count(0)
    one('[data-act=copy-prompt]').click()
    expect(one('#toast')).to_contain_text('已复制')
    assert page.evaluate('navigator.clipboard.readText()') == prompt
    expect(one('#prompt-apps')).to_have_value('required')
    one('#prompt-apps').select_option('candidates')
    expect(one('#prompt-text')).not_to_be_visible()
    one('[data-act=generate]').click()
    expect(one('#prompt-text')).to_be_visible()
    alternate = one('#prompt-text').input_value()
    alt = json.loads(alternate[alternate.index('{'):])
    assert alt['selection'] == 'candidates' and not alt['plan']['locked']
    assert alt['apps'] == payload['apps'] and alt['plan']['apps'] == payload['plan']['apps']
    one('#prompt-apps').select_option('none')
    expect(one('#version-details')).not_to_be_visible()
    expect(one('#prompt-text')).not_to_be_visible()
    one('[data-act=generate]').click()
    expect(one('#prompt-text')).to_be_visible()
    revised = one('#prompt-text').input_value()
    assert 'scalewob/taobao' not in revised
    one('#task-text').fill('')
    expect(one('[data-act=generate]')).to_be_disabled()
    expect(one('[data-act=copy-prompt]')).not_to_be_visible()
    page.keyboard.press('Escape')
    one('#locale').click()
    shot('tasks')
    one('nav [data-act=catalog]').click()
    one('[data-act=empty]').click()
    one('[data-act=clear]').click()
    page.set_viewport_size({'width': 1440, 'height': 950})


def check_sms_catalog(browser, address, screenshots):
    page = browser.new_page(viewport={'width': 1280, 'height': 900})
    page.set_default_timeout(6000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    one = page.locator
    page.goto(address + '?view=catalog&lang=zh')
    one('#query').fill('行信')
    row = one('[data-row="mtb/sms-tables"]')
    expect(one('#results')).to_contain_text('行信')
    expect(row).to_contain_text('项目自建应用')
    expect(row.locator('.preview')).to_have_attribute('href', '/preview/sms-tables/')
    with page.expect_popup() as popup:
        row.locator('.preview').click()
    preview = popup.value
    preview.set_default_timeout(5000)
    preview.set_viewport_size({'width': 390, 'height': 844})
    expect(preview.locator('main')).to_contain_text('收到新短信时')
    assert preview.evaluate("self.origin === 'null' && !window.opener")
    assert preview.evaluate("getComputedStyle(document.querySelector('nav')).display !== 'block'")
    preview.get_by_text('发信台', exact=True).click()
    preview.locator('.samples button').first.click()
    preview.get_by_text('投递短信', exact=True).click()
    preview.get_by_text('收件箱', exact=True).click()
    expect(preview.locator('article')).to_have_count(3)
    if screenshots:
        preview.screenshot(path=screenshots / 'sms-inbox.png')
    preview.reload()
    preview.get_by_text('收件箱', exact=True).click()
    expect(preview.locator('article')).to_have_count(2)
    preview.close()
    row.locator('.add').click()
    selection = save_json(page)
    assert selection['apps'] == ['mtb/sms-tables']
    with page.expect_download() as download:
        one('[data-act=setup]').click()
    assert download.value.path().read_bytes() == scripts(selection)['setup.py'].encode()
    page.keyboard.press('Escape')
    one('#task-start [data-act=guide]').click()
    expect(one('#prompt-reuse')).to_contain_text('L4')
    one('#prompt-apps').select_option('none')
    expect(one('#prompt-reuse')).to_be_hidden()
    page.keyboard.press('Escape')
    row.locator('.open-version').click()
    expect(one('#dialog .preview')).to_have_attribute('href', '/preview/sms-tables/')
    if screenshots:
        page.screenshot(path=screenshots / 'sms-details.png')
    one('#dialog .sample-links [data-case=sms]').click()
    expect(one('#dialog')).to_be_hidden()
    expect(one('.case-detail .preview')).to_have_attribute('href', '/preview/sms-tables/')
    one('.case-detail [data-act=details]').click()
    expect(one('#dialog')).to_contain_text('mtb/sms-tables')
    page.keyboard.press('Escape')
    one('nav [data-act=sources]').click()
    source = one('.source-card').filter(has=one('[data-source="Mobile Task Bridge"]'))
    expect(source).to_contain_text('项目自建应用')
    expect(source.locator('.preview')).to_have_attribute('href', '/preview/sms-tables/')
    source.locator('[data-case=sms]').click()
    expect(one('.case-detail')).to_be_visible()
    assert not errors, errors
    page.close()


def check_gallery(page, shot):
    """Fixed and editable configurations share a card and retain distinct evaluators."""
    one = page.locator
    cards = one('.case-grid .case-card[data-sample]')
    groups = {r['group'] for r in sample_index() if not r.get('adapter')}
    expected = groups | {TEMPLATE_GROUPS.get(k, 'example/' + k) for k in EXAMPLES}
    found = cards.evaluate_all('els => els.map(el => el.dataset.sample)')
    assert set(found) == expected and len(found) == len(expected)
    assert cards.locator('.case-config').count() == len(expected)
    expect(one('#case-count')).to_have_text(str(len(case_index())))
    expect(one('#title [data-act=import]')).to_have_count(1)
    expect(one('[data-sample=brief] .source-count')).to_have_text('4 apps · 2 or 4 sources')
    expect(one('[data-sample=venue-calendar]')).to_contain_text("Liam")
    expect(one('[data-sample=price-watch]')).to_contain_text("Sony WH-1000XM5")
    for key, example in EXAMPLES.items():
        group = TEMPLATE_GROUPS.get(key, 'example/' + key)
        card = one(f'.case-card[data-sample="{group}"]')
        apps = [records()[app] for app in example['apps']]
        sources = {app['source'] for app in apps}
        ids = card.locator('.case-apps > span').evaluate_all('els => els.map(el => el.title)')
        sample_id = card.locator('.case-config').get_attribute('data-id')
        featured = next((row for row in sample_index() if row['id'] == sample_id), example)
        assert ids == featured['apps'], (key, ids)
        if key in SHOWCASE:
            assert len(sources) == SHOWCASE[key] == len(apps)
            assert all(a['driver'] and not a['requires_local'] for a in apps)
    page.evaluate('window.scrollTo(0,0)')
    shot('examples')
    for locale in ('en', 'zh'):
        if locale == 'zh':
            one('#locale').click()
        one('[data-sample=pickup-two] .case-config').click()
        control = one('#editor .pickup-control div')
        expect(control).to_have_count(2)
        expect(control.first).to_contain_text('MobileGym++')
        expect(control.first).to_contain_text('1 pending parcel' if locale == 'en' else '1 件待取')
        expect(control.last).to_contain_text('ScaleWoB')
        expect(control.last).to_contain_text('12 pending parcels' if locale == 'en' else '12 件待取')
        heading = 'Why this combination?' if locale == 'en' else '为什么选择这个组合？'
        expect(one('#editor .setup-reason h3')).to_have_text(heading)
        for width in (320, 390, 768, 1100, 1440):
            page.set_viewport_size({'width': width, 'height': 950})
            width_ok(page)
            assert cards.evaluate_all('cards => cards.every(el => el.scrollWidth <= el.clientWidth)')
            assert control.evaluate_all('rows => rows.every(el => el.scrollWidth <= el.clientWidth)')
            if width in (390, 1440):
                one('#editor').evaluate('e => e.scrollIntoView({block:"start"})')
                shot(f'pickup-comparison-{locale}-{width}')
        one('#editor [data-act=dismiss-fixed]').click()
        expect(one('#editor .setup-reason')).to_have_count(0)
    one('#locale').click()


def check_workspace(browser, address, tmp, screenshots):
    problems = []
    page = browser.new_page(viewport={'width': 1440, 'height': 950},
                            permissions=['clipboard-read', 'clipboard-write'])
    page.set_default_timeout(6000)
    page.on('pageerror', lambda exc: problems.append(str(exc)))
    page.on('request', lambda req: problems.append(req.url) if not req.url.startswith((address, 'blob:')) else None)
    page.on('console', lambda msg: problems.append(msg.text) if msg.type == 'error' and '400' not in msg.text else None)
    one = page.locator
    exports = 0

    def shot(name):
        width_ok(page)
        if screenshots:
            if name in ('examples', 'source-jump', 'day-brief', 'catalog', 'catalog-zh'):
                expect(one('#toast')).to_be_hidden()
            page.screenshot(path=screenshots / (name + '.png'), animations='disabled')

    def export(raw):
        nonlocal exports
        assert_zip(page, raw)
        exports += 1

    def pick(key):
        one('#query').fill(key)
        one(f'[data-row="{key}"] .add').click()

    def configure(key):
        one(f'[data-act=settings][data-id="{key}"]').click()
        expect(one('#dialog [data-query],#dialog [data-table]')).to_have_count(0)
        expect(one('#dialog input,#dialog select')).to_have_count(1)

    def empty():
        one('[data-act=empty]').click()
        expect(one('.chosen-row')).to_have_count(0)

    def apply():
        one('[data-act=apply]').click()

    def import_selection(raw):
        one('#import').set_input_files({'name': 'selection.json', 'mimeType': 'application/json',
                                        'buffer': json.dumps(raw).encode()})
        expect(one('.chosen-row')).to_have_count(len(raw['apps']))

    page.goto(address+'?view=sources&source=MobileGym%2B%2B&lang=zh')
    active = one('.source-card.highlighted')
    expect(active).to_be_focused()
    expect(active).to_be_in_viewport()
    expect(active.locator('h2')).to_have_text('MobileGym++')
    active.locator('[data-act=source-back]').click()
    expect(one('#query')).to_be_visible()
    assert 'source=' not in page.url
    page.goto(address+'?view=mai')
    expect(one('#mai-app')).to_be_visible()
    expect(one('nav .current')).to_have_text('Sources')
    one('[data-act=originals-back]').click()
    expect(one('.source-card.highlighted h2')).to_have_text('MAI-Gym')
    page.goto(address+'?view=samples&lang=zh')
    expect(one('.case-card').first).to_be_visible()
    expect(one('#title h1')).to_have_text('实测案例')
    expect(one('html')).to_have_attribute('lang', 'zh-CN')
    shot('fixed-zh')
    one('nav [data-act=catalog]').click()
    assert 'view=' not in page.url
    page.goto(address)
    expect(one('#results .card')).to_have_count(12)
    expect(one('html')).to_have_attribute('lang', 'en')
    expect(one('input[type=search]')).to_have_count(1)
    expect(one('textarea,#task,[data-action=recommend]')).to_have_count(0)
    expect(one('.group-title').first).to_contain_text('Alipay')
    expect(one('nav button').first).to_have_attribute('data-act', 'overview')
    one('nav [data-act=overview]').click()
    expect(one('#overview')).to_be_visible()
    expect(one('#board')).to_be_hidden()
    expect(one('#intro-prompt')).to_contain_text('@AGENTS.md')
    assert 'view=overview' in page.url
    page.reload()
    expect(one('#score')).to_have_text('1 / 1')
    one('[data-stage="1"]').click()
    expect(one('#score')).to_have_text('0 / 1')
    one('#locale').click()
    expect(one('nav button').first).to_have_text('项目介绍')
    expect(one('#score')).to_have_text('0 / 1')
    shot('overview-zh')
    one('.intro-watch').click()
    expect(one('.intro-player video')).to_have_attribute('src', './about/demo/zh.mp4')
    page.mouse.click(2, 2)
    expect(one('.intro-player')).to_have_count(0)
    for width in (320, 390, 760, 850, 851, 921, 1080, 1081, 1440):
        page.set_viewport_size({'width': width, 'height': 880})
        width_ok(page)
        check_overview_levels(page)
    page.set_viewport_size({'width': 1440, 'height': 940})
    one('#locale').click()
    check_overview_levels(page)
    one('#overview [data-act=guide]').click()
    expect(one('#dialog')).to_contain_text('Open this project in your coding agent')
    page.keyboard.press('Escape')
    one('#overview [data-act=catalog]').click()
    expect(one('#board')).to_be_visible()
    expect(one('#level,[data-act=levels]')).to_have_count(0)
    expect(one('#includeReference')).not_to_be_checked()
    expect(one('#counts')).to_contain_text(f"{sum(bool(a['driver']) for a in records().values())} versions")
    expect(one('#acquisition')).to_have_attribute('aria-label', 'Resource type')
    expect(one('.version .stage.plan,.version .stage.state,.version .stage.launch')).to_have_count(0)
    shot('catalog')
    check_handoff(page, shot)
    check_search(page)
    one('#query').fill('upstream/simple-clock')
    version = one('[data-row="upstream/simple-clock"]')
    expect(version.locator('.preview')).to_have_attribute('href', records()['upstream/simple-clock']['screenshot'])
    version.locator('.open-version').click()
    expect(one('#dialog')).to_contain_text('GitHub Releases')
    expect(one('#dialog')).to_contain_text('Project')
    page.keyboard.press('Escape')
    one('#query').fill('upstream/grit')
    grit = one('[data-row="upstream/grit"]')
    expect(grit.locator('.preview')).to_have_attribute('href', records()['upstream/grit']['preview'])
    grit.locator('.open-version').click()
    expect(one('#dialog')).to_contain_text('updated upstream')
    page.keyboard.press('Escape')
    one('#query').fill('trace2world/alipay')
    expect(one('[data-row="trace2world/alipay"]')).to_have_count(0)
    one('#includeReference').check()
    one('[data-row="trace2world/alipay"] .open-version').click()
    expect(one('#dialog')).to_contain_text('episode service')
    expect(one('#dialog .other-plans button')).to_have_count(len(records()['trace2world/alipay']['other_plans']))
    one('#dialog .other-plans [data-id="mobilegym/alipay"]').click()
    expect(one('#dialog')).to_contain_text('org.mtb.classic.alipay')
    expect(one('#dialog .other-plans')).to_have_count(0)
    page.keyboard.press('Escape')
    one('#query').fill('')
    one('#includeReference').uncheck()
    # Every data shape should render without a script error. All links stay inert in this test.
    sizes = page.evaluate("""() => {
        let settingsCount=0
        const original=serialize()
        for (const a of all) {
            loadSelection({apps:[a.id]})
            details(a.id)
            if (!document.querySelector('.links a')) throw Error('Missing source for '+a.id)
            if ((a.stage==='verified')!==!!document.querySelector('#dialog .sample-links button')) {
                throw Error('Missing or misplaced tested task link for '+a.id)
            }
            if (!a.driver && !document.querySelector('#dialog').textContent.includes(a.missing_input.en)) {
                throw Error('Missing dependency notes for '+a.id)
            }
            const expected=a.driver==='digiworld'
            if (document.querySelector('#dialog #login')) throw Error('Unexpected sign-in control')
            if (!!document.querySelector('#dialog [data-act=settings]')!==expected ||
                chosenRow(a).includes('data-act="settings"')!==expected ||
                document.querySelector('#dialog input,#dialog select')) throw Error('Unexpected controls for '+a.id)
            clearDialog()
            if (expected) {
                settings(a.id)
                const fields=[...document.querySelectorAll('#dialog input,#dialog select')].map(el=>el.id)
                if (fields.join()!=='restore') throw Error('Unexpected settings for '+a.id)
                clearDialog()
                settingsCount++
            }
        }
        loadSelection(original)
        return [all.length,settingsCount]
    }""")
    assert sizes == [len(records()), sum(a['driver'] == 'digiworld' for a in records().values())]
    print('Checked all details and options', sizes)
    for lang in ('zh-CN', 'en'):
        one('#locale').click()
        expect(one('html')).to_have_attribute('lang', lang)
        for width in (320, 375, 390, 425, 661, 768, 920, 921, 1024, 1121, 1440):
            page.set_viewport_size({'width': width, 'height': 860})
            width_ok(page)
            if width == 390:
                shot('mobile-' + lang)
        if lang == 'zh-CN':
            shot('catalog-zh')
            expect(one('.references')).to_contain_text('包含仅收录应用')
    exports += check_detail_downloads(page, shot)
    one('[data-type=open_source]').click()
    clients = [a for a in records().values() if a['driver'] and a['app_type'] == 'open_source']
    expect(one('#counts')).to_contain_text(f"{len({a['name'] for a in clients})} apps · {len(clients)} versions")
    one('[data-act=extra]').click()
    one('#usedBy').select_option('AndroidWorld')
    count = sum('AndroidWorld' in a.get('used_by', []) and a['app_type'] == 'open_source' and bool(a['driver']) for a in records().values())
    expect(one('#counts')).to_contain_text(f'{count} versions')
    one('[data-act=clear]').click()
    one('#distribution').select_option('F-Droid')
    one('#locale').click()
    # Interface locale and app-language filter must be independent.
    one('select[data-filter=language]').select_option('en')
    one('#observed').check()
    n = sum(a.get('distribution') == 'F-Droid' and 'en' in a['languages'] and
            a['language_basis'] in ('android', 'web', 'screenshot') for a in records().values())
    expect(one('#counts')).to_contain_text(f'{n} 个版本')
    one('#locale').click()
    one('[data-act=clear]').click()
    one('#read').select_option('docker')
    expect(one('#counts')).to_contain_text('5 versions')
    one('#read').select_option('phoneworld')
    pw_count = sum(a['driver'] == 'phoneworld' for a in records().values())
    expect(one('#counts')).to_contain_text(f'{pw_count} versions')
    one('[data-act=clear]').click()
    one('[data-act=extra]').click()
    one('[data-type=system]').click()
    n = sum(a['app_type'] == 'system' and bool(a['driver']) for a in records().values())
    expect(one('#counts')).to_contain_text(f'{n} versions')
    one('[data-type=""]').click()
    one('#acquisition').select_option('docker')
    expect(one('#counts')).to_contain_text('5 versions')
    for key, driver in [('official_freeze', 'scale_web'), ('research_source', 'phoneworld')]:
        one('#acquisition').select_option(key)
        versions = [a for a in records().values() if a['driver'] == driver]
        expect(one('#counts')).to_contain_text(f'{len(versions)} versions')
    one('[data-act=clear]').click()
    one('#source').select_option('ScaleWoB')
    n = sum(a['source'] == 'ScaleWoB' for a in records().values())
    expect(one('#counts')).to_contain_text(f'{n} versions')
    one('#source').select_option('')
    one('[data-act=extra]').click()
    one('#taskTested').check()
    tested = sum(a['stage'] == 'verified' for a in records().values())
    expect(one('#counts')).to_contain_text(f'{tested} versions')
    expect(one('.version .stage:not(.verified)')).to_have_count(0)
    one('[data-act=clear]').click()
    one('[data-act=extra]').click()
    one('#source').select_option('Trace2World')
    expect(one('#includeReference')).to_be_checked()
    one('#source').select_option('MAI-Gym')
    mai_count = sum(a['source'] == 'MAI-Gym' for a in records().values())
    expect(one('#counts')).to_contain_text(f'{mai_count} versions')
    one('[data-by=source]').click()
    expect(one('#results .card')).to_have_count(1)
    expect(one('[data-row]')).to_have_count(mai_count)
    one('[data-act=clear]').click()
    one('[data-by=app]').click()
    page.keyboard.press('/')
    expect(one('#query')).to_be_focused()
    one('#query').fill('支付宝')
    one('#includeReference').check()
    expect(one('#results .card')).to_have_count(1)
    expect(one('[data-row]')).to_have_count(sum(a['name'] == '支付宝' for a in records().values()))
    check_source_jump(page, one(f'[data-row="{ALIPAY}"] a.source-jump'), 'MobileGym++')
    one(f'[data-row="{ALIPAY}"] .open-version').click()
    expect(one('#dialog')).to_contain_text('GitHub')
    expect(one('#dialog')).to_contain_text('Grading capabilities')
    expect(one('#dialog .stage')).to_have_class('stage verified')
    shot('details')
    one('#dialog [data-act=pick]').click()
    pick('trace2world/alipay')
    expect(one('[data-act=setup]')).to_be_disabled()
    one('nav [data-act=overview]').click()
    one('nav [data-act=catalog]').click()
    expect(one('.chosen-row')).to_have_count(2)
    assert save_json(page)['apps'] == [ALIPAY, 'trace2world/alipay']
    empty()
    one('[data-act=undo]').click()
    expect(one('.chosen-row')).to_have_count(2)
    empty()
    themes = [name + '/theme_store' for name in ('mobilegym', 'mobilegym-plusplus', 'foldmobilegym')]
    one('#query').fill('主题商店')
    expect(one('#results .card')).to_have_count(1)
    expect(one('[data-row]')).to_have_count(3)
    for key in themes:
        one(f'[data-row="{key}"] .open-version').click()
        expect(one('#dialog')).to_contain_text('Iceberg')
        expect(one('#dialog')).to_contain_text('Seven always-on display previews')
        expect(one('#dialog')).to_contain_text('examples/apply-theme/')
        expect(one('#dialog a[href*="LICENSE-DATA"]')).to_have_count(1)
        if key == themes[0]:
            shot('theme-detail')
            one('.sample-links [data-group=theme]').click()
            expect(one('#dialog')).to_contain_text(key)
            expect(one('#sample-version')).to_have_count(0)
            expect(one('#dialog [data-act=download-sample]')).to_have_attribute('data-id', 'apply-theme/mobilegym')
            one('#dialog [data-act=details]').click()
            expect(one('#dialog')).to_contain_text('Iceberg')
        one('#dialog [data-act=pick]').click()
    export({'apps': themes})
    empty()
    pick(SONORA)
    one('nav [data-act=sources]').click()
    one('.source-card [data-act=originals]').click()
    assert 'view=mai' in page.url
    expect(one('nav .current')).to_have_text('Sources')
    expect(one('#mai-app')).to_have_value(SONORA)
    for figure in (f'{sum(map(len, TASKS.values()))} original tasks',
                   f'{len(TASKS)} apps', f'replayed {len(TESTED_MAI)}'):
        expect(one('#task-help')).to_contain_text(figure)
    expect(one('.case-card')).to_have_count(0)
    expect(one('#mai-app option')).to_have_count(len(TASKS) + 1)
    assert set(one('#mai-app optgroup').first.locator('option').evaluate_all(
        'opts => opts.map(o => o.value)')) == {row['app'] for row in TESTED_MAI}
    for row in TESTED_MAI:
        one('#mai-app').select_option(row['app'])
        expect(one('#mai-task option')).to_have_count(len(TASKS[row['app']]) + 1)
        one('#mai-task').select_option(row['id'])
        expect(one('#mai-verification')).to_contain_text('Replayed here')
        expect(one('#mai-verification')).to_contain_text(row['title'][0])
    one('#mai-app').select_option(SONORA)
    expect(one('[data-act=export]')).to_be_disabled()
    one('#mai-task').select_option('T01_pause_shuffle')
    expect(one('#mai-verification')).to_contain_text('No local replay recorded')
    expect(one('[data-act=export]')).to_be_enabled()
    shot('mai-untested')
    one('#mai-task').select_option('T08_query_album_length')
    expect(one('#mai-verification')).to_contain_text('Replayed here')
    shot('mai')
    export({'apps': [SONORA], 'mai_task': 'T08_query_album_length'})
    one('[data-act=originals-back]').click()
    expect(one('.source-card.highlighted h2')).to_have_text('MAI-Gym')
    one('.source-card.highlighted [data-act=originals]').click()
    expect(one('#mai-task')).to_have_value('T08_query_album_length')
    one('nav [data-act=catalog]').click()
    one('#query').fill('maigym/marlin_mail')
    one('[data-row="maigym/marlin_mail"] .open-version').click()
    one('#dialog [data-act=originals]').click()
    expect(one('#dialog')).to_contain_text('Change the MAI-Gym app?')
    one('#dialog [data-act=change-originals]').click()
    expect(one('#mai-app')).to_have_value('maigym/marlin_mail')
    expect(one('#mai-task')).to_have_value('')
    empty()
    one('nav [data-act=catalog]').click()
    expect(one('.chosen-row')).to_have_count(1)
    empty()
    web = {'apps': ['scalewob/amap', WECHAT], 'observe': {'scalewob/amap': ['state:favorites']}}
    import_selection(web)
    expect(one('[data-act=settings][data-id="scalewob/amap"]')).to_have_count(0)
    export(web)
    empty()
    pick(AMAZON)
    pick(WECHAT)
    assert 'observe' not in save_json(page)
    export({'apps': [AMAZON, WECHAT]})
    empty()
    raw = {'apps': [AMAZON, WECHAT], 'focus': WECHAT, 'locked': True,
           'observe': {AMAZON: ['files/cart_data.json']}}
    import_selection({'apps': raw['apps'], 'observe': raw['observe']})
    one('#focus').select_option(WECHAT)
    expect(one('[data-act=settings]')).to_have_count(0)
    one('#task-start [data-act=guide]').click()
    expect(one('#prompt-apps')).to_have_value('candidates')
    one('#prompt-apps').select_option('required')
    one('#task-text').fill('Compare the order with the message.')
    one('[data-act=generate]').click()
    expect(one('#prompt-text')).to_be_visible()
    generated = one('#prompt-text').input_value()
    document = json.loads(generated[generated.index('{'):])
    assert document['selection'] == 'required'
    assert document['plan']['locked'] and document['plan']['observe'] == raw['observe']
    assert [a['id'] for a in document['apps']] == raw['apps']
    page.keyboard.press('Escape')
    expect(one('#locked')).not_to_be_checked()
    one('#locked').check()
    export(raw)
    saved = save_json(page)
    assert dict(saved, **raw) == saved
    empty()
    path = tmp / 'selection.json'
    path.write_text(json.dumps(dict(saved, task='<img src=x>')), encoding='utf-8')
    one('#import').set_input_files(path)
    expect(one('#locked')).to_be_checked()
    expect(one('.rule')).to_contain_text('<img src=x>')
    expect(one('.rule img')).to_have_count(0)
    export(dict(raw, task='<img src=x>'))
    open_examples(one)
    expect(one('.case-card [data-example]')).to_have_count(sum('example' in row for row in case_index()))
    exports += check_fixed_downloads(page, shot)
    one('[data-example=price-note]').click()
    expect(one('#dialog')).not_to_be_visible()
    one('[data-example=add-ball]').click()
    expect(one('#dialog')).to_contain_text('Replace task draft?')
    one('.dialog-foot [data-act=close]').click()
    assert save_json(page)['example'] == 'price-note'
    one('[data-example=add-ball]').click()
    one('[data-act=replace]').click()
    one('[data-example=price-note]').click()
    one('[data-act=replace]').click()
    task_selection = save_json(page)
    path.write_text(json.dumps(task_selection), encoding='utf-8')
    empty()
    expect(one('[data-act=import]')).to_have_text('Open task JSON')
    one('#import').set_input_files(path)
    expect(one('#editor [data-act=export]')).to_be_enabled()
    assert save_json(page) == task_selection
    expect(one('#editor [data-act=settings]')).to_have_count(0)
    expect(one('#editor')).to_contain_text('certificate')
    expect(one('#editor')).not_to_contain_text('wechat.chatMessages')
    expect(one('#editor .setup-reason')).to_contain_text('文件传输助手')
    shot('snapshot-task')
    export({'example': 'price-note', 'instruction_lang': 'en'})
    empty()
    check_gallery(page, shot)
    for name in EXAMPLES:
        if name == 'price-note':
            continue
        edit_template(one, name)
        sample = {'example': name, 'instruction_lang': 'en'}
        if name in SHOWCASE:
            recipe = EXAMPLES[name]
            expect(one('#editor .chosen-row')).to_have_count(SHOWCASE[name])
            expect(one('#parameter')).to_have_value(recipe['parameter']['default'])
            expect(one('#editor')).to_contain_text(recipe['parameter']['name_en'])
            sample['parameter'] = 'Roadtrip' if name == 'music-mirror' else 'Trip'
            one('#parameter').fill(sample['parameter'])
            expect(one('#instruction')).to_have_text(recipe['task_en'].format(value=sample['parameter']))
            expect(one('#criterion')).to_have_text(recipe['criterion_en'].format(value=sample['parameter']))
            if name in ('day-brief', 'music-mirror'):
                one('#editor').evaluate('e => e.scrollIntoView({block: "center"})')
                shot(name)
            if name == 'day-brief':
                expect(one('#editor .setup-reason')).to_contain_text('45')
                one('#setup-variant').select_option('day-brief/two-source')
                expect(one('#editor .source-count')).to_have_text('4 apps · 2 sources')
                expect(one('#editor .setup-reason')).to_contain_text('Liam')
                expect(one('#instruction')).to_contain_text('Today')
                expect(one('#editor [data-act=download-sample]')).to_have_attribute('data-id', 'day-brief/two-source')
                one('#setup-variant').select_option('example/day-brief')
                expect(one('#editor .source-count')).to_have_text('4 apps · 4 sources')
                expect(one('#parameter')).to_have_value(sample['parameter'])
                for width in (320, 390, 768, 1440):
                    page.set_viewport_size({'width': width, 'height': 950})
                    width_ok(page)
                    if width == 390:
                        one('#editor').evaluate('e => e.scrollIntoView({block: "start"})')
                        shot('day-brief-mobile')
        if name == 'bill-search':
            sample['parameter'] = 'coffee'
            one('#parameter').fill(sample['parameter'])
            expect(one('#instruction')).to_contain_text('coffee')
        if name in ('music-handoff', 'create-playlist', 'music-mirror', 'day-brief'):
            expect(one('#editor [data-act=settings]')).to_have_count(0)
            expect(one('#editor')).to_contain_text('Preset session required')
        if name == 'music-handoff':
            one('#locale').click()
            expect(one('#instruction')).to_contain_text('Like the current track')
            one('#instruction-lang').select_option('zh')
            sample['instruction_lang'] = 'zh'
            shot('music')
            one('#locale').click()
        export(sample)
        empty()
    one('nav [data-act=catalog]').click()
    assert save_json(page) == dict(saved, task='<img src=x>')
    empty()
    one('[data-act=clear]').click()
    mail = {'apps': ['digiworld/email'], 'observe': {'digiworld/email': ['rows:emails:id,read']}}
    import_selection(mail)
    for restore in (False, True):
        configure('digiworld/email')
        one('#restore').set_checked(restore)
        shot('settings')
        apply()
        export(dict(mail, restore={'digiworld/email': restore}))
        assert save_json(page)['observe'] == mail['observe']
    empty()
    jd = {'apps': ['phoneworld/mjd'], 'observe': {'phoneworld/mjd': ['rows:cart:product_id,quantity']}}
    import_selection(jd)
    expect(one('#selection [data-act=settings]')).to_have_count(0)
    export(jd)
    empty()
    native = 'upstream/pro-expense'
    native_plan = {'apps': [native], 'observe': {native: ['ui:visible']}}
    import_selection(native_plan)
    expect(one('#selection [data-act=settings]')).to_have_count(0)
    export(native_plan)
    empty()
    other = 'upstream/amaze-file-manager'
    invalid = {'apps': [native, other], 'observe': {native: ['ui:visible'], other: ['ui:visible']}}
    one('#import').set_input_files({'name': 'selection.json', 'mimeType': 'application/json',
                                   'buffer': json.dumps(invalid).encode()})
    expect(one('#toast')).to_contain_text('Only one visible UI')
    expect(one('.chosen-row')).to_have_count(0)
    one('#task-start [data-act=guide]').click()
    expect(one('#dialog')).to_contain_text('in your coding agent')
    one('[data-act=fill-task]').click()
    one('[data-act=generate]').click()
    expect(one('#prompt-text')).to_be_visible()
    instructions = one('#prompt-text').input_value().split('{', 1)[0]
    assert 'python3 -m mtb choose' not in instructions and '@docs/review.md' in instructions
    shot('guide')
    page.keyboard.press('Escape')
    page.set_viewport_size({'width': 390, 'height': 844})
    open_examples(one)
    one('[data-example=add-ball]').click()
    expect(one('[data-act=jump]')).to_have_count(0)
    expect(one('[data-act=export]')).to_be_in_viewport()
    shot('mobile-selection')
    export({'example': 'add-ball', 'instruction_lang': 'en'})
    page.close()
    assert not problems, problems
    return exports


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screens', type=Path)
    parser.add_argument('--browser', default=os.environ.get('BROWSER'))
    args = parser.parse_args()
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.browser)
        try:
            with listener() as server:
                check_sms_catalog(browser, url(server), args.screens)
                check_home(browser, url(server), args.screens)
                check_prompt(browser, url(server), args.screens)
                check_history(browser, url(server), args.screens)
                check_share(browser, url(server), args.screens)
                check_community(browser, url(server), args.screens)
                exports = check_cases(browser, url(server), args.screens)
                exports += check_workspace(browser, url(server), Path(tmp), args.screens)
            check_reconnect(browser, args.screens)
            check_choice(browser, args.screens)
            print(f'Browser checks passed. Desktop, mobile, static site, history, sharing, community, local review, reconnect. {exports + 4} ZIP exports match the CLI.')
        finally:
            browser.close()


if __name__ == '__main__':
    run()
