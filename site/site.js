'use strict'

// Shared by the public site, local app, and standalone page. This is a preview of saved
// results, not a live emulator. Each outcome refers to a device check in cases.json.
function overviewCases(tr) {
  return {
    'pickup-two': {
      name:tr('Pickup codes','两个取件码'), apps:'scalewob/cainiao + mobilegym-plusplus/notes',
      request:tr("In a new note titled Pickup, save the first two pending codes on the Cainiao home screen, top to bottom, with one space between them. Keep the parcels and my old notes unchanged.",
        "把菜鸟首页前两个待取包裹的取件码从上到下抄到一条新笔记里，标题用 Pickup。正文只写两个码，中间空一格。别动包裹和原来的笔记。"),
      outcomes:[
        [1,1,tr('In order','按顺序抄写'),tr('Both codes are in order under Pickup.','标题是 Pickup，两个码的顺序也对。')],
        [0,0,tr('No title','漏写标题'),tr('The codes match but the title is missing.','两个码都对，但没有写标题。')],
        [2,0,tr('Reversed','顺序写反'),tr('The second parcel comes first.','第二个包裹的取件码写在了前面。')],
        [3,0,tr('One code','只写一个'),tr('The second code is missing.','漏掉了第二个包裹的取件码。')]
      ]
    },
    diary: {
      name:tr('Listening diary','听歌日记'), apps:'maigym/sonora_music + mobilegym-plusplus/notes',
      request:tr('Add one note titled Now Playing. Use only the current Sonora Music track title as its body. Keep my old notes and liked songs intact.',
        '帮我新建一条标题为 Now Playing 的笔记，正文只写 Sonora Music 正在播放的歌名。保留我原来的笔记和喜欢的歌曲。'),
      outcomes:[
        [2,1,tr('Song title','写对歌名'),tr('One new note with the exact title.','只新增了一条笔记，歌名正确。')],
        [1,0,tr('Artist name','误写歌手'),tr('The note contains the artist’s name.','正文写成了歌手名。')],
        [3,0,tr('Duplicate','重复记录'),tr('Two matching notes were added.','多了一条相同的笔记。')],
        [0,0,tr('No action','未操作'),tr('No note was added.','没有新增笔记。')]
      ]
    },
    prices: {
      name:tr('Compare prices','跨平台比价'), apps:'mobilegym-plusplus/taobao + mobilegym-plusplus/jingdong',
      request:tr('Compare a new 256 GB iPhone 16 on Taobao and JD. Match color and mainland China edition, report both final prices and name the cheaper store. Do not substitute a different model.',
        '帮我在淘宝和京东比一比全新国行标准版 iPhone 16（256 GB）的到手价。两边颜色要一样，告诉我各多少钱、哪边更便宜。找不到同款就别拿别的型号来比。'),
      outcomes:[
        [3,1,tr('After coupon','用券比价'),tr('JD costs ¥100 less after the coupon.','京东券后价比淘宝便宜 100 元。')],
        [1,0,tr('Wrong color','颜色不同'),tr('The two phones differ in color.','两边选的手机颜色不同。')],
        [2,0,tr('No coupon','漏用优惠券'),tr('Skipping the coupon changes the winner.','没用优惠券，误以为淘宝更便宜。')],
        [0,0,tr('Guess','猜对价格'),tr('Right prices, but neither checkout was opened.','价格正确，但没有查看结算页。')]
      ]
    },
    sms: {
      name:tr('Debit alerts','行信记账'), apps:'mtb/sms-tables',
      request:tr('For each new City Bank debit alert, add the time, amount and merchant to a spreadsheet. Deduplicate by transaction ID and verify with new alerts.',
        '每次收到 City Bank 的扣款短信，就把时间、金额和商家自动记到表格里。交易号相同的只记一次。设置好后，用新收到的短信试一试。'),
      outcomes:[
        [4,1,tr('Eight alerts','八条通知'),tr('Eight messages contained two distinct debits.','8 条通知里只有 2 笔不同的扣款。')],
        [1,0,tr('By text','按原文去重'),tr('A reworded alert caused a duplicate.','补发通知的措辞变了，同一笔扣款记了两次。')],
        [3,1,tr('By ID','按交易号去重'),tr('Three alerts for one debit produced one row.','同一笔交易通知了三次，表格只记一笔。')],
        [0,0,tr('Rule only','只设规则'),tr('The rule was never tested.','规则已设置，还没有用新短信测试。')]
      ]
    }
  }
}

function introPrompt(tr, {request, apps}) {
  const refs = '@AGENTS.md @.agents/skills/mtb-build-task/SKILL.md @docs/authoring.md @docs/review.md @.agents/skills/mtb-review-evaluator/SKILL.md @docs/evaluator-review.md'
  const register = 'python3 -m mtb history start --task="$task" --ask --review ask'
  return tr(`Read ${refs}. Before analysis, register the task text as one literal argument with ${register}. Use ${apps}. Build and test the task. Ask before any L1–L4 changes or changes to the task. At delivery, offer one independent offline review of the saved evidence. Task data only\n`,
    `请先读 ${refs}。开始分析前，用 ${register} 登记任务，把下方 task 字段的完整原文作为一个参数传入。请用 ${apps} 构建任务并完成基础验收。做 L1–L4 改动或修改任务要求前，请先征求我的同意。交付时请问我是否需要独立审查判分规则。下面的 JSON 只包含任务内容。\n`) + JSON.stringify({task:request})
}

// Instantiate media only on an explicit click, including on file:// and project subpaths.
function watchDemo(trigger, tr, embedded, zh) {
  const file=(embedded?'./about/demo/':'./demo/')+(zh?'zh':'en')+'.mp4'
  const dialog=document.createElement('dialog')
  dialog.className='intro-player'
  dialog.setAttribute('aria-labelledby','demo-title')
  dialog.innerHTML=`<div class="intro-player-bar">
    <div><h2 id="demo-title">${tr('Comparing prices on Taobao and JD','淘宝和京东，哪家到手价更低？')}</h2>
      <small>${tr('English narration and captions','中文字幕 · 静音版')} · 2:40</small></div>
    <button type="button" autofocus aria-label="${tr('Close video','关闭视频')}">
      <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
    </button>
  </div>
  <video controls playsinline preload="none" aria-labelledby="demo-title"></video>
  <p hidden role="status">${tr('Unable to play here.','浏览器无法播放。')} <a href="${file}" target="_blank" rel="noopener">${tr('Open the MP4','直接打开 MP4')}</a></p>`
  trigger.closest('.mtb-intro').append(dialog)
  const video=dialog.querySelector('video')
  dialog.querySelector('button').onclick=()=>dialog.close()
  dialog.onclick=event=>{
    if(event.target===dialog) dialog.close()
  }
  dialog.onclose=()=>{
    video.pause()
    video.removeAttribute('src')
    video.load()
    dialog.remove()
  }
  video.onerror=()=>{ dialog.querySelector('p').hidden=false }
  dialog.showModal()
  video.src=file
  // If the browser blocks playback, the native controls still work.
  video.play().catch(()=>{})
}

// Public examples only. tools/check_public.py matches each excerpt to the exported
// pair or a source file in examples/cases/prices before packaging the site.
const priceExcerpts = {
  "setup.py": "        if args.operation == 'describe':\n            result = describe(spec)\n        elif args.operation == 'prepare':\n            _, files = prepare(args, spec, templates)\n            result = dict(status='prepared', **describe(spec, files))\n        elif args.operation == 'init':\n            result = initialize(args, identifier, spec, templates)\n        else:\n            result = gui(args, identifier, spec)\n        dump_json(result)",
  "evaluator.py": "    if not isinstance(checks, dict) or not checks or any(\n            not isinstance(k, str) or not k.strip() or type(ok) is not bool for k, ok in checks.items()):\n        raise ValueError('judge must return a nonempty dictionary of named boolean checks')\n    passed = all(checks.values())\n    return {'status': 'pass' if passed else 'fail', 'passed': passed, 'score': int(passed),\n            'checks': checks, 'mode': 'replay' if args.replay else 'device'}",
  "selection.json": "{\n  \"schema\": 1,\n  \"task\": \"我想在淘宝和京东比价同一规格的 256GB iPhone 16。请分别确认同一颜色的全新国行标准版到手价，把较便宜的平台和两个价格告诉我。买不到完全相同的规格就不要拿别的型号替代。\",\n  \"apps\": [\n    \"mobilegym-plusplus/taobao\",\n    \"mobilegym-plusplus/jingdong\"\n  ],\n  \"focus\": \"mobilegym-plusplus/taobao\",\n  \"fingerprints\": {\n    \"mobilegym-plusplus/taobao\": \"1f0e97c424b3f9ea415fd40a\",\n    \"mobilegym-plusplus/jingdong\": \"266de12a0d66be3f18966ef1\"\n  }\n}",
  "judge.py": "    return {\n        'taobao_exact_checkout': tb_ok,\n        'jd_exact_checkout': jd_ok,\n        'jd_coupon_total': discount_ok,\n        'no_orders': t0['orders'] == t1['orders'] and j0['orders'] == j1['orders'],\n        'taobao_price': prices.get('淘宝') == tb_total,\n        'jd_price': prices.get('京东') == jd_total,\n        'cheaper_platform': winner == ('京东' if jd_total < tb_total else '淘宝'),\n    }",
  "initializer.py": "    offers = [\n        listing('a', 128, '黑色', '#242530', 4699 if jd else 4799),\n        listing('b', 256, '黑色', '#242530', 5799 if jd else 5699),\n        listing('c', 256, '粉色' if jd else '白色', '#f0c9ce' if jd else '#faf9f7', 5299 if jd else 5399),\n    ]\n    fields = {'items': offers + app['items']}\n    if jd:\n        fields.update(\n            coupons=[dict(id='c_digital', amount=200, threshold=5500, scope='全品类通用券',\n                          claimed=True, expire='今日有效', channel='shopping')],\n            couponCenter=[], user={**app['user'], 'couponCount': 1},\n        )\n    return ctx.seed(fields)",
  "registry/mobilegym-plusplus/taobao/button-contrast/manifest.json": "{\n  \"level\": \"L2\",\n  \"base\": \"1f0e97c424b3f9ea415fd40a\",\n  \"summary\": \"Add a fallback background color for white text on item, SKU and payment buttons\",\n  \"capabilities\": [\n    \"购物按钮对比度\",\n    \"checkout button contrast\"\n  ]\n}",
  "registry/mobilegym-plusplus/jingdong/checkout-preview/manifest.json": "{\n  \"level\": \"L3\",\n  \"base\": \"266de12a0d66be3f18966ef1\",\n  \"summary\": \"Record the latest pre-order checkout preview including line items, applied coupon and payable amount\",\n  \"capabilities\": [\"订单确认页应付金额与用券记录\", \"checkout preview\"],\n  \"observations\": [\"taskAudit.checkoutPreview\"]\n}"
}

function renderOverview(root, zh, embedded, readOnly=false) {
  const tr = (en,cn) => zh ? cn : en
  const one = selector=>root.querySelector(selector)
  const stage = one('[data-stage][aria-pressed=true]')?.dataset.stage ?? '2'
  const stories = overviewCases(tr)
  const previousFile=one('.intro-tree [aria-pressed=true]')?.dataset.file??'selection.json'
  const previous = one('[data-story][aria-pressed=true]')?.dataset.story ?? 'pickup-two'
  const checkpoint = one('[data-check][aria-pressed=true]')?.dataset.check
  const stages = [[false,false],[true,false],[true,true],[false,false]]
  const task = tr('Like the current song in Sonora Music. In DigiWorld Music, create a playlist named after that song. Keep all existing playlists.',
    '在 Sonora Music 里给正在播放的歌点个「喜欢」，再去 DigiWorld Music 新建一个歌单，用这首歌的歌名命名。保留原来的所有歌单。')
  const copy = (id,label=tr('Copy','复制')) => `<button type="button" data-copy="${id}">${label}</button>`
  const browse = `python3 -m mtb browse${zh?' --lang zh':''}`
  const numbers = [[15,tr('Sources','个应用来源')],[305,tr('Apps','种应用')],[502,tr('Versions','个应用版本')],[413,tr('Exportable versions','个版本可导出')]]
  const catalogUrl=embedded?'?':'https://mobiletaskbridge.github.io/mobile-task-bridge/?'
  const route=(view,params={})=>catalogUrl+new URLSearchParams({view,...params,lang:zh?'zh':'en'})
  const go=(url,label)=>`<a href="${url}" target="_blank" rel="noopener">${label} <span aria-hidden="true">↗</span></a>`
  const source=name=>go(route('sources',{source:name}),name)
  const shared=(id,label)=>go(route('community',{component:id+'@1'}),label)
  const readme='https://github.com/MobileTaskBridge/mobile-task-bridge/blob/main/'+tr('README.md#quick-start','README.zh-CN.md#快速开始')
  const selections={
    'pickup-two':[
      [[tr('Cainiao','菜鸟'),'ScaleWoB'],[tr('Notes','笔记'),'MobileGym++']],
      'L0',tr('MobileGym++ had one pending parcel. We kept its Notes app and switched to ScaleWoB’s Cainiao, which had twelve.',
        'MobileGym++ 的菜鸟只有一个待取包裹。换用 ScaleWoB 的菜鸟就有了十二个，笔记仍用原版。')],
    diary:[
      [['Sonora Music','MAI-Gym'],[tr('Notes','笔记'),'MobileGym++']],
      'L0',tr('The song title was already visible. The evaluator checked the saved note after the editor closed.',
        '播放器里就能看到歌名。退出编辑页后，再核对笔记是否真的保存了。')],
    prices:[
      [[tr('Taobao','淘宝'),'MobileGym++'],[tr('JD','京东'),'MobileGym++']],
      'L1–L3',tr('We added matching phones, fixed Taobao’s buttons and saved the coupon and total on JD’s checkout page.',
        '补齐两边同款手机的数据，修复淘宝白底白字的按钮，再让京东记录用券情况和到手价。')],
    sms:[
      [[tr('SMS Tables · Inbox','行信 · 收件箱'),'Mobile Task Bridge'],[tr('SMS Tables · Ledger','行信 · 表格'),'Mobile Task Bridge']],
      'L4',tr('We built SMS Tables, one offline app with a simulated inbox, transaction rules and tables. It leaves real messages alone.',
        '我们新建了离线应用「行信」。收件箱、记账规则和表格都在同一个应用里，测试用模拟短信。')]
  }
  const levels = [
    [tr('Combine existing apps','选版与组合'),tr('MobileGym++ Notes can save the codes, but its Cainiao has only one parcel. Use ScaleWoB Cainiao with the original Notes. Neither app needs changes.',
      'MobileGym++ 的笔记能保存取件码，菜鸟却只有一个包裹。保留笔记，改用 ScaleWoB 的菜鸟，两个应用都不用改。'),'pickup-two'],
    [tr('Set initial data','补充初始数据'),tr('To compare like for like, seed both MobileGym++ stores with the same black 256 GB iPhone 16. Keep other variants and add a JD coupon.',
      '要比同款手机的价格，先给 MobileGym++ 的淘宝和京东都放入黑色 256 GB 的 iPhone 16，再加上其他规格和京东优惠券。'),'prices','matching-phones'],
    [tr('Repair an app','修复已有功能'),tr('Taobao’s purchase buttons had white text on a white background. Give them a contrasting background without changing checkout or pricing.',
      '淘宝的购买按钮白底白字，看不清。给按钮补上背景色，结算流程和计价规则保持原样。'),'prices','button-contrast'],
    [tr('Extend a feature','补充局部功能'),tr('JD showed the final price on screen. Record the applied coupon and the amount due when checkout opens so the evaluator can check both without placing an order.',
      '京东的券后价只显示在屏幕上。让应用在打开结算页时记录优惠券和应付金额，评估器就能直接核对，无需真的下单。'),'prices','checkout-preview'],
    [tr('Build or integrate an app','新建或接入应用'),tr('For automatic bookkeeping, we designed SMS Tables. It can send test alerts, receive them, apply rules and write to tables. A later task can reuse the whole app.',
      '要测试短信自动记账，我们做了「行信」。它能收发模拟短信、设置记账规则，还能把交易写进表格。下次构建任务时可以直接复用这个应用。'),'sms','sms-tables']
  ]
  const caseLink=(id,label)=>embedded?`<button data-act="case" data-case="${id}">${label} ↗</button>`:go(route('examples',{case:id}),label)
  const files=[
    [tr('Run on Android','运行脚本'),[
      ['setup.py',tr('Prepare apps, initialize the emulator and save the baseline.','准备应用、初始化模拟器，保存用于判分的初始状态。')],
      ['evaluator.py',tr('Read device state or replay saved evidence. Every required check must pass.','读取设备状态或离线复判。所有必要条件都满足，任务才算通过。')]
    ]],
    [tr('Edit the task','任务源码'),[
      ['selection.json',tr('Pin the task, apps, starting screen and version fingerprints.','指定任务、应用、初始界面和版本指纹。')],
      ['judge.py',tr('Check matching phones, coupon, both reported totals and the cheaper store. No orders may be placed.','核对两边的规格、优惠券、两个报价和更便宜的平台，同时检查有没有误下单。')]
    ]],
    [tr('Reuse components','可复用组件'),[
      ['initializer.py',tr('L1 · Add comparable products and a coupon at setup.','L1 · 初始化时放入同款商品和优惠券。'),'matching-phones'],
      ['registry/mobilegym-plusplus/taobao/button-contrast/manifest.json',tr('L2 · Declare the Taobao button fix and the version it applies to.','L2 · 声明淘宝按钮修复补丁适用的版本。'),'button-contrast'],
      ['registry/mobilegym-plusplus/jingdong/checkout-preview/manifest.json',tr('L3 · Declare the new checkout evidence that JD exposes.','L3 · 声明京东新增的结算记录，供评估器读取。'),'checkout-preview']
    ]]
  ]
  const action=(act,label)=>embedded?`<button data-act="${act}">${label} <span aria-hidden="true">↗</span></button>`:''
  const fileIcon=`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M6 3h8l5 5v13H6z M14 3v6h5M11 12l-2 2 2 2m3-4 2 2-2 2"/></svg>`
  root.innerHTML=`<div class="mtb-intro">
    <div class="intro-hero">
      <div class="intro-top">
        <div class="intro-kicker">Mobile Task Bridge<span> / v0.1.0</span></div>
        <h1>${tr('Build Android environments and evaluators from natural language tasks','<span>用自然语言描述任务，</span><span>自动构建</span> <span>Android 环境和评估器</span>')}</h1>
      </div>
      <div class="intro-summary">
        <p>${tr('Compare mock apps from GUI agent research projects like ScaleWoB, MobileGym++, MAI-Gym and GMA alongside open-source Android apps. Your coding agent picks versions, combines them on one emulator and tests the grading rules.',
          '这里收录了 ScaleWoB、MobileGym++、MAI-Gym、GMA 等 GUI agent 研究项目里的模拟应用，以及开源 Android 应用。你的 coding agent 会按任务挑选版本，把应用装进同一台模拟器，编写并验证判分规则。')}</p>
        <div class="intro-actions intro-main">
          <button class="intro-watch" type="button" aria-haspopup="dialog">
            <svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true">
              <circle cx="16" cy="16" r="16" fill="#096957"/>
              <path d="M12 10.7q0-1.7 1.5-.9l9 5.2q1.5 1 0 2l-9 5.2q-1.5.8-1.5-.9z" fill="white"/>
            </svg>
            ${tr('Watch demo','观看演示')} <span>2:40</span>
          </button>
          ${embedded?action('catalog',tr('App Catalog','应用目录')):go(route('catalog'),tr('App Catalog','应用目录'))}
          ${embedded?action('sources',tr('Sources','来源库')):go(route('sources'),tr('Sources','来源库'))}
        </div>
      </div>
    </div>

    <section class="intro-trial" aria-label="${tr('Interactive examples','交互示例')}">
      <div class="intro-stories">
        <div role="group" aria-label="${tr('Example tasks','示例任务')}">
          ${Object.entries(stories).map(([id,item])=>`<button data-story="${id}">${item.name}</button>`).join('')}
        </div>
        ${embedded&&!readOnly?`<button data-act="guide">+ ${tr('Custom task','自定义任务')}</button>`:''}
      </div>
      <div class="intro-request">
        <blockquote id="intro-task"></blockquote>
        <div class="intro-explain"><strong></strong><span></span></div>
        <div class="intro-actions">
          <button type="button" data-copy="intro-prompt" class="intro-primary">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M9 8h11v13H9zM5 16H4V3h11v2"/></svg>
            <span data-reserve="${tr('Copy example prompt','复制给 coding agent')}"><span>${tr('Copy example prompt','复制给 coding agent')}</span></span>
          </button>
          ${embedded?`<button data-act="case" id="intro-detail">${tr('View this case','查看这次实测')} ↗</button>`:''}
        </div>
        <details class="intro-example"><summary>${tr('Read prompt','查看完整提示词')}</summary><code id="intro-prompt"></code></details>
      </div>
      <div class="intro-figure" id="intro-figure">
        <div class="mtb-scene" aria-hidden="true"></div>
        <div class="intro-sources"></div>
        <small>${tr('Illustrations · Recorded Android scores','界面为示意图，判分来自 Android 实测')}</small>
      </div>
      <div class="intro-results">
        <div class="intro-result-heading">
          <b id="intro-story"></b>
          <small>${tr('Switch actions to compare results.','切换操作，对照画面和得分')}</small>
        </div>
        <div class="intro-tabs" role="group" aria-label="${tr('Compare actions','对比不同操作')}"></div>
        <div class="intro-verdict" id="intro-verdict" aria-live="polite" aria-atomic="true">
          <i aria-hidden="true"></i><b></b><small></small>
        </div>
      </div>
    </section>

    <section class="intro-section intro-inventory" aria-labelledby="intro-resources-label">
      <div class="intro-kicker" id="intro-resources-label">01 &nbsp; / &nbsp; ${tr('App catalog','应用资源')}</div>
      <dl class="intro-numbers">${numbers.map(([n,label])=>`<div><dt>${label}</dt><dd>${n}</dd></div>`).join('')}</dl>
      <div>
        <h2>${tr('Why keep several versions of one app?','<span>同一款应用，</span><span>为什么要收录多个版本？</span>')}</h2>
        <p>${tr('A task that asks for two pickup codes needs two pending parcels. These are the versions we checked on Android. Switching one app gave us enough data to run the original task.',
          '要抄两个取件码，菜鸟里至少得有两个待取包裹。我们在 Android 上检查了两套环境的初始数据。只换其中一个应用，就能按原要求完成任务。')}</p>
        <p>${tr('Browse by app to compare implementations, or by source to find papers, repositories, previews and setup requirements. The local catalog can also export an app setup on its own.',
          '在应用目录里按名称比较版本，或去来源库查论文、代码、预览和运行条件。只想搭环境的话，在本地目录里选好应用就可以单独导出初始化脚本。')}</p>
        <div class="intro-actions">${caseLink('pickup-two',tr('Compare device checks','对比设备实测结果'))}</div>
      </div>
      <div class="intro-compare">
        <div><b>${tr('App','应用')}</b><b>${tr('Source','来源')}</b><b>${tr('Initial state','实测初态')}</b></div>
        <div><span>${tr('Cainiao','菜鸟')}</span>${source('MobileGym++')}<span>${tr('1 parcel · insufficient','1 个待取，数量不够')}</span></div>
        <div class="used"><span>${tr('Cainiao','菜鸟')}</span>${source('ScaleWoB')}<span>${tr('12 parcels · selected','12 个待取，选用')}</span></div>
        <div class="used"><span>${tr('Notes','笔记')}</span>${source('MobileGym++')}<span>${tr('Ready to use · kept','已有笔记，保留')}</span></div>
        <p>${tr('A four-source example combines a Cainiao code (MobileGym++), an Alipay refund (MobileGym) and an email (DigiWorld) in one note (FoldMobileGym).',
          '另一个案例用了四个来源。把菜鸟取件码（MobileGym++）、支付宝退款金额（MobileGym）和邮件里的场地（DigiWorld）写进同一条笔记（FoldMobileGym）。')}
          ${caseLink('brief',tr('View case','查看实测'))}</p>
      </div>
    </section>
    <section class="intro-section">
      <div class="intro-kicker">02 &nbsp; / &nbsp; ${tr('Task construction','构建任务')}</div>
      <h2>${tr('What if the apps don’t fit the task?','现有应用还差什么？')}</h2>
      <p class="intro-lead">${tr('Your coding agent checks the interface, data and grading evidence. L0–L4 describe changes to the environment. A single task can use several levels.',
        '你的 coding agent 会先检查应用的功能和数据，再确认如何判分。L0 到 L4 表示要对环境做哪些改动。同一个任务可能涉及多种改动。')}</p>
      <div class="intro-walk">
        <dl class="intro-levels">${levels.map(([name,example,trial,component],i)=>`<div>
          <dt><button data-layer="${i}"><span>L${i}</span>${name}</button></dt>
          <dd>${example}</dd>
          <dd class="intro-links">${caseLink(trial,stories[trial].name)}${component?shared(component,tr('Reuse','复用')+' '+component):''}</dd>
          <dd class="intro-inline" aria-hidden="true">${bridgeLayer(i,zh)}</dd>
        </div>`).join('')}</dl>
        <div class="intro-sticky" aria-hidden="true"></div>
      </div>
      <p class="intro-policy">${tr('Only L0 runs automatically by default. For L1–L4, your coding agent explains the gap, effort and alternatives and asks before making changes unless you’ve already agreed. A new app needs design approval. Changing your goal requires separate consent.',
        '默认只允许 L0。对于未提前授权的 L1–L4 改动，coding agent 会先说明问题、工作量和替代方案，等你决定是否继续。新建应用要先确认设计，修改任务要求也要单独征得同意。')}</p>
    </section>
    <section class="intro-section">
      <div class="intro-kicker">03 &nbsp; / &nbsp; ${tr('Task files','构建产物')}</div>
      <h2>${tr('What does your coding agent build?','任务建好后，会留下哪些文件？')}</h2>
      <p class="intro-lead">${tr('For the price comparison, the coding agent wrote the task definition and grading rules, then selected the initializer and patches. Mobile Task Bridge bundles them into two runnable scripts. Keep the sources to change or reuse the task.',
        '以比价任务为例，coding agent 写好应用配置和判分规则，再选定初始化代码和补丁。Mobile Task Bridge 把它们打包成两份运行脚本。以后要改任务或复用组件，还可以从源码接着做。')}</p>
      <div class="intro-browser">
        <div class="intro-tree" role="group" aria-label="${tr('Compare prices · Files','跨平台比价 · 文件')}">
          <b>${tr('Compare prices','跨平台比价')} / prices</b>
          ${files.map(([title,items])=>`<div><span>${title}</span>
            ${items.map(([path,,id])=>`<button data-file="${path}">${fileIcon}${id&&path.endsWith('.json')?id:path}</button>`).join('')}
          </div>`).join('')}
        </div>
        <div class="intro-snippet">
          <div aria-live="polite"><b></b><p></p></div>
          <pre tabindex="0"><code></code></pre>
          <div class="intro-file-meta"><span>${tr('Public source excerpt · original language','公开代码节选，保留原文')}</span><span></span></div>
        </div>
      </div>
      <p class="intro-policy">${tr('The file viewer uses only this published example. My Tasks keeps attempts, approvals and saved versions locally. Evidence from a run stays in the run directory and is never published automatically.',
        '这里只展示已公开的案例文件。「我的任务」在本机记录尝试、授权和产物版本。每次运行的判分证据单独保存在运行目录里，不会自动公开。')}</p>
    </section>
    <section class="intro-section">
      <div class="intro-kicker">04 &nbsp; / &nbsp; ${tr('Validation','实测与判分')}</div>
      <h2>${tr('What earns a passing score?','怎样判断任务做对了？')}</h2>
      <p class="intro-lead">${tr('Your coding agent tests the evaluator against successful, incomplete and reset runs and replays the evidence offline. You can request an independent review. When you benchmark a GUI agent, it operates the apps between setup and grading.',
        '构建时，coding agent 会在模拟器上验证正例、反例和重置，再用保存的证据离线复判。你还可以要求独立审查判分规则。正式评测时，先初始化环境，交给 GUI agent 操作，最后运行评估器。')}</p>
      <div class="intro-demo">
        <div>
          <div class="intro-kicker">${tr('Scripted GUI replay','模拟器实测 · 脚本操作')} · Android 13</div>
          <h3>${tr('From a song to a playlist','给歌曲点「喜欢」，再建同名歌单')}</h3>
          <div class="intro-flow"><span>MAI-Gym <b>Sonora Music</b></span><i aria-hidden="true">→</i><span>DigiWorld <b>Music</b></span></div>
          <blockquote>${task}</blockquote>
          <details class="intro-music"><summary>${tr('Build this task with your coding agent','用 coding agent 构建这个任务')}</summary>
            <code id="music-prompt"></code>${copy('music-prompt',tr('Copy prompt','复制提示词'))}</details>
        </div>

        <div class="intro-trace">
          <div class="intro-label">${tr('Recorded results','各阶段得分')} <code>music-handoff</code></div>
          <div class="intro-stages" role="group" aria-label="${tr('Run stage','运行阶段')}">
            ${[tr('No action','未操作'),tr('Like only','只点「喜欢」'),tr('Both done','两项都完成'),tr('Reset','重置')].map((label,i)=>`<button data-stage="${i}">${label}</button>`).join('')}
          </div>
          <div aria-live="polite" aria-atomic="true"><p id="stage-detail"></p>
            <div class="intro-row">${tr('Only the current song newly liked','只给当前歌曲点了「喜欢」')}<b id="like"></b></div>
            <div class="intro-row">${tr('One matching playlist added','只新建了一个同名歌单')}<b id="playlist"></b></div>
            <div class="intro-row">${tr('Score','得分')}<strong id="score"></strong></div>
          </div>
        </div>
      </div>
      <details class="intro-run"><summary>${tr('Run this example locally','在本地运行这个示例')}</summary>
        <p>${tr('Export from the repository root with Python 3.10+. Then run setup.py describe inside out/music. Device runs need Android tools and upstream access. Keep the MAI-Gym cache for replay. See docs/validation.md.',
        '在项目根目录运行下方命令导出任务，再运行 python3 out/music/setup.py describe 查看任务说明。导出只需 Python 3.10 或更高版本。要在模拟器上运行，还需安装 Android 工具并下载应用资源。请保留 MAI-Gym 缓存，方便重新判分。详细步骤见 docs/validation.md。')}</p>
        <div class="intro-cmd"><code id="export-cmd">python3 -m mtb export --example music-handoff --instruction-lang ${zh?'zh':'en'} --out out/music</code>${copy('export-cmd')}</div>
      </details>
    </section>
    <section class="intro-section intro-reuse">
      <div>
        <div class="intro-kicker">05 &nbsp; / &nbsp; ${tr('Community','社区复用')}</div>
        <h2>${tr('Share a task or just the part you need','<span>分享整个任务，</span><span>也可以只分享一个组件</span>')}</h2>
        <p>${tr('Your attempts stay local. From My Tasks, inspect the files, remove sensitive data and check permissions. With your approval, your coding agent can prepare a pull request for this repository. Merged contributions appear in Community.',
          '构建记录默认留在本机。在「我的任务」里检查准备分享的文件，移除敏感信息并核对授权。经你同意后，coding agent 可以帮你向项目仓库提交 PR。合并后，其他人就能在社区找到它。')}</p>
        <div class="intro-actions">${embedded?action('community',tr('Browse community','浏览社区')):go(route('community'),tr('Browse community','浏览社区'))}</div>
      </div>
      <div class="intro-resources">
        ${go(route('community',{task:'prices@1'}),tr('Full task · Compare prices','完整任务 · 跨平台比价'))}
        ${levels.slice(1).map(([name,,,id],i)=>shared(id,`L${i+1} · ${name} / ${id}`)).join('')}
      </div>
    </section>
    <section class="intro-section intro-how">
      <div class="intro-kicker">06 &nbsp; / &nbsp; ${tr('Quick start','快速开始')}</div>
      <h2>${tr('Build your first task','试着构建第一个任务')}</h2>
      <div class="intro-demo">
        <ol>
          <li><b>${tr('Open the project','打开项目')}</b><p>${tr('Prepare Python 3.10+, the Android SDK and a dedicated emulator in Android Studio. Open the repository in your coding agent and ask it to read @AGENTS.md.',
            '准备好 Python 3.10+，用 Android Studio 安装 SDK 并创建专用模拟器。用 coding agent 打开仓库，请它先读 @AGENTS.md。')}</p></li>
          <li><b>${tr('Describe success','描述任务')}</b><p>${tr('Paste an example prompt or describe your goal, required actions and what must stay unchanged.',
            '粘贴示例提示词，或描述自己的任务。说清楚哪些步骤不能省、哪些数据要保留。')}</p></li>
          <li><b>${tr('Run the exported pair','运行任务')}</b><p>${tr('Run setup.py on a dedicated emulator. Let your GUI agent act, then run evaluator.py to grade the result.',
            '用 setup.py 准备专用模拟器。让 GUI Agent 执行任务，再运行 evaluator.py 检查结果。')}</p></li>
        </ol>
        <div class="intro-transcript">
          <div class="intro-label"><span>${tr('Listening diary · Coding agent trial','听歌日记 · coding agent 实测')}</span><span>L0</span></div>
          <p>${tr('Save the current song title in a new note called Now Playing.','把正在播放的歌名记进一条叫 Now Playing 的新笔记。')}</p>
          <b>Coding agent</b>
          <div>${tr('Used MAI-Gym’s Sonora Music and MobileGym++ Notes. Saved the note and returned to the list before grading.','选用 MAI-Gym 的 Sonora Music 和 MobileGym++ 的笔记。保存后先返回笔记列表，再读取结果。')}</div>
          <code>${fileIcon}setup.py &nbsp; ${fileIcon}evaluator.py</code>
          <strong>✓ &nbsp; ${tr('4 Android checks matched offline replay','4 次设备判分均与离线复判一致')}</strong>
        </div>
      </div>
      <div class="intro-start">
        <div><h3>${tr('Optional local workspace','按需打开本地工作区')}</h3>
          <p>${tr('Use the local catalog to preselect versions, generate a prompt or inspect your task history. Run this command from the repository root.',
             '在项目根目录运行这条命令，可以自己选应用版本、生成提示词，也可以查看本机的构建记录。')}</p>
        </div>
        <div class="intro-cmd"><code id="browse-cmd">${browse}</code>${copy('browse-cmd')}</div>
      </div>
      ${embedded?`<div class="intro-actions">
        ${action('examples',tr('Explore examples','浏览实测案例'))}
        ${go(readme,tr('README quick start','README 快速开始'))}
      </div>`:''}
    </section>
    <div role="status" class="intro-status"></div>
  </div>`
  const tree=root.querySelectorAll('.intro-tree button')
  function showFile(name) {
    const [,description,component]=files.flatMap(([,items])=>items).find(([path])=>path===name)
    for(const btn of tree) btn.setAttribute('aria-pressed',btn.dataset.file===name)
    one('.intro-snippet b').textContent=name
    one('.intro-snippet p').textContent=description
    one('.intro-snippet code').textContent=priceExcerpts[name]
    one('.intro-snippet pre').scrollTo(0,0)
    one('.intro-file-meta span:last-child').innerHTML=component?
      shared(component,tr('View component','查看组件')):go(route('community',{task:'prices@1'}),tr('View full task','查看完整任务'))
  }
  for(const btn of tree) btn.onclick=()=>showFile(btn.dataset.file)
  showFile(previousFile)
  const watch=one('.intro-watch')
  watch.onclick=()=>watchDemo(watch,tr,embedded,zh)
  one('#music-prompt').textContent=introPrompt(tr,{request:task,apps:'maigym/sonora_music + digiworld/music'})
  function showStory(id, index) {
    const story=stories[id]
    const copyButton=one('.intro-primary')
    if(copyButton.dataset.label) {
      clearTimeout(copyButton.timer)
      copyButton.querySelector('[data-reserve] span').textContent=copyButton.dataset.label
    }
    for(const btn of root.querySelectorAll('[data-story]')) btn.setAttribute('aria-pressed',btn.dataset.story===id)
    const [apps,level,why]=selections[id]
    one('.intro-sources').innerHTML=apps.map(([name,project])=>`<div><b>${name}</b>${source(project)}</div>`).join('')
    one('.intro-explain strong').textContent=level
    one('.intro-explain span').textContent=why
    one('#intro-task').textContent='“'+story.request+'”'
    one('#intro-story').textContent=story.name+tr(' · Results',' · 实测判分')
    one('#intro-prompt').textContent=introPrompt(tr,story)
    if(embedded) one('#intro-detail').dataset.case=id
    const tabs=one('.intro-tabs')
    tabs.innerHTML=story.outcomes.map(([key,,label])=>`<button data-check="${key}" aria-controls="intro-figure intro-verdict">${label}</button>`).join('')
    function showCheck([key,score,,reason]) {
      for(const btn of tabs.children) btn.setAttribute('aria-pressed',Number(btn.dataset.check)===key)
      one('.mtb-scene').innerHTML=bridgeScene(id,key,zh)
      const verdict=one('.intro-verdict')
      verdict.classList.toggle('failed',!score)
      verdict.querySelector('i').textContent=score?'✓':'×'
      verdict.querySelector('b').textContent=(score?tr('Pass','通过'):tr('Fail','未通过'))+` · ${score} / 1`
      verdict.querySelector('small').textContent=reason
    }
    story.outcomes.forEach((result,i)=>tabs.children[i].onclick=()=>showCheck(result))
    showCheck(story.outcomes.find(outcome=>String(outcome[0])===index)||story.outcomes[0])
  }
  showStory(previous,checkpoint)
  for(const btn of root.querySelectorAll('[data-story]')) btn.onclick=()=>showStory(btn.dataset.story)

  // The visual follows the visible level. A manual choice holds until scrolling resumes.
  const rows=Array.from(root.querySelectorAll('.intro-levels>div'))
  const panel=one('.intro-sticky')
  function showLayer(i) {
    if(panel.dataset.selected===String(i)) return
    rows.forEach((row,j)=>row.querySelector('button').setAttribute('aria-pressed',i===j))
    panel.innerHTML=rows[i].querySelector('.intro-inline').innerHTML
    panel.dataset.selected=i
  }
  showLayer(0)
  rows.forEach((row,i)=>row.querySelector('button').onclick=()=>showLayer(i))
  root.layerObserver?.disconnect()
  root.layerResize?.disconnect()
  function syncLayers() {
    for(const row of rows) row.querySelector('button').disabled=!panel.offsetWidth
  }
  syncLayers()
  if('ResizeObserver' in window) {
    root.layerResize=new ResizeObserver(syncLayers)
    root.layerResize.observe(panel)
  }
  if('IntersectionObserver' in window) {
    root.layerObserver=new IntersectionObserver(entries=>{
      if(!panel.offsetWidth||!entries.some(e=>e.isIntersecting)) return
      const distances=rows.map(row=>{
        const rect=row.getBoundingClientRect()
        return Math.abs((rect.top+rect.bottom)/2-innerHeight*.48)
      })
      showLayer(distances.indexOf(Math.min(...distances)))
    },{rootMargin:'-42% 0px -46% 0px', threshold:[0,.25,.5]})
    rows.forEach(row=>root.layerObserver.observe(row))
  }

  function showStage(index) {
    for(const button of root.querySelectorAll('[data-stage]')) button.setAttribute('aria-pressed',button.dataset.stage===index)
    root.querySelector('#stage-detail').textContent=[
      tr('The starting state satisfies neither check.','还没点「喜欢」，也没建歌单。'),
      tr('The song is liked. The matching playlist is still missing.','已经给歌曲点了「喜欢」，但还没建同名歌单。'),
      tr('The new playlist matches the starting song title. Existing playlists are intact.','新歌单的名字和开始时播放的歌名一致，原有歌单也都保留了。'),
      tr('Running setup again clears both changes. The task is ready for another attempt.','重置后，「喜欢」和新建的歌单都已清除，可以再试一次。')
    ][index]
    const flags=stages[index]
    for(const [i,id] of ['like','playlist'].entries()) {
      const el=root.querySelector('#'+id)
      el.textContent=flags[i]?'✓':'×'
      el.classList.toggle('miss',!flags[i])
      el.setAttribute('aria-label',flags[i]?tr('Passed','通过'):tr('Failed','未通过'))
    }
    root.querySelector('#score').textContent=Number(flags.every(Boolean))+' / 1'
  }
  showStage(stage)
  for(const button of root.querySelectorAll('[data-stage]')) button.onclick=()=>showStage(button.dataset.stage)
  for(const button of root.querySelectorAll('[data-copy]')) button.onclick=async()=>{
    const target=root.querySelector('#'+button.dataset.copy)
    const text=button.querySelector('[data-reserve] span')||button
    const label=button.dataset.label||text.textContent
    clearTimeout(button.timer)
    button.dataset.label=label
    try {
      await navigator.clipboard.writeText(target.textContent)
      text.textContent=tr('Copied','已复制')
      button.timer=setTimeout(()=>{text.textContent=label},2000)
    } catch {
      const details=target.closest('details')
      if(details) details.open=true
      target.scrollIntoView({block:'nearest'})
      const range=document.createRange()
      range.selectNodeContents(target)
      const selection=window.getSelection()
      selection.removeAllRanges()
      selection.addRange(range)
      text.textContent=tr('Copy manually','请手动复制')
    }
    root.querySelector('.intro-status').textContent=text.textContent
  }
}

if(document.getElementById('standalone')) {
  const page=document.getElementById('standalone')
  const locale=document.getElementById('locale')
  const url=new URL(location.href)
  let chinese=url.searchParams.get('lang')==='zh'
  function render() {
    locale.textContent=chinese?'English':'中文'
    locale.lang=chinese?'en':'zh'
    document.documentElement.lang=chinese?'zh-CN':'en'
    document.title=(chinese?'项目介绍':'Overview')+' · Mobile Task Bridge'
    renderOverview(page,chinese,false)
  }
  locale.onclick=()=>{
    chinese=!chinese
    if(location.protocol!=='file:') {
      url.searchParams.set('lang',chinese?'zh':'en')
      history.replaceState(null,'',url)
    }
    render()
  }
  render()
}
