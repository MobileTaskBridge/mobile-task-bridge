'use strict'

// Local monograms stay consistent between the catalog and source library.
// F-Droid and Upstream share an adapter ID but have different references.
function sourceSymbol(row) {
  const key=row.source==='F-Droid'?'fdroid':row.source_id
  const initials={
    scalewob:'SW', 'mobilegym-plusplus':'M+', mobilegym:'MG', foldmobilegym:'FG',
    trace2world:'T2', maigym:'MAI', phoneworld:'PW', gma:'GMA', appsim:'AS',
    digiworld:'DW', mobileworld:'MW', fdroid:'FD', upstream:'UP', system:'OS'
  }
  const label=key==='mtb'?'<img src="./logo.svg" width="40" height="40" alt="">':
    Object.hasOwn(initials,key)?initials[key]:icon('layers',18)
  return `<span aria-hidden="true" class="source-symbol s-${esc(key)}">${label}</span>`
}

function sourceIcon(row) {
  const symbol=sourceSymbol(row)
  if(state.candidates) return symbol
  const target=new URLSearchParams({view:'sources',source:row.source,lang})
  const label=t('View source for ','查看来源 · ')+sourceText(row)
  return `<a class="source-jump" id="source-link-${esc(row.id)}" data-source="${esc(row.source)}"
    href="?${esc(target.toString())}" aria-label="${esc(label)}" title="${esc(label)}">${symbol}</a>`
}

function bindSourceLinks() {
  document.addEventListener('click',event=>{
    const anchor=event.target.closest('a.source-jump')
    if(!anchor||event.button||event.ctrlKey||event.metaKey||event.altKey||event.shiftKey) return
    event.preventDefault()
    if(state.candidates||state.sending) return
    history.scrollRestoration='manual'
    history.replaceState({sourceOrigin:anchor.id,scrollY:window.scrollY},'')
    history.pushState({sourceJump:true},'',anchor.href)
    params=new URLSearchParams(location.search)
    showLocation()
    full()
  })
  window.addEventListener('popstate',event=>{
    if(!data||state.candidates) return
    clearDialog()
    params=new URLSearchParams(location.search)
    if((params.get('lang')||'en')!==lang) {
      params.set('lang',lang)
      history.replaceState(event.state,'','?'+params)
    }
    showLocation()
    full()
    if(event.state?.sourceOrigin) {
      document.getElementById(event.state.sourceOrigin)?.focus({preventScroll:true})
      window.scrollTo(0,event.state.scrollY)
    } else if(!params.has('source')) window.scrollTo(0,0)
  })
}

function filterSources() {
  if(params.has('source')) {
    params.delete('source')
    rememberView()
  }
  sourceResults()
}

// Only send links to the browser when a public reference has been recorded.
function sourceLinks(name, seen=new Set()) {
  const meta=data.sources?.[name]
  if(!meta||state.candidates) return ''
  const refs=[
    [meta.paper,t('Paper','论文'),'paper-link'],[meta.code,t('Code','代码仓库')],
    [meta.home,t('Homepage','主页')],[meta.data,t('Dataset','数据集')],
    ...(meta.related||[]).map(ref=>[ref.url,t(ref.label,ref.label_zh||ref.label)])
  ]
  const items=refs.map(([url,label,kind])=>{
    if(!url||seen.has(url)) return ''
    seen.add(url)
    return link(url,label,kind)
  }).join('')
  return items?`<div class="source-links">${items}</div>`:''
}

function openOriginals(key,replace=false) {
  if(state.candidates) return
  const changing=key&&data.mai[key]&&!drafts.mai.apps.includes(key)
  if(changing&&drafts.mai.mai_task&&!replace) {
    modal(t('Change the MAI-Gym app?','切换 MAI-Gym 应用？'),
      line(t('This replaces the original task you selected. Your example edits and catalog selection stay unchanged.',
        '切换应用会替换当前选中的原题。你对示例的修改和在应用目录中的选择都会保留。')),'note',
      action('close',t('Cancel','取消'))+action('change-originals',t('Change app','切换应用'),'primary','',idAttr(byId(key))))
    return
  }
  clearDialog()
  const fromSource=state.view==='sources'&&params.get('source')==='MAI-Gym'
  history.pushState({fromSource},'','?'+new URLSearchParams({view:'mai',lang}))
  params=new URLSearchParams(location.search)
  showDraft('mai',changing?{apps:[key]}:null)
  full()
  window.scrollTo(0,0)
}

function originalsView() {
  const count=Object.keys(data.mai).length
  const tested=data.tested_mai?.length||0
  $('#title').innerHTML=`<div class="source-heading">${action('originals-back',t('Back to MAI-Gym','返回 MAI-Gym'),'link','arrow')}
    ${action('import',t('Open task JSON','打开任务 JSON'),'link','upload')}</div>
    <h1>MAI-Gym · ${t('Original tasks','原题')}</h1>
    <p id="task-help">${t(`MAI-Gym provides ${maiTotal()} original tasks across ${count} apps. We have directly replayed ${tested} of these task IDs.`,
      `MAI-Gym 提供 ${count} 个应用、${maiTotal()} 道原题。我们实际复测过其中 ${tested} 道题。`)}</p>`
  $('#editor').innerHTML=taskEditor()
  $('#results').replaceChildren()
}

function sourcesView() {
  if(params.has('source')) {
    state.sourceQuery=''
    state.papersOnly=false
  }
  const prompt=t('Search sources or paper titles','搜索来源名称或论文标题')
  $('#title').innerHTML=libraryHeading(t('Sources','来源库'),line(t(
    'Explore papers, repositories and project pages. Open a source to browse its app versions.',
    '查阅论文、代码和项目主页，或查看各来源收录的应用版本。')),true)
  $('#controls').innerHTML=`<div class="source-search"><label class="search">${icon('search',19)}<input type="search" id="source-query" placeholder="${prompt}" aria-label="${prompt}" value="${esc(state.sourceQuery)}"></label>
    <label class="choice"><input type="checkbox" id="papers-only"${checked(state.papersOnly)}>${t('With a paper','仅显示有论文的来源')}</label></div>`
  sourceResults()
  const active=$('.source-card.highlighted')
  if(active) {
    active.focus({preventScroll:true})
    active.scrollIntoView({block:'center'})
  }
}
function sourceResults() {
  const query=state.sourceQuery.toLowerCase().trim()
  const names=unique(all.map(a=>a.source))
  const rank=name=>data.sources?.[name]?.paper?0:all.some(a=>a.source===name&&a.app_type==='mock')?1:2
  names.sort((a,b)=>rank(a)-rank(b))
  const results=names.filter(name=>{
    const meta=data.sources?.[name]
    if(state.papersOnly&&!meta?.paper) return false
    return [sourceText({source:name}),name,meta?.title,meta?.year,...(meta?.summary||[])].join(' ').toLowerCase().includes(query)
  })
  $('#counts').textContent=t(results.length+' of '+names.length+' sources','显示 '+results.length+' / '+names.length+' 个来源')
  $('#results').innerHTML=results.map(name=>{
    const meta=data.sources?.[name]
    const rows=all.filter(a=>a.source===name)
    const paper=meta?.title?`<h3>${esc(meta.title)}</h3>`:''
    const note=meta?.summary?line(t(...meta.summary)):''
    const bundled=rows.filter(a=>a.acquisition==='bundled')
    const samples=rows.filter(a=>a.driver&&(Object.hasOwn(colored,a.name)||Object.hasOwn(badges,a.name)))
      .slice(0,4).map(a=>`<span title="${esc(appName(a))}">${badge(a.name,24)}</span>`).join('')
    const count=countUsable(rows)
    const active=params.get('source')===name
    const back=active?action('source-back',t('Back to catalog','返回目录'),'link','arrow'):''
    return `<article class="card source-card${active?' highlighted':''}" tabindex="-1" aria-label="${esc(sourceText(rows[0]))}">
      <div class="source-heading">${sourceSymbol(rows[0])}
      <h2>${esc(sourceText(rows[0]))}</h2>${meta?.year?`<small>${esc(meta.year)}</small>`:''}</div>
      ${paper}${note}${sourceLinks(name)}
      ${bundled.map(a=>`<div class="links">${preview(a)}${caseGallery.bundledLink(a.id)}</div>`).join('')}
      ${name==='MAI-Gym'&&maiTotal()?`<div class="upstream-tasks">${action('originals',t('Original tasks','原题')+' · '+maiTotal(),'subtle','next')}<small>${t('Uses the upstream grader','使用上游判分器')}</small></div>`:''}
      <div class="between">${back}<small class="source-coverage"><span class="source-samples" aria-hidden="true">${samples}</span>${t(count+' exportable',count+' 个可导出')}</small>
      ${action('source-apps',t('Browse '+versions(rows.length),'查看 '+versions(rows.length)),'link','next',`data-source="${esc(name)}"`)}</div>
    </article>`
  }).join('')||line(t('No source matches your search.','没有找到匹配的来源。'),'no-results')
}
