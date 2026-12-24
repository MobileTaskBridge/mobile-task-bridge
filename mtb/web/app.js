'use strict'

const publicView=document.documentElement.hasAttribute('data-public')
let data, apps, all, examples, notice, pendingImport
const byId = key => apps.get(key)
const selected = () => state.ids.map(byId)
const token = new URLSearchParams(location.hash.slice(1)).get('review') || ''
const filters = () => ({query:'',source:'',appType:'',includeReference:false,taskTested:false,acquisition:'',language:'',category:'',observed:false,usedBy:'',distribution:'',read:''})
const state = {...filters(), ids:[], focus:'', task:'', locked:false, observe:{}, restore:{},
  example:'', parameter:'', instructionLang:'', mai:'', by:'app', view:'catalog', page:1, expanded:new Set(),
  sourceQuery:'', papersOnly:false, fixedId:'', extra:false, candidates:null, finished:false, offline:false, sending:false}
const badgeStage = a => `<span class="stage ${a.stage}"><i></i>${localName(stageNames,a.stage)}</span>`
const setupBadge = a => a.driver&&a.stage!=='verified'?
  `<span class="stage exportable"><i></i>${localName(setupLabels,'plan')}</span>`:badgeStage(a)
const sourceText = a => a.source==='Upstream' ? t('Upstream','原项目') :
  a.source==='Android system' ? t('Android system','Android 系统') :
  a.source==='Mobile Task Bridge' ? 'Mobile Task Bridge · '+t('Project apps','项目自建应用') : a.source
const versionLang = a => (a.languages.length?a.languages:['unknown']).map(k=>localName(languages,k)).join(' / ')
const versions = n => t(n+' version'+(n===1?'':'s'),n+' 个版本')
const appNumber = n => t(n+' app'+(n===1?'':'s'),n+' 个应用')
const line = (text,name='') => `<p class="${name}">${esc(text)}</p>`
const mono = text => `<code>${esc(text)}</code>`
const unique = words => [...new Set(words)].sort((a,b)=>a.localeCompare(b,'en'))
const checked = yes => yes?' checked':''
const disabled = yes => yes?' disabled':''
const picked = (a,b) => a===b?' selected':''
const iconBtn = (act, glyph, label, attrs='') => `<button type="button" class="icon" data-act="${act}" aria-label="${esc(label)}" title="${esc(label)}" ${attrs}>${icon(glyph,17)}</button>`
const link = (url,label,cls='') => url&&(/^https:\/\//.test(url)||(cls==='preview'&&url==='/preview/sms-tables/'))?
  `<a class="${cls}" href="${esc(publicView&&url.startsWith('/')?'.'+url:url)}" rel="noopener noreferrer" target="_blank">${esc(label)} ${icon('link',14)}</a>`:''
const idAttr = a => `data-id="${esc(a.id)}"`
const noData = a => !a.driver
const access = a => ['standard','reference'].includes(acquisition(a))?'':localName(acquisitionLabels,acquisition(a))
const pinnedScreenshot = a => a.screenshot && a.screenshot!==a.changed_screenshot
const entryLink = a => (pinnedScreenshot(a) && a.screenshot) || a.preview || a.local_preview?.[1] || a.evidence
const preview = a => link(entryLink(a),localName(linkKinds,pinnedScreenshot(a)?'screenshot':a.preview_type),'preview')
const countUsable = records => records.filter(a=>a.driver).length
const recipeText = (e,key) => e[key + (lang==='en'?'_en':'')]
const activeExample = () => examples?.[state.example]
const maiKey = () => state.ids.find(k=>data.mai[k])
const allRecommended = () => data.initial.apps || []

function notify(message) {
  clearTimeout(notice)
  const toast = $('#toast')
  toast.textContent=message
  toast.hidden=false
  if($('#dialog').open) $('#dialog').append(toast)
  else document.body.append(toast)
  notice=setTimeout(()=>{toast.hidden=true},3700)
}
function undoClear(previous) {
  notify(t('Selection cleared.','已清空选择。'))
  const undo=document.createElement('button')
  undo.dataset.act='undo'
  undo.textContent=t('Undo','撤销')
  undo.undoSelection=previous
  $('#toast').append(undo)
}
function clearDialog() {
  if ($('#dialog').contains($('#toast'))) document.body.append($('#toast'))
  $('#dialog').close()
}
function modal(title,body,kind='note',foot='') {
  $('#toast').hidden=true
  const dlg=$('#dialog')
  if (dlg.contains($('#toast'))) document.body.append($('#toast'))
  dlg.className=kind
  dlg.innerHTML=`<div class="dialog-head"><h2 id="dialog-title">${esc(title)}</h2>${iconBtn('close','close',t('Close','关闭'))}</div>
    <div class="dialog-content">${body}</div>${foot?`<div class="dialog-foot">${foot}</div>`:''}`
  if(!dlg.open) dlg.showModal()
  dlg.scrollTop=0
}
function connection(failed) {
  if(publicView) return
  state.offline=failed
  const banner=$('#connection')
  banner.hidden=!failed
  if (failed) {
    const cmd='python3 -m mtb browse --no-open --port '+location.port
    banner.innerHTML=`<div class="frame"><span>${token?t('The private review ended. Ask your agent for a fresh review link.','这次确认已结束，请让 Agent 重新生成链接。'):
      (t('The local server is offline. Keep this tab open and restart it with ','本地服务已停止。请保持此页打开，在项目目录中重新运行 ')+mono(cmd))}</span><button data-act="reconnect">${t('Reconnect','重新连接')}</button></div>`
  }
  if($('#online')) $('#online').textContent=failed?t('Offline','离线'):t('Local','本地')
}
async function request(route, payload, binary=false) {
  if(publicView) {
    if(route!=='catalog'||payload!==undefined) throw new Error(t('Run this action locally.','请在本地执行此操作。'))
    try {
      const response=await fetch('./catalog.json',{credentials:'omit',signal:AbortSignal.timeout(18000)})
      if(!response.ok) throw new Error()
      return await response.json()
    } catch {
      throw new Error(t('Could not load the published catalog. Reload the page or check the static files.',
        '公开目录加载失败，请刷新页面或检查站点文件。'))
    }
  }
  const headers={'X-MTB':'1'}
  if (token) headers['X-MTB-Review']=token
  if (payload!==undefined) headers['Content-Type']='application/json'
  let res
  try {
    res=await fetch('/api/'+route,{method:payload===undefined?'GET':'POST',headers,
      body:payload===undefined?undefined:JSON.stringify(payload),cache:'no-store',signal:AbortSignal.timeout(18000)})
  } catch {
    connection(true)
    throw new Error(t('No local service. Your open catalog and selection are still available.','与本地服务的连接已断开。你仍可浏览已加载的目录，之前的选择也会保留。'))
  }
  if(!res.ok) {
    if(token&&res.status===403) connection(true)
    throw new Error((await res.json().catch(()=>({}))).error || t('Local request failed','本地请求失败'))
  }
  connection(false)
  if(binary) {
    const mime=route==='setup'?'application/octet-stream':'application/zip'
    if(res.headers.get('Content-Type')!==mime) throw new Error(t('Unexpected download type','下载文件类型异常'))
    return res.blob()
  }
  return res.json()
}
function save(name,blob) {
  const url=URL.createObjectURL(blob)
  const a=document.createElement('a')
  a.href=url; a.download=name
  document.body.append(a); a.click(); a.remove()
  setTimeout(()=>URL.revokeObjectURL(url),5000)
}
function serialize(review=false) {
  const body={apps:state.ids.slice(),focus:state.focus,
    fingerprints:Object.fromEntries(selected().map(a=>[a.id,a.fingerprint]))}
  for(const field of ['observe','restore']) {
    const entries=Object.entries(state[field]).filter(([k,v])=>state.ids.includes(k)&&(!Array.isArray(v)||v.length))
    if(entries.length) body[field]=Object.fromEntries(entries)
  }
  if(review) return body
  body.schema=1;body.locked=state.locked
  if(state.example) {
    body.example=state.example
    if(state.instructionLang) body.instruction_lang=state.instructionLang
    if(state.parameter.trim()) body.parameter=state.parameter.trim()
  } else if(state.mai) body.mai_task=state.mai
  else body.task=state.task
  return body
}
function loadSelection(plan) {
  state.ids=[...plan.apps]
  state.focus=plan.focus||state.ids[0]||''
  state.example=plan.example||''
  state.parameter=plan.parameter||''
  state.instructionLang=plan.instruction_lang||''
  state.mai=plan.mai_task||''
  state.task=plan.task||''
  state.locked=!!plan.locked
  for(const key of ['observe','restore']) state[key]=structuredClone(plan[key]||{})
}
function dropRule() {
  state.example='';state.parameter='';state.mai='';state.instructionLang=''
}
function toggle(id) {
  const index=state.ids.indexOf(id)
  if(!apps.has(id) || (state.candidates&&!state.candidates.has(id))) return
  if(index!==-1) {
    state.ids.splice(index,1)
    for(const key of ['observe','restore']) delete state[key][id]
    if(state.focus===id) state.focus=state.ids[0]||''
    if(activeExample()?.apps.includes(id) || (state.mai&&data.mai[id])) dropRule()
  } else {
    if(state.mai && data.mai[id]) dropRule()
    state.ids.push(id)
    state.focus ||= id
  }
  update()
}
function header() {
  const current=state.view==='mai'?'sources':state.view
  const page=(name,label)=>`<button type="button" data-act="${name}"${name===current?' class="current" aria-current="page"':''}>${label}</button>`
  const nav=state.candidates?'':`<nav aria-label="${t('Main navigation','主导航')}">
    ${page('overview',t('Overview','项目介绍'))}
    ${page('examples',t('Examples','实测案例'))}
    ${page('catalog',t('App Catalog','应用目录'))}
    ${page('sources',t('Sources','来源库'))}
    ${data.community?page('community',t('Community','社区')):''}
    ${data.history_available?page('history',t('My Tasks','我的任务')):''}
  </nav>`
  const brand='<img src="./logo.svg" width="38" height="38" alt="">Mobile Task Bridge'
  $('#top').innerHTML=`<div class="frame mast">
    ${state.candidates?`<div class="brand">${brand}</div>`:`<button type="button" class="brand" data-act="overview">${brand}</button>`}
    ${nav}<div class="utilities">${publicView?
      (data.repository?link(data.repository,'GitHub','repo-link'):`<span class="online">${t('Preview','预览')}</span>`):
      `<span class="online" id="online">${state.offline?t('Offline','离线'):t('Local','本地')}</span>`}
    <button id="locale" data-act="locale" lang="${t('zh','en')}">${t('中文','English')}</button>
    </div></div>`
  $('.skip').textContent=t('Skip to content','跳到正文')
  $('#workbench').setAttribute('aria-label',t('Selected apps','已选应用'))
  $('#footer').innerHTML=`<span>Mobile Task Bridge · v${esc(data.version)}</span><span>${publicView?t('Read-only preview · Build and export locally','只读预览 · 在本地构建和导出任务'):t('Local workspace · No model credentials required','本地工作区 · 无需配置模型 API 密钥')}</span>`
  document.documentElement.lang=t('en','zh-CN')
  document.title=(state.candidates?t('Review apps','确认应用'):state.view==='community'?t('Community','社区'):state.view==='history'?t('My Tasks','我的任务'):state.view==='overview'?t('Overview','项目介绍'):state.view==='examples'?t('Examples','实测案例'):['sources','mai'].includes(state.view)?t('Sources','来源库'):t('App catalog','应用目录'))+' · Mobile Task Bridge'
}
function options(items,current) {
  return items.map(([key,label])=>`<option value="${esc(key)}"${picked(key,current)}>${esc(label)}</option>`).join('')
}
function filterMenu(name,label,items) {
  return `<select id="${name}" data-filter="${name}" aria-label="${esc(label)}" class="${state[name]?'active':''}">${options([['',label],...items],state[name])}</select>`
}
const pairs = (table) => Object.keys(table).map(k=>[k,localName(table,k)])
const alphabetical = items => items.map(x=>[x,x])
function baseRows() {return state.candidates?all.filter(a=>state.candidates.has(a.id)):all}
// A pair of illustrations links the catalog to the project pages without external artwork.
function libraryHeading(title,summary,publications=false) {
  const book=`<g transform="translate(92 9) rotate(-10 25 30)">
    <rect x="7" y="4" width="42" height="55" rx="5" fill="#b1d7c7" stroke="#388376"/>
    <rect width="42" height="55" rx="5" fill="#fffefa" stroke="#388376"/>
    <path d="M9 12h16m-16 5h24m-24 8h24m-24 5h19" stroke="#388376" stroke-width="2"/>
    <path d="M10 45l5-6 6 3 7-8" stroke="#ce8c32" stroke-width="2"/>
  </g>`
  const phone=`<g transform="translate(130 3) rotate(9 21 36)">
    <rect x="3" y="3" width="40" height="72" rx="9" fill="#b1d7c7" stroke="#388376"/>
    <rect width="40" height="72" rx="9" fill="#fffefa" stroke="#388376" stroke-width="1.6"/>
    <path stroke="#388376" stroke-width="2" d="M17 6h6m-8 60h10"/>
    <rect x="7" y="14" width="26" height="26" rx="5" fill="#f3bc61"/>
    <path d="M8 50h24m-24 5h16" stroke="#81baaa" stroke-width="2"/>
  </g>`
  const wave=[0,4,8,12,16,20].map(y=>`<path transform="translate(0 ${y})" stroke="${y<16?'#91c6b5':'#edbb73'}" d="M8 51C72 49 60 2 127 26S198 56 238 22"/>`).join('')
  return `<div class="library-heading"><div><h1>${title}</h1>${summary}</div>
    <svg viewBox="0 0 248 86" aria-hidden="true" fill="none" stroke-linecap="round" stroke-linejoin="round">
      ${wave}${publications?book:phone}
      <g transform="translate(${publications?'146 34':'80 20'}) rotate(${publications?'9':'-9'} 19 19)">
        <rect width="38" height="38" rx="10" fill="#116959"/>
        <path d="${publications?'M14 12l-7 7 7 7m10-14 7 7-7 7m-3-16-4 18':'M10 10h7v7h-7zM10 22h7v7h-7zM22 22h7v7h-7zM22 13h7m-3.5-3.5v7'}" stroke="white" stroke-width="2"/>
      </g>
      <path stroke="#d8952e" stroke-width="2" d="M39 12v8m-4-4h8m155 47v10m-5-5h10"/>
    </svg></div>`
}

function controls() {
  const rows=baseRows()
  const task=state.candidates?`<div class="task-line">${line(data.initial.task)}<small>${t('Review the proposed versions, then send your selection back to the running agent.','请核对候选版本，再将选好的版本发给 Agent。')}</small></div>`:''
  const meta=state.candidates?'':`<p class="catalog-stats"><span>${appNumber(data.groups.length)}</span><span>${versions(all.length)}</span><span>${t(countUsable(all)+' exportable',countUsable(all)+' 个可导出')}</span></p>`
  $('#title').innerHTML=state.candidates?`<h1>${t('Review app versions','确认应用版本')}</h1>${task}`:
    libraryHeading(t('App catalog','应用目录'),meta)
  if(state.candidates && rows.length<=12) {
    $('#controls').innerHTML=''
    return
  }
  const sources=unique(rows.map(a=>a.source))
  const used=unique(rows.flatMap(a=>a.used_by||[]))
  const sourceOptions=alphabetical(sources).map(([k,v])=>[k,sourceText({source:v})])
  const methods=pairs(drivers).filter(([k])=>rows.some(a=>installMethod(a)===k))
  const visible=state.includeReference||state.candidates?rows:rows.filter(a=>a.driver)
  const acquisitionChoices=pairs(acquisitionLabels).filter(([id])=>id!=='reference'&&rows.some(r=>acquisition(r)===id))
  const extra=state.observed||state.usedBy||state.distribution||state.category||state.read||state.taskTested
  $('#controls').innerHTML=`<div class="view-line">
   <div class="tabs" role="group" aria-label="${t('App type','应用类型')}">${[['',t('All','全部')],...pairs(types)].map(([key,title])=>
    `<button data-type="${key}" aria-pressed="${state.appType===key}">${title} <span>${key?visible.filter(a=>a.app_type===key).length:visible.length}</span></button>`).join('')}</div></div>
   <div class="filter-box">
    <div class="search">${icon('search',21)}<input id="query" type="search" autocomplete="off" spellcheck="false" maxlength="180" value="${esc(state.query)}"
      placeholder="${t('Search by app, source or ID','按应用名、来源或 ID 搜索')}" aria-label="${t('Search apps','搜索应用')}"><kbd>/</kbd></div>
    <div class="filters">${filterMenu('source',t('All sources','全部来源'),sourceOptions)}
      ${filterMenu('language',t('App language','应用语言'),pairs(languages))}
      ${filterMenu('acquisition',t('Resource type','资源类型'),acquisitionChoices)}
      <button class="subtle ${extra?'active':''}" data-act="extra" aria-expanded="${state.extra}">${icon('sliders')}${t('Filters','更多筛选')}${icon(state.extra?'up':'down',13)}</button></div>
    ${state.extra?`<div class="filters extended">
      ${filterMenu('category',t('All categories','全部类别'),pairs(categoryNames))}
      ${filterMenu('usedBy',t('Used by','复用项目'),alphabetical(used))}
      ${filterMenu('distribution',t('APK provider','APK 提供方'),alphabetical(unique(rows.map(a=>a.distribution).filter(Boolean))))}
      ${filterMenu('read',t('Install method','安装方式'),methods)}
      <label class="choice"><input id="taskTested" type="checkbox" data-filter="taskTested"${checked(state.taskTested)}>${t('Has a tested task','已有任务实测记录')}</label>
      <label class="choice"><input id="observed" type="checkbox" data-filter="observed"${checked(state.observed)}>${t('Observed language only','只看已通过界面确认的语言')}</label>
      <p>${t('App languages come from screens, source files or regional labels. “Observed” keeps only Android, web and screenshot evidence.','勾选后，只显示在 Android 界面、网页或截图中看到的语言，排除仅凭源码或地区标签推断的结果。')}</p>
     </div>`:''}
   </div>`
}
function addButton(a,full=false) {
  if(publicView) return full?'':iconBtn('copy','copy',t('Copy app ID','复制应用 ID'),`data-text="${esc(a.id)}"`)
  const on=state.ids.includes(a.id)
  const label=on?t('Remove','移除'):a.driver||state.candidates?t('Add','选择'):t('Save','暂存')
  const hint=label+' · '+appName(a)+' · '+sourceText(a)
  return `<button class="add ${on?'on':''} ${full?'wide':''}" data-act="pick" ${idAttr(a)} aria-pressed="${on}" aria-label="${esc(hint)}" title="${esc(hint)}">
    ${icon(on?'check':a.driver||state.candidates?'plus':'bookmark',16)}<span>${on?t('Added','已选'):label}</span></button>`
}
function versionRow(a,bySource=false) {
  const name=bySource?appName(a):sourceText(a)
  const tip=bySource?a.name:a.id
  const note=access(a)
  const rec=state.candidates&&allRecommended().includes(a.id)
  const reason=data.notes?.[a.id]
  const mark=bySource?badge(a.name,29):sourceIcon(a)
  const flags=[rec?t('Recommended','推荐'):'',note,a.role==='integrated'?t('Reused','复用'):a.role==='simulated_system'?t('System','系统'):''].filter(Boolean)
  return `<div class="version ${state.ids.includes(a.id)?'selected':''}" data-row="${esc(a.id)}">
     <div class="version-title">${mark}<button class="open-version" data-act="details" ${idAttr(a)} aria-label="${esc(t('Details for ','详情 ')+appName(a)+' · '+sourceText(a))}" title="${esc(tip)}">
        <span><strong>${esc(name)} ${icon('next',12)}</strong>${flags.length?`<small>${esc(flags.join(' · '))}</small>`:''}</span></button></div>
     <span class="app-lang" title="${localName(bases,a.language_basis)}">${esc(versionLang(a))}${['source','tag'].includes(a.language_basis)?' *':''}</span>
     ${setupBadge(a)}
     ${preview(a)}
     ${addButton(a)}
     ${reason?`<div class="reason"><b>${t('Agent note','Agent 说明')}</b>${esc(reason)}</div>`:''}
    </div>`
}
function card(group,bySource) {
  const rows=group.ids.map(byId)
  const first=rows[0]
  const name=bySource?sourceText(first):appName(first)
  const secondary=bySource?null:(name===first.name?first.english_name:first.name)
  const code=(bySource?'source.':'app.')+group.name
  const collapsed=rows.length>4&&!state.expanded.has(code)&&!state.candidates&&!state.query&&!state.source
  const lead=bySource?sourceIcon(first):badge(first.name,42)
  const typeSet=[...new Set(rows.map(a=>localName(types,a.app_type)))]
  if(state.candidates) rows.sort((a,b)=>[...state.candidates].indexOf(a.id)-[...state.candidates].indexOf(b.id))
  const brief=bySource?t(countUsable(rows)+' exportable',countUsable(rows)+' 个可导出'):
      localName(categoryNames,first.category)+' · '+typeSet.join(' / ')
  return `<article class="card"><div class="group-title">${lead}<div>
     <h2>${esc(name)}${secondary&&name!==secondary?` <small>${esc(secondary)}</small>`:''}</h2><div>${esc(brief)}</div></div>
     <span class="total">${versions(rows.length)}</span></div>
     ${bySource?sourceLinks(first.source):''}
     <div class="version-list">${(collapsed?rows.slice(0,3):rows).map(a=>versionRow(a,bySource)).join('')}</div>
     ${collapsed?`<button class="expand" data-expand="${esc(code)}">${t('Show all '+rows.length+' versions','展开全部 '+rows.length+' 个版本')} ${icon('down',15)}</button>`:''}</article>`
}
function results() {
  const include=state.candidates||state.includeReference
  const found=catalogSearch(state.query,state.source,include?'':'plan',false,state.appType,state).groups
  const total=found.reduce((n,g)=>n+g.ids.length,0)
  const bySource=state.by==='source'
  const groups=bySource?[]:found
  if(bySource) {
    const table=new Map()
    for(const g of found) for(const key of g.ids) {
      const name=byId(key).source
      if(!table.has(name)) table.set(name,[])
      table.get(name).push(key)
    }
    for (const [name,ids] of table) groups.push({name,ids})
    groups.sort((a,b)=>b.ids.length-a.ids.length || a.name.localeCompare(b.name,'en'))
  }
  if(state.candidates && !state.query) {
    const order=[...state.candidates]
    groups.sort((a,b)=>Math.min(...a.ids.map(k=>order.indexOf(k)))-Math.min(...b.ids.map(k=>order.indexOf(k))))
  }
  const hasFilter=Object.keys(filters()).some(key=>key!=='includeReference'&&state[key])
  const references=state.candidates?'':`<label class="choice references"><input id="includeReference" type="checkbox" data-filter="includeReference"${checked(state.includeReference)}>${t('Include reference-only apps','包含仅收录应用')}</label>`
  const summary=bySource?t(groups.length+' sources',groups.length+' 个来源'):appNumber(found.length)
  $('#counts').innerHTML=`<div class="count-line"><span>${t('Showing ','显示 ')}${summary} · ${versions(total)}</span>${references}
    ${hasFilter?`<button class="link" data-act="clear">${t('Clear filters','清除筛选')}</button>`:''}</div>
    <div class="pill"${state.candidates&&state.candidates.size<=12?' hidden':''} aria-label="${t('Group by','分组方式')}">
      <button data-by="app" aria-pressed="${!bySource}">${icon('grid',14)}${t('By app','按应用')}</button>
      <button data-by="source" aria-pressed="${bySource}">${icon('layers',15)}${t('By source','按来源')}</button>
    </div>`
  const limit=state.page*12
  $('#results').innerHTML=groups.length?groups.slice(0,limit).map(g=>card(g,bySource)).join(''):
    `<div class="no-results">${icon('search',25)}<h2>${t('No matching versions','没有匹配的版本')}</h2>${line(include?t('Try a shorter app name or remove a filter.','请尝试更短的应用名或减少筛选条件。'):t('Try including reference-only apps or removing a filter.','请勾选「包含仅收录应用」或减少筛选条件。'))}<button data-act="clear">${t('Reset filters','清除筛选')}</button></div>`
  $('#more').innerHTML=(groups.length>limit?`<button class="subtle" data-act="more">${t('Show more','加载更多')} ${icon('down')}</button>`:'')+
    (found.some(g=>g.ids.some(k=>['tag','source'].includes(byId(k).language_basis)))?
    line(t('* Language inferred from source strings or a regional label.','* 根据源码中的文字或地区标签推断，尚未在界面上确认。')):'')
}

function action(act,label,style='subtle',glyph='',attrs='') {
  return `<button type="button" data-act="${act}" class="${style}" ${attrs}>${glyph?icon(glyph,16):''}${esc(label)}</button>`
}
function isConflicting(rows) {
  const pkgs=rows.filter(a=>a.package).map(a=>a.package)
  return new Set(pkgs).size!==pkgs.length
}
function requiredSetup(a) {
  if((state.example==='day-brief'&&a.id==='digiworld/email')||
     (['music-handoff','create-playlist','music-mirror'].includes(state.example)&&a.id==='digiworld/music')) {
    return t('Preset session required','须恢复预置会话')
  }
  return ''
}
function hasSettings(a) {
  return a.driver==='digiworld'&&!requiredSetup(a)
}
function restoreSession(key) {
  return state.restore[key]??(key==='digiworld/music')
}
function chosenRow(a) {
  const hints=[access(a)]
  if(!a.driver) hints.push(localName(stageNames,a.stage))
  const required=requiredSetup(a)
  if(required) hints.push(required)
  else if(a.driver==='digiworld') hints.push(restoreSession(a.id)?t('Preset session','预置会话'):t('Guest','访客'))
  return `<div class="chosen-row">
    <button data-act="details" ${idAttr(a)}>${badge(a.name,30)}<span><strong>${esc(appName(a))}</strong>
    <small>${esc([sourceText(a),...hints].filter(Boolean).join(' · '))}</small></span></button>
    ${hasSettings(a)?iconBtn('settings','sliders',t('Startup settings for ','启动设置 · ')+appName(a),idAttr(a)):''}
    ${draftKey()!=='setup'?'':iconBtn('pick','close',t('Remove ','移除 ')+appName(a),idAttr(a))}</div>`
}
function exampleValue(e,key,language=lang) {
  return e[key+(language==='en'?'_en':'')].replaceAll('{value}',()=>state.parameter.trim() || e.parameter?.default || '')
}
function ruleDetails() {
  const e=activeExample()
  if(e) {
    const instruction=state.instructionLang||'zh'
    const parameter=e.parameter&&t(e.parameter.name_en||(state.example==='bill-search'?'Search term':'Playlist name'),e.parameter.name)
    return `<div class="rule">
      <h3>${esc(recipeText(e,'title'))}</h3>
      ${e.parameter?`<label class="field">${esc(parameter)}<input id="parameter" type="text" maxlength="80" value="${esc(state.parameter)}" placeholder="${esc(e.parameter.default)}"></label>`:''}
      <label class="field">${t('Task language','任务指令语言')}<select id="instruction-lang">${options([['en','English'],['zh','中文']],instruction)}</select></label>
      <p id="instruction" lang="${instruction}">${esc(exampleValue(e,'task',instruction))}</p>
      <details open><summary>${t('What passes','判分条件')}</summary><p id="criterion">${esc(exampleValue(e,'criterion'))}</p></details>
      ${e.apps.length<state.ids.length?line(t('Extra apps are installed but have no checks in this example.','额外选择的应用也会安装，但不参与这道示例任务的判分。'),'warning'):''}
      </div>`
  }
  if(state.task) return `<div class="rule"><h3>${t('Agent task','Agent 任务')}</h3>${line(state.task)}</div>`
  const key=maiKey()
  if(!key||state.ids.filter(k=>data.mai[k]).length!==1) return ''
  const flags=data.mai[key][state.mai]||[]
  const replayed=(data.tested_mai||[]).filter(item=>item.app===key)
  const match=replayed.find(item=>item.id===state.mai)
  const choices=Object.keys(data.mai[key]).map(id=>[id,id+(replayed.some(item=>item.id===id)?t(' · Replayed here',' · 本项目已回放'):'')])
  return `<div class="rule"><label class="field">${t('Original task ID','原题编号')}
    <select id="mai-task">${options([['',t('Choose a task ID','请选择题号')],...choices],state.mai)}</select></label>
    ${state.mai?`<p id="mai-verification" class="${match?'notice':'unverified'}">${match?
      t('Replayed here','本项目已回放')+' · '+esc(t(...match.title)):t('No local replay recorded for this task ID.','我们还没有回放过这道原题。')}</p>`+
    (match?line(t(...match.summary)):'')+
    (flags.includes('answer')?line(t('Requires a final answer.','需要提交最终答案。')):'')+
    (flags.includes('events')?line(t('Checks the accepted event log.','判分时会检查应用实际受理的操作记录。')):''):''}</div>`
}
function selection() {
  const rows=selected()
  const n=rows.length
  const review=!!state.candidates
  const reference=rows.some(noData)
  const conflict=isConflicting(rows)
  const title=review?t('Proposed selection','待确认的选择'):t('App setup','应用初始化')
  const help=reference?t('Reference versions can be saved. Remove them before downloading setup.py.','标为「仅收录」的版本可以暂存，但没有安装方案。请先移除这些版本，再下载 setup.py。'):
    t('Installs and initializes the selected apps. No evaluator is included.','只安装并初始化所选应用，不含判分器。')
  const warning=conflict?line(t('Two versions use the same Android package. Keep one.','两个版本使用相同的 Android 包名。请保留一个。'),'warning'):''
  const start=n>1?`<label class="field">${t('Start in','起始应用')}<select id="focus">${options(rows.map(a=>[a.id,appName(a)+' · '+sourceText(a)]),state.focus)}</select></label>`:''
  const normal=`<div class="actions">${line(help,reference?'warning':'')}
    ${setupNotes(rows).map(note=>line(note,'resource-note')).join('')}
    ${action('setup',t('Download setup.py','下载 setup.py'),'primary stretch','download',disabled(reference||conflict||state.sending))}
    ${action('save',t('Save selection JSON','保存选择 JSON'),'subtle stretch','file',disabled(conflict||state.sending))}
    <label class="choice"><input id="locked" type="checkbox"${checked(state.locked)}>${t('Require these versions by default in prompts','生成提示词时默认要求使用这些版本')}</label></div>`
  const confirm=`<div class="actions">
    ${n&&new Set(rows.map(a=>a.name)).size<n?line(t('You chose several versions of one app. Remove any you do not want to keep.','你选了同一应用的多个版本。若只想换个版本，请移除原来的版本。'),'notice'):''}
    ${reference?line(t('Your agent will receive a reference version with no Android setup.','发给 Agent 的版本中，有些还没有 Android 安装方案。'),'warning'):''}
    ${action('confirm',t('Send to agent','确认并交回 Agent'),'primary stretch','check',disabled(!n||conflict||state.sending))}
    ${action('cancel',t('Cancel review','取消确认'),'subtle stretch','',disabled(state.sending))}</div>`
  $('#selection').innerHTML=`<div class="between selection-title"><h2>${icon('layers',20)}${title} <span>${n}</span></h2>
    ${n?action('empty',t('Clear','清空'),'link'):''}</div>
    ${n?`<div class="chosen">${rows.map(chosenRow).join('')}</div><div class="setup">${start}${!review&&state.task?ruleDetails():''}${warning}</div>`:
     `<div class="empty">${illustration}<h3>${t('Choose an app version','选择应用版本')}</h3>
      ${line(review?t('Pick the versions you want the agent to use.','选择希望 Agent 使用的版本。'):
      t('Add versions here to download setup.py for your Android device.','从目录中添加应用，再下载 setup.py，在 Android 设备上安装和初始化所选应用。'))}</div>`}
    ${review?confirm:n?normal:''}
    ${review?'':action('import',t('Open selection JSON','打开选择 JSON'),'import stretch','upload')}`
  $('#helper').innerHTML=review?line(t('Your selection returns once through this local session. No apps will be installed.','本次会话只能提交一次选择。提交后不会安装应用。')):''
  $('#quick').hidden=false
  $('#quick').innerHTML=`<button class="primary" data-act="jump">${icon('layers')}${title} · ${n} ${icon('down')}</button>
    ${action('back',t('Top','顶部'),'subtle','up')}`
}
function examplesView() {
  $('#controls').replaceChildren()
  $('#results').replaceChildren()
  $('#editor').innerHTML=caseGallery.render(publicView?[]:gallery())||publicView?'':taskEditor()
}
function focusExample() {
  const editor=$('#editor')
  editor.setAttribute('tabindex','-1')
  editor.focus({preventScroll:true})
  editor.scrollIntoView({block:'nearest'})
}
function chooseVariant(value) {
  if(value.startsWith('example/')) {
    const key=value.slice('example/'.length)
    if(state.example!==key) {
      const item=examples[key]
      replaceSelection({apps:item.apps,example:key,parameter:item.parameter?.default||'',instruction_lang:lang})
      return
    }
    state.fixedId=''
  } else state.fixedId=value
  examplesView()
  $('#setup-variant')?.focus({preventScroll:true})
}
function update() {
  if($('#toast [data-act=undo]')) $('#toast').hidden=true
  $('#library').className=state.view+(state.candidates?' reviewing':'')
  const isCatalog=state.view==='catalog'
  $('#board').classList.toggle('wide',!isCatalog||publicView)
  $('#workbench').hidden=$('#quick').hidden=!isCatalog||publicView
  for(const key of ['#controls','#editor','#counts','#more','#selection','#quick']) $(key).replaceChildren()
  $('#cases').hidden=true
  $('#cases').replaceChildren()
  taskStart()
  const intro=$('#overview')
  intro.hidden=state.view!=='overview'
  $('#board').hidden=!intro.hidden
  if(!publicView&&state.view!=='history') taskHistory.leave()
  if(!intro.hidden) {
    renderOverview(intro,lang==='zh',true,publicView)
    return
  }
  intro.replaceChildren()
  if(isCatalog) {controls();results();if(!publicView) selection()}
  else if(state.view==='sources') sourcesView()
  else if(state.view==='community') communityView.show()
  else if(state.view==='history') taskHistory.show()
  else if(state.view==='mai') originalsView()
  else examplesView()
}
function full() {header();update()}

function details(key) {
  const a=byId(key)
  const links=[preview(a)]
  const seen=new Set([entryLink(a)])
  function add(url,label) {
    if(!url||seen.has(url)) return
    seen.add(url)
    links.push(link(url,label))
  }
  add(a.preview,localName(linkKinds,a.preview_type))
  for(const [name,url] of Object.entries(a.extra_previews||{})) {
    const kind=url===a.changed_screenshot?t('screenshot · updated upstream','截图 · 上游已更新'):t('screenshot','截图')
    add(url,name+' '+kind)
  }
  add(a.upstream_url,t('Upstream project','原项目'))
  add(a.distribution_url,t('APK provider','APK 提供方'))
  // Bundled apps link to their tested case below, without an external citation.
  if(a.acquisition!=='bundled') add(a.evidence,t('Source evidence','来源依据'))
  add(a.license_url,a.license||t('License','许可说明'))
  add(a.anyapp_evidence,'AnyAppBench')
  add(a.family_evidence,'PhoneBench')
  add(a.androidworld_evidence,'AndroidWorld')
  const meta=[]
  function row(k,v) {
    if(v) meta.push(`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`)
  }
  row(t('Source','来源'),sourceText(a))
  row(t('App type','应用类型'),localName(roleLabels,a.role))
  row(t('Language','语言'),versionLang(a)+' · '+localName(bases,a.language_basis))
  row(t('Used by','复用项目'),a.used_by?.join(', '))
  row(t('Resources','资源获取'),localName(acquisitionLabels,acquisition(a)))
  row(t('Install method','安装方式'),a.driver?localName(drivers,installMethod(a)):t('No Android plan','暂无 Android 方案'))
  row(t('Package','包名'),a.package||a.declared_package)
  row(t('Pinned release','固定版本'),a.version)
  row(t('Android','Android'),[a.min_sdk?'API '+a.min_sdk+'+':'',...(a.abis||[]),...(a.alternate_abis||[])].join(' · '))
  row(t('APK provider','APK 提供方'),a.distribution)
  row(t('First screen','初始界面'),a.first_screen?.[lang])
  row(t('Android prompt','系统弹窗'),a.system_prompt&&localName(promptNames,a.system_prompt))
  if(!state.candidates) row(t('Task files','任务示例'),a.example_path)
  const tested=a.stage==='verified'&&(lang==='en'?testedTask[a.id]:a.verified)
  const other=(a.other_plans||[]).filter(id=>!state.candidates||state.candidates.has(id)).map(byId)
  const tasks=data.mai[key]?Object.keys(data.mai[key]).length:0
  const notes=[...setupNotes([a]),...versionNotes(a)]
  const content=`<div class="app-lead">${badge(a.name,40)}<div><strong>${esc(sourceText(a))}</strong>
    <div>${mono(a.id)}${iconBtn('copy','copy',t('Copy ID','复制 ID'),`data-text="${esc(key)}"`)}</div></div>${badgeStage(a)}</div>
   <div class="links">${links.join('')}</div>
   ${sourceLinks(a.source,seen)}
   ${line(a.missing_input?.[lang]||localName(stageHelp,a.stage))}
   ${other.length?`<h3>${t('Other versions with setup plans','可导出的同名版本')}</h3>
     ${line(t('Compare their functions and data before switching.','更换前请核实功能和数据是否符合要求。'))}
     <div class="links other-plans">${other.map(v=>action('details',[sourceText(v),access(v)].filter(Boolean).join(' · '),'link','next',idAttr(v))).join('')}</div>`:''}
   ${tested?line(tested,'notice'):''}
   ${publicView?data.cases.filter(c=>c.apps.includes(key)).map(c=>
     action('case',t(...c.title),'link','next',`data-case="${esc(c.id)}"`)).join(''):sampleLinks(key)}
   <dl>${meta.join('')}</dl>
   ${a.driver?`<details class="evidence"><summary>${t('Grading capabilities','判分能力')}</summary>
     ${line(localName(readMethods,a.driver))}
   </details>`:''}
   ${tasks&&!state.candidates&&state.view!=='mai'?action('originals',t('Browse '+tasks+' original tasks','浏览 '+tasks+' 道原题'),'link','next',idAttr(a)):''}
   ${notes.length?`<div class="warning">${notes.map(n=>line(n)).join('')}</div>`:''}`
  const configure=state.ids.includes(key)&&hasSettings(a)?action('settings',t('Startup settings','启动设置'),'subtle','sliders',idAttr(a)):''
  modal(appName(a),content,'detail',configure+(draftKey()==='setup'?addButton(a,true):''))
}
function settings(key) {
  const a=byId(key)
  if(!state.ids.includes(key)||!hasSettings(a)) return
  const restore=`<label class="choice"><input type="checkbox" id="restore"${checked(restoreSession(key))}>${t('Restore the preset session at startup','启动时恢复预置会话')}</label>`
  const warning=key==='digiworld/qwikshop'?line(t('Restoring this session led to a blank screen and a backup timeout. Leave it unchecked to use the guest data.','测试时，恢复会话后出现白屏，备份也超时了。建议不勾选，继续使用访客模式。'),'warning'):''
  modal(appName(a)+' · '+t('Startup settings','启动设置'),restore+warning,'settings',
    action('close',t('Cancel','取消'))+action('apply',t('Apply settings','应用设置'),'primary','check',idAttr(a)))
}
function applySettings(key) {
  // An imported plan may contain observations chosen by the agent. Keep them intact.
  if(!state.ids.includes(key)||!hasSettings(byId(key))) return
  if($('#restore')) state.restore[key]=$('#restore').checked
  clearDialog();update()
}

function command(text) {
  return `<div class="command">${mono(text)}${iconBtn('copy','copy',t('Copy','复制'),`data-text="${esc(text)}"`)}</div>`
}
function afterExport(sample=null,kind='export',plan=serialize()) {
  const rows=(sample||plan).apps.map(byId)
  const custom=kind==='starter'
  const setupOnly=kind==='setup'
  const answer=sample?sample.answer:plan.mai_task&&data.mai[plan.apps.find(k=>data.mai[k])][plan.mai_task].includes('answer')
  const answerArg=answer?t(' --answer "YOUR ANSWER"',' --answer "你的答案"'):''
  const note=setupOnly?t('setup.py initializes the selected apps. No task or evaluator is included.',
    'setup.py 用于初始化所选应用，不包含任务或判分器。'):custom?t('This starter has no scoring rule. Capture evidence, then have your coding agent write and test judge().','模板尚无判分规则。先采集状态，再让 Coding Agent 编写并测试 judge()。'):
    t('The selected evaluator is included. Check the instruction, initial state and negative cases on your device.','已包含判分规则。请在测试设备上确认初始状态符合任务要求，并检查错误操作能否被识别。')
  modal(setupOnly?t('Run app setup','运行应用初始化'):t('Run your export','运行导出的脚本'),`<div class="steps">
    ${line(note,'notice')}
    ${sample?line(sample.task):''}
    ${setupOnly?line(t('Open a terminal in the folder containing setup.py.','在 setup.py 所在目录打开终端。')):line(t('Extract the ZIP and open that folder in a terminal. Prepare the inputs first.','解压 ZIP，在解压目录中打开终端，先准备依赖。'))}
    ${command('python3 setup.py describe')}
    ${setupNotes(rows).map(note=>line(note,'warning')).join('')}
    ${command('python3 setup.py prepare')}
    ${line(t('Use a dedicated test device. Replace SERIAL with the value from adb devices. Repeating with --reset clears selected test packages.','请使用专用测试设备。运行 adb devices，用列出的设备序列号替换 SERIAL。再次运行时加上 --reset 会清空所选测试应用的数据。'))}
    ${command('python3 setup.py init --offline --serial SERIAL')}
    ${setupOnly?'':`${line(t('Perform the task through the UI, then run the evaluator. Keep captured evidence private.','在应用界面上完成操作后，再运行评估器。请妥善保管采集的判分证据。'))}
    ${command('python3 evaluator.py --serial SERIAL'+(custom?' --capture-only':'')+' --save evidence.json'+answerArg)}
    ${custom?'':line(answer?
      t('Replay the saved result without a device. Supply the same answer again.','无需连接设备即可复判。请再次传入同一个答案。'):
      t('Replay the saved result without a device.','无需连接设备即可复判。'))+
      command('python3 evaluator.py --replay evidence.json'+answerArg)}`}
    ${rows.some(a=>acquisition(a)==='docker')?
      line(t('Stop this run’s GMA services before closing the emulator. Use the same device serial.','测试结束后，用同一设备编号停止本次运行的 GMA 服务，再关闭模拟器。'))+
      command('python3 setup.py stop --serial SERIAL'):''}
    </div>`)
}
async function download(which) {
  const raw=which==='starter'?currentSetup():serialize()
  if(state.sending||!raw.apps.length||state.candidates) return
  if(which==='export'&&!raw.example&&!raw.mai_task) return
  state.sending=true
  try {
    if(which==='save') {
      save('selection.json',new Blob([JSON.stringify(raw,null,2)+'\n'],{type:'application/json'}))
      notify(t('Selection saved.','选择已保存。'))
    } else {
      const single=which==='setup'
      const file=await request(single?'setup':'export',raw,true)
      save(single?'setup.py':which==='starter'?'mobile-starter.zip':'mobile-task.zip',file)
      afterExport(null,which,raw)
    }
  } finally {state.sending=false}
}
function finished(cancelled) {
  state.finished=true
  $('#board').hidden=true
  $('#quick').hidden=true
  $('#completion').hidden=false
  $('#completion').innerHTML=`<div class="panel">${icon(cancelled?'close':'check',34)}
    <h1>${cancelled?t('Review cancelled','已取消确认'):t('Selection sent','已交回选择')}</h1>
    ${line(t('Return to your coding agent. You can close this tab.','请回到你的 Coding Agent 会话。可以关闭此页面。'))}</div>`
  $('#top .utilities').hidden=true
  history.replaceState(null,'',location.pathname+location.search)
  window.scrollTo(0,0)
}
async function respond(cancelled) {
  if(!state.candidates||state.sending||state.finished) return
  state.sending=true
  selection()
  try {
    const result=await request('choose',cancelled?{cancel:true}:serialize(true))
    if(result.received) finished(cancelled)
  } finally {
    state.sending=false
    if(!state.finished) selection()
  }
}
function rememberView() {
  if(state.candidates) return
  if((publicView&&state.view==='catalog')||['overview','examples','mai','history','community'].includes(state.view)) params.set('view',state.view)
  else if(state.view==='sources') params.set('view','sources')
  else params.delete('view')
  if(state.view!=='sources') params.delete('source')
  if(state.view!=='community') communityView.clearRoute()
  const query=params.toString()
  history.replaceState(null,'',location.pathname+(query?'?'+query:'')+location.hash)
}
function showLocation() {
  const view=params.get('view')
  if(publicView&&!['overview','examples','catalog','sources','community'].includes(view)) return showDraft('overview')
  if(['overview','sources','mai'].includes(view)||(view==='community'&&data.community)||(view==='history'&&data.history_available)) showDraft(view)
  else if(['samples','examples','tasks'].includes(view)) showDraft('examples')
  else showDraft('catalog')
}
function setView(name) {
  if(state.candidates&&name!=='catalog') return
  params.delete('source')
  params.delete('case')
  if(name==='community') communityView.clearRoute()
  showDraft(name)
  rememberView()
  full()
  window.scrollTo(0,0)
}
function replaceSelection(plan) {
  pendingImport=plan
  const key=destination(plan)
  const old=key===draftKey()?serialize():drafts[key]
  if(old.apps.length||old.task) {
    const desc=plan.apps.map(k=>appName(byId(k))+' · '+sourceText(byId(k))).join(', ')
    modal(key==='setup'?t('Replace selection?','替换当前选择？'):t('Replace task draft?','替换任务草稿？'),
      line(key==='setup'?t('The apps and settings in App setup will be replaced.','将替换当前的应用初始化配置。'):t('Only the current task draft will be replaced. Your app setup stays unchanged.','只替换当前任务草稿，应用初始化配置会保留。'))+line(desc,'notice'),
      'note',action('close',t('Keep current','保留现在的'))+action('replace',t('Replace','替换'),'primary'))
  } else acceptSelection()
}
function acceptSelection() {
  const plan=pendingImport
  if(!plan) return
  pendingImport=null
  const key=destination(plan)
  params.delete('case')
  showDraft(draftView(key),plan)
  clearDialog()
  rememberView()
  full()
  if(key!=='setup') focusExample()
  else if(matchMedia('(max-width: 920px)').matches) jump()
  else notify(t('Selection loaded.','已载入选择。'))
}
async function importFile(file) {
  if(!file||state.candidates) return
  if(file.size>96*1024) throw new Error(t('Choose a JSON file up to 96 KiB.','请选择不超过 96 KiB 的 JSON 文件。'))
  let obj
  try {obj=JSON.parse(await file.text())} catch {throw new Error(t('Invalid selection JSON.','所选文件的 JSON 格式不正确。'))}
  if(!obj||typeof obj!=='object'||Array.isArray(obj)) throw new Error(t('Expected a selection object.','文件内容应为包含所选应用的 JSON 对象。'))
  const plan=await request('review',obj)
  if(draftKey()!=='setup'&&destination(plan)==='setup') {
    throw new Error(t('This JSON only contains an app setup. Open it in Catalog.','此 JSON 只包含应用配置，请在「应用目录」中打开。'))
  }
  replaceSelection(plan)
}
function jump() {
  $('#workbench').focus({preventScroll:true})
  $('#workbench').scrollIntoView({block:'start'})
}
function showError(error) {
  notify(error.message||String(error))
}
function resetPage() {
  state.page=1
  state.expanded.clear()
}
function refreshFilter() {
  resetPage()
  controls()
  results()
}
async function handle(el) {
  const {act,id,type,by,expand,example,text}=el.dataset
  if(state.sending||state.finished) return
  if(type!==undefined) {state.appType=type;refreshFilter();return}
  if(by) {state.by=by;resetPage();results();return}
  if(expand) {state.expanded.add(expand);results();return}
  if(act==='case'&&state.view==='community') communityView.clearRoute()
  if(act?.startsWith('community-')&&state.view==='community') return communityView.handle(el)
  switch(act) {
    case 'community':if(data.community) setView(act);break
    case 'share-task':return shareDialog.handle(el)
    case 'case':case 'case-filter':
    case 'case-zip':case 'case-preview':return caseGallery.handle(el)
    case 'reconnect':return boot()
    case 'close':clearDialog();break
    case 'guide':guide();break
    case 'fill-task':$('#task-text').value=text;editPrompt();$('#task-text').focus();break
    case 'generate':return generatePrompt()
    case 'copy-prompt':
      try {await navigator.clipboard.writeText($('#prompt-text').value);notify(t('Copied. Paste it into your coding agent.','已复制，请粘贴到 Coding Agent。'))}
      catch {$('#prompt-text').select();notify(t('Press Ctrl+C or ⌘C to copy.','请按 Ctrl+C 或 ⌘C 复制。'))}
      break
    case 'source-back':
      if(history.state?.sourceJump) history.back()
      else setView('catalog')
      break
    case 'overview':case 'catalog':case 'examples':case 'sources':setView(act);break
    case 'history':if(data.history_available) setView(act);break
    case 'history-refresh':taskHistory.show();break
    case 'history-clear':taskHistory.reset();break
    case 'history-more':taskHistory.more();break
    case 'source-apps':
      Object.assign(state,filters(),{source:el.dataset.source,by:'app',
        includeReference:all.some(a=>a.source===el.dataset.source&&!a.driver)})
      resetPage();setView('catalog');break
    case 'extra':state.extra=!state.extra;controls();break
    case 'more':state.page++;results();break
    case 'clear':Object.assign(state,filters());refreshFilter();break
    case 'details':details(id);break
    case 'settings':settings(id);break
    case 'apply':applySettings(id);break
    case 'pick':clearDialog();toggle(id);break
    case 'empty': {
      const last=serialize()
      loadSelection({apps:[]})
      update()
      undoClear(last)
      break
    }
    case 'undo':if(el.undoSelection){loadSelection(el.undoSelection);update();$('#toast').hidden=true}break
    case 'setup':case 'starter':case 'export':case 'save':return download(act)
    case 'confirm':case 'cancel':return respond(act==='cancel')
    case 'import':$('#import').click();break
    case 'replace':acceptSelection();break
    case 'jump':jump();break
    case 'back':window.scrollTo(0,0);break
    case 'originals':openOriginals(id);break
    case 'change-originals':openOriginals(id,true);break
    case 'originals-back':
      if(history.state?.fromSource) history.back()
      else {
        params.set('source','MAI-Gym')
        showDraft('sources')
        rememberView();full()
      }
      break
    case 'fixed':
      if(params.has('case')) setView('examples')
      if(state.fixedId!==id) {
        state.fixedId=id
        examplesView()
      }
      focusExample()
      break
    case 'dismiss-fixed':state.fixedId='';examplesView();break
    case 'sample':return sampleDialog(el.dataset.group,el.dataset.app)
    case 'download-sample':return downloadSample(id)
    case 'example': {
      if(params.has('case')) setView('examples')
      if((state.fixedId&&data.samples.some(sample=>sample.id===state.fixedId&&sample.group===exampleGroup(example)))||
         (!state.fixedId&&example===state.example)) return focusExample()
      if(example===state.example) {state.fixedId='';examplesView();return focusExample()}
      const e=examples[example]
      replaceSelection({apps:e.apps,example,parameter:e.parameter?.default||'',instruction_lang:lang})
      break
    }
    case 'copy':
      try {await navigator.clipboard.writeText(text);notify(t('Copied.','已复制。'))}
      catch {notify(t('Clipboard unavailable. Select the text directly.','无法写入剪贴板，请手动选择文本。'))}
      break
    case 'locale': {
      lang=lang==='en'?'zh':'en'
      params.set('lang',lang)
      history.replaceState(history.state,'',location.pathname+'?'+params.toString()+location.hash)
      full();connection(state.offline)
      break
    }
  }
}
function bind() {
  bindSourceLinks()
  $('.skip').addEventListener('click',event=>{
    event.preventDefault()
    $('#workspace').focus()
  })
  document.addEventListener('click',event=>{
    const el=event.target.closest('button')
    if(el && !el.disabled) handle(el).catch(showError)
    else if(event.target===$('#dialog')) {
      const r=event.target.getBoundingClientRect()
      if(event.clientX<r.x||event.clientX>r.right||event.clientY<r.y||event.clientY>r.bottom) clearDialog()
    }
  })
  document.addEventListener('input',event=>{
    const el=event.target
    if(el.id==='task-text') editPrompt()
    if(el.id==='history-query') taskHistory.filter()
    if(el.id==='source-query'){state.sourceQuery=el.value;filterSources()}
    if(el.id==='query'){state.query=el.value;resetPage();results()}
    if(el.id==='parameter') {
      state.parameter=el.value
      $('#instruction').textContent=exampleValue(activeExample(),'task',state.instructionLang||'zh')
      $('#criterion').textContent=exampleValue(activeExample(),'criterion')
    }
  })
  document.addEventListener('change',event=>{
    const el=event.target
    if(el.matches('#prompt-settings select')) editSettings(el)
    if(el.id==='prompt-apps'){explainVersions();editPrompt()}
    if(el.dataset.history) taskHistory.filter()
    if(el.dataset.filter) {
      state[el.dataset.filter]=el.type==='checkbox'?el.checked:el.value
      if(el.id==='source'&&el.value&&!all.some(a=>a.source===el.value&&a.driver)) state.includeReference=true
      refreshFilter()
      $('#'+el.id)?.focus({preventScroll:true})
    }
    if(el.id==='papers-only'){state.papersOnly=el.checked;filterSources()}
    if(el.id==='setup-variant') chooseVariant(el.value)
    if(el.id==='sample-version') {
      sampleDialog(el.dataset.group,el.dataset.app,el.value)
      $('#sample-version')?.focus({preventScroll:true})
    }
    if(el.id==='locked') state.locked=el.checked
    if(el.id==='focus') state.focus=el.value
    if(el.id==='mai-app') loadSelection({apps:el.value?[el.value]:[]})
    if(el.id==='mai-task') state.mai=el.value
    if(el.id==='instruction-lang') state.instructionLang=el.value
    if(['mai-app','mai-task','instruction-lang'].includes(el.id)){
      $('#editor').innerHTML=taskEditor()
      $('#'+el.id)?.focus({preventScroll:true})
    }
    if(el.id==='import') {importFile(el.files[0]).catch(showError);el.value=''}
  })
  document.addEventListener('keydown',event=>{
    const tag=event.target.tagName
    if(event.key==='/'&&!event.ctrlKey&&!event.metaKey&&!event.altKey&&!['INPUT','SELECT','TEXTAREA'].includes(tag)&&!$('#dialog').open&&$('#query')) {
      event.preventDefault();$('#query').focus()
    }
  })
}
async function boot() {
  try {
    const catalog=await request('catalog')
    if(!data) {
      if(!publicView&&!!token!==!!catalog.candidates) throw new Error(t('Open a fresh link from your agent.','请打开 Agent 提供的新链接。'))
      data=catalog
      all=data.records
      apps=new Map(all.map(a=>[a.id,a]))
      examples=data.examples
      state.candidates=data.candidates?new Set(data.candidates):null
      const initialKey=destination(data.initial)
      if(state.candidates) loadSelection(data.initial)
      else if(initialKey!=='setup') {
        params.delete('case')
        showDraft(draftView(initialKey),data.initial)
      }
      else {
        loadSelection(data.initial)
        showLocation()
      }
      full()
    } else {
      if(!!catalog.candidates!==!!state.candidates||catalog.version!==data.version||
        JSON.stringify(catalog.community)!==JSON.stringify(data.community)||
        JSON.stringify(catalog.samples)!==JSON.stringify(data.samples)||
        catalog.records.length!==all.length||catalog.records.some(a=>byId(a.id)?.fingerprint!==a.fingerprint)) {
        throw new Error(t('The catalog changed. Reload and check your selection again.','目录有变动，请刷新后重新核对所选版本。'))
      }
      if(state.view==='history') taskHistory.show()
      notify(t('Connected. Your selection is intact.','已重新连接，保留了原有选择。'))
    }
  } catch(error) {
    if(!data) {
      $('#title').innerHTML=`<h1>Mobile Task Bridge</h1>${line(error.message)}`
      connection(true)
    } else showError(error)
  }
}
bind()
boot()
