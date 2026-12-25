'use strict'

// Published cases are read-only. The L0 editor and the user's app selection keep separate drafts.
const caseGallery=(()=>{
  let filter='', query=''
  // Keep the tested app ID in the scripts. The catalog exposes the same reviewed build.
  const bundled={'local/sms-tables':'mtb/sms-tables'}
  const appFor=id=>byId(bundled[id]||id)
  const localNames={
    'local/sms-tables':['SMS Tables','行信'],
    'local/parcel-desk':['Parcel Desk','包裹代收处'],
    'local/voicemail':['Voicemail','语音信箱']
  }
  const localNameFor=id=>localNames[id]?t(...localNames[id]):id
  const levels=()=>({
    L0:t('Combine apps','选择和组合应用'), L1:t('Seed data','补充初始数据'), L2:t('Fix a bug','修复应用问题'),
    L3:t('Extend a feature','添加功能'), L4:t('Add a local app','接入或开发应用')
  })
  const cases=()=>data.cases||[]
  const current=()=>cases().find(c=>c.id===params.get('case'))
  const props=c=>`data-case="${esc(c.id)}"`
  const tag=k=>`<span class="case-tag" title="${esc(levels()[k])}">${esc(k)}</span>`
  const labels=c=>`<div class="case-tags">${c.levels.map(tag).join('')}</div>`
  const filename=c=>`mtb-${c.id}.zip`
  const download=c=>action('case-zip',t('Download task ZIP','下载任务 ZIP'),'primary','download',props(c))

  function appList(c,detail=false) {
    return `<div class="case-apps">${c.apps.map(id=>{
      const a=appFor(id), name=a?appName(a):localNameFor(id)
      const source=a?sourceText(a):c.revision?t('Included with this case','案例自带模拟应用'):t('Local prototype · report only','本地原型 · 仅报告')
      return `<span title="${esc(id)}">${badge(a?.name||name,detail?30:22)}<span><span class="case-app-name">${esc(name)}</span> <small>${esc(!detail&&a?a.source:source)}</small></span></span>`
    }).join('')}</div>`
  }

  function bundledLink(app) {
    if(state.candidates) return ''
    const ids=app==='selection'?currentSetup().apps:[app]
    if(ids.length!==1) return ''
    const c=cases().find(row=>row.apps.length===1&&bundled[row.apps[0]]===ids[0])
    return c&&c!==current()?action('case',t(...c.title),'link','next',props(c)):''
  }
  function setupFor(c,entries) {
    if(!c.example&&!c.sample) return
    const group=c.example?exampleGroup(c.example):c.id
    return entries.find(item=>item.group===group)
  }
  function configure(c,entry) {
    if(!entry) return ''
    const {key,variants,group}=entry
    const label=key||variants.length>1?t('Configure task','配置任务'):t('View setup','查看配置')
    // Start with the combination shown in the report. The picker lists the other variants.
    const attrs=c.sample?`data-id="${esc(c.sample)}"`:`data-example="${esc(key)}"`
    return action(c.sample?'fixed':'example',label,'link case-config','',attrs+` data-group="${esc(group)}"`)
  }
  // These project examples also appear in Community. Keep the short introduction
  // here and show the full request in the detail view and in search.
  const captions={
    diary:['Copy just the current song title into a new note. Keep all existing notes and likes.',
        '把正在播放的歌名写进一条新笔记。旧笔记和喜欢的歌都保留。'],
    prices:['A phone costs less in one store. Does a coupon make the other store cheaper?',
        '两家店卖同款手机，标价更低的那家，用完券还便宜吗？'],
    sms:['Log each debit just once, even if the bank sends the same alert twice.',
        '把扣款通知自动记进表格。同一笔交易收到两条短信，也只记一次。'],
    classes:['Add one to-do per class. Leave out work events and keep existing notes.',
        '把课表里的每门课各记成一条待办。跳过工作日程，保留旧笔记。']
  }
  const description=(id,fallback)=>t(...(Object.hasOwn(captions,id)?captions[id]:fallback))
  function card(c,entry) {
    const group=entry?` data-sample="${esc(entry.group)}"`:''
    const availability=c.revision?(publicView?t('Export locally','可在本地导出'):t('Scripts + ZIP','可下载脚本')):t('Report only','仅提供报告')
    return `<article class="case-card"${group}>
      <div class="case-row">${labels(c)}<small>${availability}</small></div>
      <h2><button class="case-link" data-act="case" ${props(c)}>${esc(t(...c.title))} ${icon('arrow',17)}</button></h2>
      ${line(description(c.id,c.task))}${appList(c)}
      ${entry?`<div class="case-row case-options">${sourceSummary(c.apps.map(byId),entry.counts)}${configure(c,entry)}</div>`:''}</article>`
  }
  function matches(c) {
    if(filter&&!c.levels.includes(filter)) return false
    if(!query.trim()) return true
    const terms=[c.id,...c.title,...c.task,...c.apps,description(c.id,c.task)]
    for(const id of c.apps) {
      const a=appFor(id)
      terms.push(...(a?[a.id,a.name,a.english_name,a.source,...a.aliases]:localNames[id]||[]))
    }
    return terms.join(' ').toLowerCase().includes(query.trim().toLowerCase())
  }
  function list(entries) {
    $('#title').innerHTML=`<div class="examples-heading"><div><h1>${t('Examples','实测案例')}</h1><span id="case-count" aria-live="polite"></span></div>
      ${publicView?'':action('import',t('Open task JSON','打开任务 JSON'),'link','upload')}</div>`+
      line(t('See how each task was built and which mistakes the evaluator caught.',
             '看看每个任务是怎么搭建的，评估器又识别出了哪些错误。'))
    const choices={'':t('All','全部'),...levels()}
    const search=t('Search tasks or apps','搜索任务或应用')
    const area=$('#cases')
    area.innerHTML=`<div class="case-tools">
      <div class="case-filters" role="group" aria-label="${t('Changes','改动类型')}">${
      Object.entries(choices).map(([k,v])=>action('case-filter',k?k+' · '+v:v,'subtle','',
        `data-level="${k}" aria-pressed="${filter===k}"`)).join('')}</div>
      <input type="search" id="case-query" value="${esc(query)}" placeholder="${search}" aria-label="${search}">
      </div><div class="case-grid"></div>`
    function populate() {
      const visible=cases().filter(matches)
      if(!filter&&!query.trim()) {
        const order=Object.keys(captions)
        const rank=c=>order.includes(c.id)?order.indexOf(c.id):order.length
        visible.sort((a,b)=>rank(a)-rank(b))
      }
      $('#case-count').textContent=visible.length===cases().length?String(visible.length):visible.length+' / '+cases().length
      $('.case-grid').innerHTML=visible.map(c=>card(c,setupFor(c,entries))).join('')||
        line(t('No matches. Try another app, task or change level.','没有匹配的案例。试试其他应用、任务或改动层级。'),'no-results')
    }
    $('#case-query').oninput=event=>{query=event.target.value;populate()}
    populate()
  }
  function outputs(c,entry) {
    if(!c.revision) return c.id==='voicemail'?
      line(t('Only the test report is available. The synthetic audio used in this run is not included.',
             '本次测试用的模拟留言录音没有随项目提供，这里只展示实测报告。')):
      line(t('Only the test report is available. This run used app extensions or test data that are not included.',
             '本次测试用到的应用扩展或测试数据没有随项目提供，这里只展示实测报告。'))
    const local=c.apps.length===1&&c.apps[0].startsWith('local/')
    const shared=local&&appFor(c.apps[0])
    const notes=setupNotes(c.apps.map(byId).filter(Boolean))
    return `<div class="case-files">
        <div>${mono('setup.py')} ${t('Install and reset the apps','安装并重置应用')}</div>
        <div>${mono('evaluator.py')} ${t('Check the result','检查任务是否完成')}</div></div>
      ${publicView?line(t('Export both scripts from your local checkout using the command below.','在本地项目目录运行下面的命令，即可导出两份脚本。')):line(t(`The ZIP contains both scripts for the ${c.lang==='en'?'English':'Chinese'} task.`,
               `ZIP 包含两个脚本，任务指令为${c.lang==='en'?'英文':'中文'}。`))}
      ${c.rechecked?line(t(`Retested on Android 13 with these scripts. All ${c.rechecked} checkpoints matched offline replay.`,
        `这两份脚本已在 Android 13 上复测，${c.rechecked} 个检查点的设备判分与离线复判全部一致。`),'resource-note case-recheck'):''}
      ${c.historical?line(t('The Android results below are from an earlier version. We verified the current export but have not rerun these scripts on a device.',
        '下方实测结果来自旧版脚本。当前版本已通过导出检查，尚未在设备上重新测试。'),'resource-note case-version'):''}
      ${local?line(t('The offline mock app is included in setup.py. Build its APK locally with Android SDK tools and a JDK.',
        '这个离线模拟应用的源码已包含在 setup.py 中。安装 Android SDK 和 JDK 后，可在本机打包成 APK。')):''}
      ${c.id==='sms'?line(t('SMS Tables uses simulated alerts and does not read Android messages. The App Catalog offers the same pinned build for reuse.',
        '行信只接收模拟来信，不会读取手机短信。应用目录里收录了同一版本，你也可以单独使用。')):''}
      ${shared?`<div class="links">${preview(shared)}${action('details',t('App details','应用详情'),'link','',idAttr(shared))}</div>`:''}
      ${c.id==='reorder'?line(t('Use --answer to supply the previous order total in yuan.','请用 --answer 提交上一次订单的实付金额，单位为元。')):''}
      ${notes.map(note=>line(note,'resource-note')).join('')}
      <details><summary>${t('Exact instruction in the scripts','查看脚本中的任务原文')}</summary>
        ${line(c.instruction)}
        ${c.id==='prices'?line(t('Pass the reply with --answer. Use three clauses, for example “淘宝 X 元，京东 Y 元，京东更便宜”.',
          '用 --answer 传入回答。请写明两个价格和更便宜的平台，用逗号隔开，例如「淘宝 X 元，京东 Y 元，京东更便宜」。')):''}</details>
      ${c.id==='receipt'?line(t('On a new host, run setup.py prepare before replay to fetch the pinned Marlin Mail page.',
        '如果换了电脑，复判前请先运行 python3 setup.py prepare，下载指定版本的 Marlin Mail 页面。')):''}
      ${publicView?'':`<div class="case-actions">${action('case-preview',t('View scripts','查看脚本'),'subtle','terminal',props(c))}${download(c)}${configure(c,entry)}</div>`}
      <details${publicView?' open':''}><summary>${t('Export from the command line','用命令行导出')}</summary>${command(`python3 -m mtb.cases ${c.id} --out out/${c.id}`)}
        ${command(`python3 out/${c.id}/setup.py describe`)}</details>`
  }
  function detail(c,entry) {
    $('#title').innerHTML=action('examples',t('← All examples','← 全部案例'),'link')+
      `<div class="case-name"><h1>${esc(t(...c.title))}</h1>${labels(c)}</div>`
    document.title=t(...c.title)+' · Mobile Task Bridge'
    const marks={pass:t('Pass','通过'),fail:t('Fail','未通过'),invalid:t('Invalid','无效')}
    return `<blockquote class="case-request"><strong>${t('Task','任务需求')}</strong>${line(t(...c.task))}</blockquote>
      <div class="case-detail"><div>
        <section><h2>${t('Building the task','构建过程')}</h2>${line(t(...c.summary))}${appList(c,true)}
        ${c.changes.map(x=>`<div class="case-step">${tag(x.level)}${line(t(...x.text))}</div>`).join('')}</section>
        <section><h2>${t('What counts as success','成功条件')}</h2>${line(t(...c.grading))}
        <h3>${t('Limits','验证范围')}</h3>${line(t(...c.scope))}</section>
      </div><div>
        <section><h2>${t('Deliverables','交付物')}</h2>${outputs(c,entry)}</section>
        <section><h2>${t('Selected checks','实测结果节选')}</h2>${line(t(...c.method))}
        <ul class="case-checks">${c.checks.map(x=>`<li><span><small>${x.kind==='device'?t('Android GUI','Android 实测'):t('Offline variant','离线模拟')}</small>
          ${esc(t(...x.label))}</span><strong class="case-${esc(x.result)}">${marks[x.result]}</strong></li>`).join('')}</ul>
        ${line(t('Each verdict is the evaluator’s response to that attempt. Incorrect attempts should fail.',
                 '右侧是每次操作的判分结果。我们也故意做错了一些步骤，检查评估器能否识别错误。'),'case-note')}</section>
      </div></div>`
  }
  function render(entries) {
    const c=current(), area=$('#cases')
    area.hidden=false
    if(c) area.innerHTML=detail(c,setupFor(c,entries))
    else list(entries)
    return !!c
  }
  async function handle(el) {
    const {act,level}=el.dataset
    if(state.candidates) return
    if(act==='case-filter') {
      filter=level
      examplesView()
      $(`[data-act="case-filter"][data-level="${level}"]`).focus({preventScroll:true})
      return
    }
    const c=cases().find(item=>item.id===el.dataset.case)
    if(!c) return
    if(act==='case') {
      if($('#dialog').open) clearDialog()
      params.delete('source')
      params.set('view','examples')
      params.set('case',c.id)
      history.pushState(null,'',location.pathname+'?'+params.toString())
      showLocation()
      full()
      window.scrollTo(0,0)
      $('#workspace').focus({preventScroll:true})
      return
    }
    if(!c.revision) return
    const payload={id:c.id,revision:c.revision}
    if(act==='case-zip') return save(filename(c),await request('case',payload,true))
    const files=await request('case-files',payload)
    if(state.view!=='examples'||current()!==c) return
    const names=['setup.py','evaluator.py']
    modal(t(...c.title),`<div class="case-tabs">${names.map(name=>`<button class="subtle" type="button" aria-pressed="false">${name}</button>`).join('')}</div>
      <pre tabindex="0" class="case-code"></pre>`,'case-modal',download(c))
    const tabs=$('.case-tabs').querySelectorAll('button')
    tabs.forEach((btn,i)=>btn.onclick=()=>{
      tabs.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)))
      const code=$('.case-code')
      code.textContent=files[names[i]]
      code.scrollTop=code.scrollLeft=0
    })
    tabs[0].click()
  }
  return {render,handle,bundledLink,description}
})()
