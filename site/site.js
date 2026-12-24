'use strict'

// Shared by the public site, local app, and standalone page. This is a preview of saved
// results, not a live emulator. Each outcome refers to a device check in cases.json.
function overviewCases(tr) {
  return {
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

function renderOverview(root, zh, embedded, readOnly=false) {
  const tr = (en,cn) => zh ? cn : en
  const one = selector=>root.querySelector(selector)
  const stage = one('[data-stage][aria-pressed=true]')?.dataset.stage ?? '2'
  const stories = overviewCases(tr)
  const previous = one('[data-story][aria-pressed=true]')?.dataset.story ?? 'diary'
  const checkpoint = one('[data-check][aria-pressed=true]')?.dataset.check
  const stages = [[false,false],[true,false],[true,true],[false,false]]
  const task = tr('Like the current song in Sonora Music. In DigiWorld Music, create a playlist named after that song. Keep all existing playlists.',
    '在 Sonora Music 里给正在播放的歌点个「喜欢」，再去 DigiWorld Music 新建一个歌单，用这首歌的歌名命名。保留原来的所有歌单。')
  const copy = (id,label=tr('Copy','复制')) => `<button type="button" data-copy="${id}">${label}</button>`
  const browse = `python3 -m mtb browse${zh?' --lang zh':''}`
  const numbers = [[15,tr('Sources','个应用来源')],[305,tr('Apps','种应用')],[502,tr('Versions','个应用版本')],[34,tr('Case studies','个实测案例')]]
  const levels = [
    [tr('Combine apps','组合应用'),tr('Both apps already work. Use the track playing in MAI-Gym’s Sonora Music as the text of a note in MobileGym++.',
      '两款应用现有的功能就够用。读出 MAI-Gym 里正在播放的歌名，写到 MobileGym++ 的笔记里。')],
    [tr('Set initial data','补充初始数据'),tr('A fair comparison needs matching phones. Put the same model, color and storage size in both stores, alongside other variants.',
      '两家店没有同款手机？补上型号、颜色和容量都相同的商品，再放入其他规格供选择。')],
    [tr('Repair an app','修复应用问题'),tr('White text disappeared on a white button in Taobao. Restore contrast while keeping the pricing rules intact.',
      '淘宝模拟应用里的按钮白底白字，看不清。给按钮换个深色背景，保留原来的计价规则。')],
    [tr('Extend a feature','补充局部功能'),tr('JD showed the final price only on screen. Save the checkout preview and applied coupon so the evaluator can verify both.',
      '京东的到手价只显示在屏幕上。让应用记录结算页的价格和用券情况，评估器就能核对。')],
    [tr('Integrate a local app','接入本地应用'),tr('Reuse an app or agree on a new design. SMS Tables combines a simulated inbox, rules and a spreadsheet in one offline app.',
      '可以复用本地应用，也可以先确认设计，再新建应用。「行信」把模拟收件箱、记账规则和表格做进了同一个离线应用。')]
  ]
  const action=(act,label)=>embedded?`<button data-act="${act}">${label} <span aria-hidden="true">↗</span></button>`:''
  const fileIcon=`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M6 3h8l5 5v13H6z M14 3v6h5M11 12l-2 2 2 2m3-4 2 2-2 2"/></svg>`
  root.innerHTML=`<div class="mtb-intro">
    <div class="intro-hero">
      <div class="intro-top">
        <div class="intro-kicker">Mobile Task Bridge<span> / v0.1.0</span></div>
        <h1>${tr('Describe a task.<br>Get an <em>Android setup<br>and evaluator.</em>','描述一个任务，<br>自动生成 <em>Android<br>环境和评估器。</em>')}</h1>
        <p>${tr('Your coding agent picks mock apps from different projects, sets up a repeatable test environment and writes the grading rules.',
          '用 coding agent 打开项目。它会帮你从不同来源挑选模拟应用，搭好可重复运行的测试环境，写好判分规则。')}</p>
        <button class="intro-watch" type="button" aria-haspopup="dialog">
          <svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true">
            <circle cx="16" cy="16" r="16" fill="#ffcf75"/>
            <path d="M12 10.7q0-1.7 1.5-.9l9 5.2q1.5 1 0 2l-9 5.2q-1.5.8-1.5-.9z" fill="#103b33"/>
          </svg>
          ${tr('Watch demo','观看演示')} <span>2:40</span>
        </button>
        <div class="intro-stories" role="group" aria-label="${tr('Example tasks','示例任务')}">
          ${Object.entries(stories).map(([id,item])=>`<button data-story="${id}">${item.name}</button>`).join('')}
          ${embedded&&!readOnly?`<button data-act="guide">+ ${tr('Custom task','自定义任务')}</button>`:''}
        </div>
        <blockquote id="intro-task"></blockquote>
        <div class="intro-actions">
          <button type="button" data-copy="intro-prompt" class="intro-primary">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M9 8h11v13H9zM5 16H4V3h11v2"/></svg>
            <span data-reserve="${tr('Copy example prompt','复制给 coding agent')}"><span>${tr('Copy example prompt','复制给 coding agent')}</span></span>
          </button>
          ${embedded?`<button data-act="case" id="intro-detail">${tr('View this case','查看这次实测')} ↗</button>`:''}
        </div>
        <div class="intro-files"><span>${tr('Output','导出')}</span><code>${fileIcon}setup.py</code><code>${fileIcon}evaluator.py</code></div>
        <details class="intro-example"><summary>${tr('Read prompt','查看完整提示词')}</summary><code id="intro-prompt"></code></details>
      </div>
      <div class="mtb-scene" aria-hidden="true"></div>
    </div>
    <div class="intro-results">
      <div><b id="intro-story"></b><small>${tr('Illustrated screens · Android test results','界面为示意图，判分来自 Android 实测')}</small></div>
      <div class="intro-tabs" role="group" aria-label="${tr('Compare actions','对比不同操作')}"></div>
      <div class="intro-verdict" aria-live="polite" aria-atomic="true">
        <i aria-hidden="true"></i><div><b></b><small></small></div>
      </div>
    </div>
    <dl class="intro-numbers">${numbers.map(([n,label])=>`<div><dt>${label}</dt><dd>${n}</dd></div>`).join('')}</dl>

    <section class="intro-section intro-inventory">
      <div>
        <div class="intro-kicker">01 &nbsp; / &nbsp; ${tr('App catalog','应用资源')}</div>
        <h2>${tr('Different projects.<br>One emulator.','把不同项目的应用<br>装进同一台模拟器')}</h2>
        <p>${tr('The same app can have different features and data in each project. Compare versions in the catalog. Locally, you can export a setup script for just the apps you need.',
        '同一款应用在不同项目里，功能和数据可能差别很大。可以在目录里比较不同版本，也可以在本地选好应用，单独导出安装脚本。')}</p>
        <div class="intro-actions">${action('catalog',tr('App catalog','应用目录'))}${action('sources',tr('Sources','来源库'))}</div>
      </div>
      <div class="intro-composite" aria-hidden="true">${bridgeInventory(zh)}</div>
    </section>
    <section class="intro-section">
      <div class="intro-kicker">02 &nbsp; / &nbsp; ${tr('Task construction','构建任务')}</div>
      <h2>${tr('What if the apps don’t fit the task?','现有应用还差什么？')}</h2>
      <p class="intro-lead">${tr('Your coding agent checks the interface, data and grading evidence. L0–L4 describe changes to the environment. A single task can use several levels.',
        '你的 coding agent 会先检查应用的功能和数据，再确认如何判分。L0 到 L4 表示要对环境做哪些改动。同一个任务可能涉及多种改动。')}</p>
      <div class="intro-walk">
        <dl class="intro-levels">${levels.map(([name,example],i)=>`<div>
          <dt><button data-layer="${i}"><span>L${i}</span>${name}</button></dt>
          <dd>${example}</dd>
          <dd class="intro-inline" aria-hidden="true">${bridgeLayer(i,zh)}</dd>
        </div>`).join('')}</dl>
        <div class="intro-sticky" aria-hidden="true"></div>
      </div>
      <p class="intro-policy">${tr('Only L0 runs automatically by default. For L1–L4, your coding agent explains the gap, effort and alternatives and asks before making changes unless you’ve already agreed. A new app needs design approval. Changing your goal requires separate consent.',
        '默认只允许 L0。对于未提前授权的 L1–L4 改动，coding agent 会先说明问题、工作量和替代方案，等你决定是否继续。新建应用要先确认设计，修改任务要求也要单独征得同意。')}</p>
    </section>
    <section class="intro-section">
      <div class="intro-kicker">03 &nbsp; / &nbsp; ${tr('Validation','验证与复用')}</div>
      <h2>${tr('What earns a passing score?','怎样判断任务做对了？')}</h2>
      <p class="intro-lead">${tr('Check a complete run, a partial attempt and a reset on a dedicated emulator. Replay the saved evidence offline. You can also ask for an independent review of the grading rules.',
        '在专用模拟器上试试做对、只做一半和重置后分别得多少分。用保存的记录离线复判，还可以请另一个 coding agent 独立审查判分规则。')}</p>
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
    <section class="intro-section intro-how">
      <div class="intro-kicker">04 &nbsp; / &nbsp; ${tr('Quick start','快速开始')}</div>
      <h2>${tr('Build your first task','试着构建第一个任务')}</h2>
      <div class="intro-demo">
        <ol>
          <li><b>${tr('Open the project','打开项目')}</b><p>${tr('Clone or unpack the repository. Open it in your coding agent and ask it to read @AGENTS.md.',
            '克隆仓库或解压便携包。用 coding agent 打开项目，请它先读 @AGENTS.md。')}</p></li>
          <li><b>${tr('Describe success','描述任务')}</b><p>${tr('Paste an example prompt or describe your goal, required actions and what must stay unchanged.',
            '粘贴示例提示词，或描述自己的任务。说清楚哪些步骤不能省、哪些数据要保留。')}</p></li>
          <li><b>${tr('Run the exported pair','运行任务')}</b><p>${tr('Run setup.py on a dedicated emulator. Let your GUI agent act, then run evaluator.py to grade the result.',
            '用 setup.py 准备专用模拟器。让 GUI Agent 执行任务，再运行 evaluator.py 检查结果。')}</p></li>
        </ol>
        <div class="intro-transcript">
          <div class="intro-label"><span>${tr('Listening diary · Trial summary','听歌日记 · 实测摘要')}</span><span aria-hidden="true">● ● ●</span></div>
          <p>${tr('Save the current song title in a new note called Now Playing.','把正在播放的歌名记进一条叫 Now Playing 的新笔记。')}</p>
          <b>Coding agent</b>
          <div>${tr('Used Sonora Music and Notes. Saved the note and returned to the list before grading.','选用 Sonora Music 和笔记。保存后先返回笔记列表，再读取结果。')}</div>
          <code>${fileIcon}setup.py &nbsp; ${fileIcon}evaluator.py</code>
          <strong>✓ &nbsp; ${tr('4 Android checks matched offline replay','4 次设备判分均与离线复判一致')}</strong>
        </div>
      </div>
      <div class="intro-start">
        <div><h3>${tr('Open the local workspace','打开本地工作区')}</h3>
          <p>${tr('Run this in the project folder with Python 3.10+. To test on Android, install the SDK and check dependencies with python3 -m mtb doctor.',
             '在项目根目录用 Python 3.10 或更高版本运行这条命令。要在模拟器上运行任务，请先安装 Android SDK，再用 python3 -m mtb doctor 检查依赖。')}</p>
        </div>
        <div class="intro-cmd"><code id="browse-cmd">${browse}</code>${copy('browse-cmd')}</div>
      </div>
      ${embedded?`<div class="intro-actions">
        ${action('examples',tr('Explore examples','浏览实测案例'))}
        ${action('community',tr('Reuse a community task','复用社区任务'))}
      </div>`:''}
    </section>
    <div role="status" class="intro-status"></div>
  </div>`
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
    one('#intro-task').textContent='“'+story.request+'”'
    one('#intro-story').textContent=story.name+tr(' · Results',' · 实测判分')
    one('#intro-prompt').textContent=introPrompt(tr,story)
    if(embedded) one('#intro-detail').dataset.case=id
    const tabs=one('.intro-tabs')
    tabs.innerHTML=story.outcomes.map(([key,,label])=>`<button data-check="${key}">${label}</button>`).join('')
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
