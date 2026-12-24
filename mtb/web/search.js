'use strict'
// Use the catalog already in this tab. The Python server provides the initial
// ordering of groups and variants. tools/check_ui.py checks parity with the CLI.
const normalizeKey = text => text.normalize('NFKC').toLowerCase().replace(/[\s_./-]+/g,'')
function catalogSearch(text, source='', level='', intent=false, appType='', filters={}) {
  const q=normalizeKey(text)
  if(q && !source && !intent) {
    source=all.find(a=>normalizeKey(a.source)===q)?.source || all.find(a=>normalizeKey(a.source_id)===q)?.source_id || ''
  }
  function allowed(a) {
    if(appType && a.app_type!==appType) return false
    if(filters.candidates && !filters.candidates.has(a.id)) return false
    if(filters.language && !(a.languages.length?a.languages:['unknown']).includes(filters.language)) return false
    if(filters.observed && !['android','web','screenshot'].includes(a.language_basis)) return false
    if(filters.category && a.category!==filters.category) return false
    if(filters.usedBy && !(a.used_by||[]).includes(filters.usedBy)) return false
    if(filters.distribution && a.distribution!==filters.distribution) return false
    if(filters.read && installMethod(a)!==filters.read) return false
    if(filters.acquisition && acquisition(a)!==filters.acquisition) return false
    if(filters.taskTested && a.stage!=='verified') return false
    if(source && ![a.source.toLowerCase(),a.source_id].includes(source.toLowerCase())) return false
    if(['verified','state','launch','pending','catalog'].includes(level)) return a.stage===(level==='pending'?'plan':level)
    if(level==='public') return a.driver && !a.requires_local
    return level!=='plan' || a.driver
  }
  function scoreToken(word, weight) {
    const key=normalizeKey(word)
    if(!key) return 0
    if(intent) {
      if(key==='music' && !q.replaceAll('sonoramusic','').includes('music')) return 0
      if(key==='文件' && !q.replaceAll('文件传输助手','').includes('文件')) return 0
      if(key==='音乐' && q.includes('网易云音乐') && !/sonora|digiworld/.test(q)) return 0
    }
    if(q===key) return weight+100
    if(key.includes(q)) return weight+(key.startsWith(q)?15:0)
    if(key.length<2 || !q.includes(key)) return 0
    if(key.length<6 && /^[\x00-\x7f]+$/.test(key)) {
      const term=word.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g,'\\$&')
      if(!new RegExp('(^|[^a-z0-9])'+term+'(?![a-z0-9])').test(text.toLowerCase())) return 0
    }
    return weight+Math.min(key.length,14)
  }
  function specified(id) {
    const provider=normalizeKey(byId(id).source)
    return (q.includes(provider) && (provider!=='mobilegym'||!q.includes('mobilegym++'))) ||
           q.includes(normalizeKey(id))
  }
  const hits=new Map()
  for(const a of all) {
    if(!allowed(a)) continue
    const first=!hits.has(a.name)
    if(first) hits.set(a.name,{score:0,match:'',ids:new Set()})
    const hit=hits.get(a.name)
    hit.ids.add(a.id)
    if(!q) continue
    function add(word, weight) {
      const score=scoreToken(word,weight)
      if(score>hit.score) {hit.score=score; hit.match=word}
    }
    if(first) for(const name of [a.name,...a.aliases]) add(name,100)
    add(a.id,95)
    add(a.ref,83)
    if(!intent) {add(a.source,57); add(a.source_id,57)}
    for(const word of a.keywords) add(word,78)
    for(const word of (a.domain_terms || [])) if(q===normalizeKey(word)) add(word,74)
    for(const word of (a.queries||[])) add(word,50)
  }
  const groups=[]
  for(const g of data.groups) {
    const hit=hits.get(g.name)
    if(!hit || (q && !hit.score)) continue
    const ids=g.ids.filter(id=>hit.ids.has(id))
    if(intent && q) ids.sort((a,b)=>Number(specified(b))-Number(specified(a)))
    const exact=ids.filter(id=>normalizeKey(id)===q)
    groups.push({name:g.name,ids:exact.length?exact:ids,score:hit.score,match:hit.match})
  }
  groups.sort((a,b)=>b.score-a.score)
  const suggestions=[]
  if(q) for(const [id,e] of Object.entries(examples)) {
    if(level==='public' && e.apps.some(k=>byId(k).requires_local)) continue
    const words=e.keywords.filter(w=>q.includes(normalizeKey(w)))
    const titles=[e.task,e.task_en].map(s=>normalizeKey(s.replace('{value}',()=>e.parameter?.default||'')))
    if(titles.includes(q)) suggestions.push([10000,id])
    else if(words.length) {
      const named=e.apps.every(k=>[byId(k).name,...byId(k).aliases].some(v=>q.includes(normalizeKey(v))))
      const score=words.reduce((n,w)=>n+40+w.length,0)+(named && e.apps.length>1?110:0)
      suggestions.push([score,id])
    }
  }
  suggestions.sort(([n,a],[m,b])=>m-n || (a<b?1:a>b?-1:0))
  return {groups,suggestions:suggestions.map(([,id])=>id)}
}
