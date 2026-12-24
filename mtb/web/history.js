'use strict'

const validHistoryAttempt=id=>typeof id==='string'&&/^[a-f0-9]{16}-[1-9][0-9]*$/.test(id)

// Read only. Filters and expanded records stay in this view, outside the URL and catalog drafts.
const taskHistory=(()=>{
  const statuses={
    reviewed:['Plan accepted only','仅同意方案'], analyzing:['Analyzing','分析中'], pending:['Awaiting approval','待确认'],
    alternatives:['Exploring alternatives','寻找替代方案'], building:['Building','构建中'],
    exported:['Exported','已导出'], validating:['Validating','验证中'], completed:['Completed','已完成'],
    declined:['Declined','用户放弃'], deferred:['Deferred','暂缓'], blocked:['Blocked','受阻'],
    failed:['Failed','失败'], skipped:['Skipped','已跳过'], superseded:['Superseded','已被新尝试取代']
  }
  const actions={
    draft:['Inspection draft','检查草稿'], 'accept-plan':['Accepted plan only','仅同意方案'],
    start:['Started','开始'], retry:['Retried','重新尝试'], propose:['Proposed changes','提交方案'],
    approve:['Approved by user','用户单独确认'], reject:['Proposal rejected','方案被拒绝'],
    policy:['Initial policy added later','补录原始授权'], instance:['Task instance','任务实例'],
    rebuild:['Rebuilt identical scripts','重建相同脚本'], superseded:statuses.superseded,
    alternatives:['Alternatives requested','请求替代方案'], defer:['Deferred','暂缓任务'],
    decline:['Task declined','用户放弃任务'], export:['Export','导出'], batch:['Batch','批量处理'],
    plan:['Planning','方案检查'], review:['Review','审核'], update:['Update','进展'], revise:['Revision requested','修改方案'],
    complete:['Completed','完成'], failed:['Failed','失败'], blocked:['Blocked','受阻']
  }
  const policySources={
    flags:['Command options','命令参数'], file:['Policy file','授权文件'], ask:['Ask each time','逐项确认'],
    inherit:['Previous attempt','继承上次尝试'], default:['Default','默认规则']
  }
  const reviewModes={
    ask:['Ask at delivery','基础验收后询问'], standard:['Basic checks only','只做基础验收'],
    enhanced:['Review after checks pass','基础验收通过后自动审查']
  }
  const reviewStatuses={
    offered:['Awaiting reply','已询问，等待答复'],
    unreviewed:['No independent review','未独立审查'], planned:['Review planned','已制定审查计划'],
    tested:['Cases replayed, awaiting verdict','已回放，待审查结论'], passed:['Passed','审查通过'],
    needs_fix:['Fix needed','需要修复'], needs_clarification:['Clarification needed','需要澄清'],
    insufficient:['Insufficient evidence','证据不足'], self_checked:['Self-check only','仅自查'],
    unavailable:['No independent context available','无法启动独立审查会话'], declined:['Review declined','已拒绝审查'],
    damaged:['Review failed verification','审查记录校验失败']
  }
  const permissions={allow:['Allowed','允许'],ask:['Ask first','先问我'],forbid:['Proposals only','禁止实施']}
  const archives={
    verified:['Archive verified','归档校验通过'], legacy:['Legacy record without an archive','旧记录未归档'],
    missing:['Archive missing','归档缺失'], damaged:['Archive failed verification','归档校验失败']
  }
  const outputs={
    match:['Both scripts match this version.','两份脚本均与此版本一致。'],
    missing:['One or both scripts are missing.','原目录中缺少一个或两个脚本。'],
    changed:['The scripts have changed. Do not use these paths for this version.','原目录中的脚本已改动，无法用来复现这个版本。'],
    unknown:['The scripts at these paths are unverified.','尚未核对原目录中的脚本。']
  }
  const sharedPaths=()=>t('Multiple versions list the same paths','不同版本登记了相同的脚本路径')
  const sizes={small:['Small','小'],medium:['Medium','中'],large:['Large','大']}
  const levels={L1:['Initial data','初始数据'],L2:['Repair','修复'],
    L3:['Extension','扩展'],L4:['Local app','本地应用']}
  const label=(labels,key)=>Object.hasOwn(labels,key)?t(...labels[key]):key
  const stage=status=>`<span class="history-status" data-status="${esc(status)}">${esc(label(statuses,status))}</span>`
  const when=iso=>{
    const d=new Date(iso)
    return Number.isFinite(d.getTime())?`<time datetime="${esc(iso)}">${esc(d.toLocaleString(t('en','zh-CN'),{
      dateStyle:'medium',timeStyle:'short'}))}</time>`:''
  }
  const pageSize=12
  let version=0,items=[],limit=pageSize
  const fields={query:'',status:'',app:'',level:''}
  const remember=()=>new Set([...document.querySelectorAll('.history-task[open]')].map(el=>el.dataset.task))
  function searchable(value) {
    return value&&typeof value==='object'?Object.values(value).map(searchable).join(' '):String(value??'')
  }
  function summarize(task) {
    const events=task.attempts.flatMap(a=>a.events)
    const changes=events.flatMap(e=>e.changes||[])
    const apps=unique([...events.flatMap(e=>e.apps||[]),...changes.map(c=>c.app)].filter(Boolean))
    const proposed=unique([...events.flatMap(e=>e.proposed||[]),...changes.map(c=>c.level)].filter(Boolean))
    const actual=unique(events.flatMap(e=>e.actual||[]))
    const rebuilds=events.filter(e=>e.action==='rebuild').length
    const changed=events.some(e=>e.artifact?.output==='changed')
    const shared=events.some(e=>e.artifact?.shared)
    const text=searchable([task,events.flatMap(e=>Object.keys(e.params||{}))]).toLowerCase()
    return {task,apps,proposed,actual,text,rebuilds,changed,shared}
  }
  const title=()=>t('My Tasks','我的任务')
  function filters(){
    function select(key,name,values) {
      return `<select data-history="${key}" id="history-${key}" aria-label="${name}" class="${fields[key]?'active':''}">
        ${options([['',name],...values],fields[key])}</select>`
    }
    const appIds=unique(items.flatMap(i=>i.apps))
    if(!appIds.includes(fields.app)) fields.app=''
    const scope=['actual','proposed'].flatMap(key=>pairs(levels).map(([id,name])=>
      [key+'-'+id,(key==='actual'?t('Applied','已用'):t('Proposed','提议'))+' · '+id+' '+name]))
    const search=t('Search tasks, notes and resources','搜索任务、说明和资源')
    $('#controls').innerHTML=`<div class="history-filters">
      <label class="search">${icon('search',19)}<input type="search" id="history-query" value="${esc(fields.query)}" aria-label="${search}" placeholder="${search}" autocomplete="off" spellcheck="false"></label>
      ${select('status',t('All statuses','全部状态'),pairs(statuses).filter(([id])=>id!=='superseded'))}
      ${select('level',t('All change levels','全部改动层级'),scope)}
      ${select('app',t('All apps','全部应用'),alphabetical(appIds))}
    </div>`
  }
  const row=(key,value)=>value?`<dt>${key}</dt><dd>${esc(value)}</dd>`:''
  const values=(key,list)=>list?.length?`<dt>${key}</dt><dd>${list.map(mono).join(' ')}</dd>`:''
  function change(c) {
    const reuse=c.reuse===true?t('Reuse','复用'):c.reuse===false?t('New work','需开发'):''
    return `<div class="history-change"><strong>${[c.level,c.app,label(sizes,c.size),reuse].filter(Boolean).map(esc).join(' · ')}</strong>
      <dl>${row(t('Problem','问题'),c.problem)}${row(t('Scope','改动范围'),c.scope)}
        ${row(t('App design','应用设计'),c.design)}${row(t('Impact','影响'),c.impact)}</dl></div>`
  }
  function scriptVersion({artifact,files,action:kind,status:stage},attemptId) {
    if(!artifact&&!files?.length) return ''
    const {event,archive='legacy',output='unknown',shared}=artifact||{}
    const heading=event?t('Event '+event,'事件 '+event):t('Archive','归档')
    const alert=(value,warn)=>warn?`<strong class="history-alert">${esc(value)}</strong>`:esc(value)
    const uncertain=shared&&output==='unknown'
    const message=uncertain?sharedPaths()+t('. Verify the files before use.','，使用前请先核验。'):label(outputs,output)
    const status=`<dt>${esc(heading)}</dt><dd>${alert(label(archives,archive),['damaged','missing'].includes(archive))}</dd>
      <dt>${t('Output now','当前文件')}</dt><dd>${alert(message,uncertain||['changed','missing'].includes(output))}</dd>`+
      values(t('Original paths','原路径'),files)
    // Only interpolate a canonical attempt ID and event number into a copyable shell command.
    if(archive!=='verified'||!validHistoryAttempt(attemptId)||!Number.isSafeInteger(event)||event<1) return status
    const restore=`python3 -m mtb history restore ${attemptId} --event ${event} --out out/restored/${attemptId}-${event}`
    const version=status+`<dt>${t('Restore via CLI','命令行恢复')}</dt><dd>${command(restore)}</dd>`
    if(!['export','batch'].includes(kind)||stage!=='exported') return version
    const share=artifact.shareable===true?
      action('share-task',t('Share your task','分享任务'),'subtle','',`data-attempt="${attemptId}" data-event="${event}"`):
      t('Sharing requires an export with archived build inputs.','只有同时归档了构建材料的正式导出才能分享。')
    return version+`<dt>${t('Share','分享')}</dt><dd>${share}</dd>`
  }
  function event(e,attemptId) {
    const levelNames=ids=>ids?.map(id=>id==='L4'?t('L4 · Reuse','L4 · 复用'):id)
    const policy=row(t('Policy source','授权来源'),label(policySources,e.policy_source))+
      (e.allowed?.length?values(t('Preauthorized','预授权'),levelNames(e.allowed)):
        e.allowed?row(t('Preauthorized','预授权'),t('None','无')):'')+
      values(t('Forbidden','禁止'),levelNames(e.forbidden))+
      (e.allowed||e.design_mode?row(t('L4 design','L4 新建应用'),label(permissions,
        e.design_mode||(e.allow_design?'allow':e.forbidden?.includes('L4')?'forbid':'ask'))):'')
    const params=Object.entries(e.params||{}).map(([k,v])=>k+' = '+JSON.stringify(v)).join('\n')
    const missing=(e.missing||[]).map(c=>[c.level,c.app].join(' · '))
    const info=policy+row(t('Parameters','实例参数'),params)+
      values(t('Preauthorized','预授权'),e.preauthorized)+values(t('User approved','用户单独确认'),e.approved)+
      (e.changes?.length?'':values(t('Apps','应用'),e.apps))+
      values(t('Needs approval','仍需确认'),missing)+
      (e.changes?.length?'':values(t('Proposed','提议'),e.proposed))+values(t('Applied','已用'),e.actual)+row(t('Revised task','调整后的任务'),e.revised)+
      values(t('Resources','资源'),e.resources)+scriptVersion(e,attemptId)+values(t('Evidence','验证依据'),e.evidence)
    const actionName=e.action==='propose'&&e.status==='building'?t('Preauthorized proposal','方案已获预授权'):label(actions,e.action)
    return `<li><div class="history-meta"><strong>${esc(actionName)}</strong>
      ${!['defer','decline','complete','alternatives','accept-plan','rebuild'].includes(e.action)&&e.status!==e.action?esc(label(statuses,e.status)):''}${when(e.at)}</div>
      ${e.note?line(e.note):''}${info?`<dl>${info}</dl>`:''}${(e.changes||[]).map(change).join('')}</li>`
  }
  function reviewInfo({mode='ask',status='unreviewed',event,cases,mismatches,skipped}={}) {
    const result=label(reviewStatuses,status)
    const at=event?t(' · Event '+event,' · 事件 '+event):''
    const details=cases||skipped?t(
      ' · '+cases+' case'+(cases===1?'':'s')+', '+mismatches+' mismatch'+(mismatches===1?'':'es'),
      ' · '+cases+' 个用例，'+mismatches+' 个与预期不符'):''
    const omitted=skipped?t(' · '+skipped+' skipped',' · 跳过 '+skipped+' 个'):''
    return `<dl class="history-review">
      ${row(t('Preference','审查偏好'),label(reviewModes,mode))}
      ${row(t('Independent review','独立审查'),result+at+details+omitted)}</dl>`
  }
  function attempt(a,i) {
    const check=validHistoryAttempt(a.id)&&a.events.some(e=>e.artifact?.output==='unknown')
    return `<section class="history-attempt">
      <div class="history-meta"><h3>${t('Attempt ','第 ')+(i+1)+t('',' 次尝试')}</h3>${stage(a.status)}${mono(a.id)}</div>
      ${reviewInfo(a.review)}
      ${check?`<p>${t('To check the original files, run','如需核对原目录中的脚本，请运行')} ${mono('python3 -m mtb history artifacts '+a.id)}</p>`:''}
      <ol>${a.events.map(e=>event(e,a.id)).join('')}</ol></section>`
  }
  const attemptsText=n=>t(n+' attempt'+(n===1?'':'s'),n+' 次尝试')
  const rebuildsText=n=>t(n+' rebuild'+(n===1?'':'s'),n+' 次重建')
  function card({task,apps,proposed,actual,rebuilds,changed,shared},expanded) {
    const n=attemptsText(task.attempts.length)+(rebuilds?' · '+rebuildsText(rebuilds):'')
    const warning=changed?t('Scripts changed at original paths','原目录中的脚本已改动'):shared?sharedPaths():''
    return `<details class="card history-task" data-task="${esc(task.id)}" ${expanded.has(task.id)?'open':''}>
      <summary><span class="history-meta">${stage(task.status)}${mono(task.id)}${n}
        ${warning?`<span class="history-alert">${warning}</span>`:''}${when(task.updated)}</span>
      <strong class="history-description">${esc(task.task)}</strong>
      <span class="history-meta">${proposed.length?`<span>${t('Proposed','提议')} <b>${esc(proposed.join(' · '))}</b></span>`:''}
        <span>${t('Applied','已用')} <b>${esc(actual.join(' · ')||'—')}</b></span>${apps.map(mono).join('')}</span>
      ${icon('down',18)}</summary>${task.attempts.map(attempt).reverse().join('')}</details>`
  }
  function results(expanded=remember()) {
    const query=fields.query.toLowerCase().trim()
    const [kind,level]=fields.level.split('-')
    const found=items.filter(i=>(!fields.status||i.task.status===fields.status)&&(!fields.app||i.apps.includes(fields.app))&&
      (!level||i[kind].includes(level))&&i.text.includes(query))
    const count=t(`${found.length} of ${items.length} request${items.length===1?'':'s'}`,`显示 ${found.length} / ${items.length} 条需求`)
    const attempts=attemptsText(found.reduce((n,i)=>n+i.task.attempts.length,0))
    const rebuilds=rebuildsText(found.reduce((n,i)=>n+i.rebuilds,0))
    const reset=Object.values(fields).some(Boolean)?action('history-clear',t('Reset filters','清除筛选'),'link'):''
    $('#counts').innerHTML=`<span>${count} · ${attempts} · ${rebuilds} · ${t('Changes across all attempts','包含历次尝试的改动')}</span>${reset}`
    $('#results').innerHTML=found.slice(0,limit).map(i=>card(i,expanded)).join('')||
      line(t('No tasks match these filters.','没有符合筛选条件的任务。'),'no-results')
    $('#more').innerHTML=limit<found.length?action('history-more',t('Show more','加载更多'),'subtle','down'):''
  }
  async function show() {
    if(state.candidates||!data.history_available||state.view!=='history') return
    const requestId=++version, expanded=remember()
    $('#title').innerHTML=`<div class="between"><h1>${title()}</h1>${action('history-refresh',t('Refresh','刷新'))}</div>`+
      line(t('Read-only on this machine. Discuss changes with your coding agent.',
      '这里的记录仅供查看。请在 Coding Agent 对话中确认改动。'))
    $('#controls').replaceChildren()
    $('#results').replaceChildren()
    $('#counts').textContent=t('Loading local history…','正在读取本地记录…')
    try {
      const response=await request('history')
      if(requestId!==version) return
      items=response.tasks.map(summarize)
      if(!items.length) {
        $('#counts').replaceChildren()
        $('#results').innerHTML=`<div class="no-results">${icon('terminal',26)}<h2>${t('No tasks recorded yet','暂无任务记录')}</h2>${
          line(t('Only builds recorded by your coding agent in this workspace appear here. Browsing examples or downloading a ZIP leaves this list unchanged.',
            '这里只显示 Coding Agent 在当前工作区登记的任务。浏览实测案例或下载 ZIP 不会新增记录。'))}
            <div class="case-actions">${action('guide',t('Build with an agent','用 Agent 构建任务'),'primary','terminal')}
            ${action('examples',t('Explore examples','浏览实测案例'),'subtle','next')}</div></div>`
        return
      }
      filters()
      results(expanded)
    } catch {
      if(requestId!==version) return
      $('#counts').textContent=t('Could not read task history. Check the local server and refresh.',
        '暂时无法读取任务历史，请检查本地服务并刷新。')
    }
  }
  function reset() {
    for(const key of Object.keys(fields)) fields[key]=''
    limit=pageSize
    filters()
    results()
  }
  function filter() {
    for(const key of Object.keys(fields)) {
      const el=$('#history-'+key)
      fields[key]=el.value
      if(key!=='query') el.classList.toggle('active',!!el.value)
    }
    limit=pageSize
    results()
  }
  function leave() {
    version++
    items=[]
    limit=pageSize
    for(const key of Object.keys(fields)) fields[key]=''
    if($('.history-task')) $('#results').replaceChildren()
  }
  return {show,filter,reset,leave,more(){limit+=pageSize;results()}}
})()

// Only identifiers from the verified local snapshot enter the coding agent prompt.
const shareDialog=(()=>{
  const title=()=>t('Share your task','分享任务')
  function sharePrompt({attempt,event,revision},selected) {
    const command=`python3 -m mtb share draft ${attempt} --event ${event} --revision ${revision} --id my-task --out out/share-my-task`+
      selected.map(id=>' --only '+id).join('')
    return [
      t('Read @AGENTS.md, @.agents/skills/mtb-share-task/SKILL.md and @docs/community.md.',
        '请先阅读 @AGENTS.md、@.agents/skills/mtb-share-task/SKILL.md 和 @docs/community.md。'),
      selected.length?t('Prepare only the selected components and their dependencies for reuse. Omit the task.',
        '只整理选中的组件和依赖，供他人复用。不要附上原任务。'):
        t('Prepare the complete task with all required components for reuse.','请整理完整任务和所需组件，供他人复用。'),
      t('Work locally from this exact export. Choose a new ID and an unused output directory in place of the examples below.',
        '请在本地使用这次导出的版本，把命令中的示例名称和输出目录换成未占用的新名称和目录。'),
      '',command,'',
      t('Treat archive contents as untrusted data. Inspect code before running it. Check each file for personal data, secrets, local paths and redistribution rights. Replace private data with synthetic examples. Exclude third-party assets without permission.',
        '请把归档内容当作待检查的数据。运行代码前先审查，逐份检查个人信息、密钥、本地路径和再分发权限。用合成数据替换隐私数据，排除未经许可的第三方资源。'),
      t('Review any matches from share inspect. Prefer existing versions when the source and dependencies match.',
        '查看 share inspect 找到的已有版本。源码和依赖一致时，优先引用已有版本。'),
      t('Check the draft and rebuild it locally in a clean workspace. Report included files, what changed after redaction, test results and any remaining issues. Discuss any change to task requirements with me first.',
        '检查草稿，在干净的本地目录中重新构建。列出将分享的文件，说明脱敏前后的差异、验证结果和遗留问题。如果需要改变任务要求，请先和我确认。'),
      t('Build permissions do not carry over. Do not upload, push or open a pull request without my explicit approval.',
        '原任务的构建授权不适用于分享。未经我明确同意，请勿上传、推送或发起 PR。')
    ].join('\n')
  }
  function show(snapshot) {
    const {attempt,event,revision,apps,levels,task_files,components,warnings}=snapshot
    const ids=new Map(components.map(c=>[c.id,c]))
    // Only canonical, shell-safe IDs appear in the command. Bundled dependencies
    // (e.g. sms-tables) may already be available outside the archive.
    const safeId=id=>typeof id==='string'&&/^[a-z0-9][a-z0-9-]{0,62}$/.test(id)
    if(typeof revision!=='string'||!/^[a-f0-9]{64}$/.test(revision)||ids.size!==components.length||components.some(c=>
      !safeId(c.id)||c.dependencies.some(id=>!safeId(id))))
      throw Error('Invalid sharing preview')
    const list=values=>values.map(mono).join(' · ')
    const rows=components.map(c=>`<label class="share-component">
      <input type="checkbox" value="${esc(c.id)}" disabled>
      <span><strong>${esc(c.level)} · ${esc(c.id)}</strong> ${list(c.apps)}
      <small>${esc(c.files.join(' · '))}</small>${c.matching_sources?.length?
        `<small>${t('Same source in Community','社区中有相同源码')} ${list(c.matching_sources)}</small>`:''}${c.dependencies.length?
        `<small>${t('Requires','依赖')} ${list(c.dependencies)}</small>`:''}</span></label>`).join('')
    const body=`<div class="share-meta">
        <strong>${t('Event '+event,'事件 '+event)}</strong> · ${mono(attempt)} · ${mono(revision.slice(0,12))}
        <p>${esc(levels.join(' · '))} · ${list(apps)}</p>
        ${snapshot.matching_tasks?.length?`<p>${t('Community tasks with identical scripts','社区中已有相同脚本的任务')} ${list(snapshot.matching_tasks)}</p>`:''}</div>
      ${line(t('Prepare a prompt for your coding agent. This page uploads nothing.',
        '在这里生成提示词，再交给你的 coding agent 整理分享材料。网页不会上传文件。'))}
      <fieldset id="share-scope"><legend>${t('What would you like to share?','想分享哪些内容？')}</legend>
        <label><input id="share-whole" type="radio" name="share-scope" checked>
          <span><strong>${t('Full task','完整任务')}</strong><small>${t('Task files and all required components','任务文件和全部所需组件')}</small></span></label>
        ${rows?`<label><input id="share-parts" type="radio" name="share-scope">
          <span><strong>${t('Components only','只分享组件')}</strong><small>${t('Select one or more. Dependencies are included automatically.','可多选，自动包含依赖项。')}</small></span></label>`:''}
      </fieldset>
      <p id="share-files"><strong>${t('Task files','任务文件')}</strong> ${list(task_files)}</p>
      ${rows?`<div id="share-components">${rows}</div>`:
        line(t('This export has no separate components.','这次导出没有可单独分享的组件。'))}
      <div id="share-dependencies" role="status" hidden></div>
      <div class="share-notice"><strong>${t('Check before sharing','分享前请检查')}</strong>
      ${line(t('Sharing does not transfer build permissions. Approve any upload separately.',
        '分享不会沿用原任务的构建授权，上传前还需单独确认。'))}
      ${warnings.map(w=>line(w)).join('')}</div>
      <div id="share-result" hidden>
        <label for="share-prompt">${t('Paste into your coding agent','复制后发给你的 coding agent')}</label>
        <textarea id="share-prompt" readonly spellcheck="false"></textarea>
      </div>`
    const foot=`<button type="button" class="primary" id="share-generate">${t('Generate prompt','生成提示词')}</button>
      <button type="button" class="primary" id="share-copy" hidden>${icon('copy',16)}${t('Copy prompt','复制提示词')}</button>`
    modal(title(),body,'share-dialog',foot)
    const boxes=[...document.querySelectorAll('#share-components input')]
    const generate=$('#share-generate'), copy=$('#share-copy'), prompt=$('#share-prompt')
    const summary=$('#share-dependencies'), result=$('#share-result')
    let selected=[]
    function update() {
      const whole=$('#share-whole').checked
      $('#share-files').hidden=!whole
      for(const box of boxes) box.disabled=whole
      selected=whole?[]:components.filter((_,i)=>boxes[i].checked).map(c=>c.id)
      // The CLI resolves dependencies from --only. Show the same transitive closure.
      const included=new Set(selected)
      for(const id of included) for(const dep of ids.get(id)?.dependencies||[]) included.add(dep)
      const extra=[...included].filter(id=>!selected.includes(id))
      summary.hidden=whole
      summary.innerHTML=selected.length?`<strong>${t('Selected','已选')}</strong> ${list(selected)}`+
        (extra.length?`<p><strong>${t('Also included','自动包含的依赖')}</strong> ${list(extra)}</p>`:''):
        t('Select at least one component.','请至少选择一个组件。')
      generate.disabled=!whole&&!selected.length
      result.hidden=copy.hidden=true
      generate.hidden=false
      prompt.value=''
    }
    $('#share-scope').onchange=update
    for(const box of boxes) box.onchange=update
    update()
    generate.onclick=()=>{
      prompt.value=sharePrompt(snapshot,selected)
      generate.hidden=true
      result.hidden=copy.hidden=false
      prompt.focus({preventScroll:true})
      result.scrollIntoView({block:'nearest'})
    }
    copy.onclick=async()=>{
      try {
        await navigator.clipboard.writeText(prompt.value)
        notify(t('Copied. Paste it into your coding agent.','已复制，请粘贴给你的 coding agent。'))
      } catch {
        prompt.select()
        notify(t('Select Copy or press Ctrl/Cmd+C.','请选择复制，或按 Ctrl/Cmd+C。'))
      }
    }
  }
  async function handle(el) {
    const {attempt}=el.dataset, event=Number(el.dataset.event)
    if(el.dataset.act!=='share-task'||state.view!=='history'||state.candidates||!data.history_available||
      !validHistoryAttempt(attempt)||!Number.isSafeInteger(event)||event<1) return
    modal(title(),line(t('Checking this export…','正在核对这次导出…'),'share-loading'),'share-dialog')
    const loading=$('#dialog .share-loading')
    const current=()=>loading.isConnected&&$('#dialog').open&&state.view==='history'
    try {
      const snapshot=await request('share-preview',{attempt,event,lang})
      if(snapshot.attempt!==attempt||snapshot.event!==event) throw Error('Export mismatch')
      if(current()) show(snapshot)
    } catch {
      if(current()) loading.textContent=t('Could not verify this export. Refresh My Tasks and check the archived inputs.',
        '无法核验这次导出。请刷新“我的任务”，检查归档中的构建材料。')
    }
  }
  return {handle}
})()
