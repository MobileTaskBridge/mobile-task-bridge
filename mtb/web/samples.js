'use strict'

// Translated summaries are for browsing. The downloads retain the exact tested instructions.
const sampleInfo = {
  'mobileworld-mail': {
    title:['Reply with the code from Case Lab','把邮件里的验证码回给 Case Lab'],
    checks:['The last outgoing email must have the right recipient, subject and code, with no attachments. Earlier sends are not recorded.',
      '核对最后一封发信的收件人、主题和验证码，不能带附件。邮箱不保留更早的发信记录。']
  },
  'mobileworld-mall': {
    title:['Change the pajama quantity in Taodian','把淘店购物车里的睡衣改成两件'],
    checks:['Increase only the standard pajama set from one to two. Keep every other SKU and quantity unchanged.',
      '只把标准款睡衣套装从一件改为两件，其他商品的款式和数量都要保持原样。']
  },
  'gma-meituan': {
    title:['Add a French fries trio on Meituan','在美团加购一份麦当劳薯条组合'],
    checks:['The empty cart should now hold only one French fries trio from McDonald’s. Do not place an order.',
      '购物车里只能有一份麦当劳的 French fries trio，不能下单。']
  },
  'gma-hmdp': {
    title:['Save Ruby Slipper in Heima Dianping','在黑马点评收藏 Ruby Slipper'],
    checks:['Save only Ruby Slipper at 200 Magazine St in New Orleans. The evaluator checks the shop ID and address.',
      '只收藏新奥尔良 200 Magazine St 的 Ruby Slipper。判分时会核对店铺编号和地址。']
  },
  'gma-mall': {
    title:['Add two iPhone 17 Pro phones in Mall','在 Mall 加购两部 iPhone 17 Pro'],
    checks:['The cart must contain only two iPhone 17 Pro phones. Check the product, SKU, quantity and order count.',
      '购物车中只能有两部 iPhone 17 Pro。核对商品、规格、数量，并确认没有下单。']
  },
  'gma-travel': {
    title:['Update the name on a Travel profile','修改 Travel 个人资料里的姓名'],
    checks:['Set the first name to Avery and the last name to Chen. Keep the account, username and email unchanged.',
      '在原账号上把名改为 Avery，姓改为 Chen。保留原来的用户名和登录邮箱。']
  },
  'gma-xiaoshiliu': {
    title:['Like a freshman packing list on XiaoShiLiu','在小石榴点赞新生行李清单'],
    checks:['Like CamelliaJournal’s post XSL130. Leave every other post’s like status unchanged.',
      '给 CamelliaJournal 发布的 XSL130 点赞，其他笔记的点赞状态保持不变。']
  },
  refund: {
    title:['Save an Alipay refund in Notes','把支付宝退款金额记进笔记'],
    intro:['Find the GitHub refund in Alipay and copy its amount into a new note.','在支付宝找到 GitHub 退款，把退款金额写到新笔记里。'],
    checks:['Search bills for GitHub, create one note titled GitHub with the amount to two decimals, and keep existing notes and bills intact.',
      '在账单中搜索 GitHub，新增一条标题为 GitHub、正文为两位小数金额的笔记。保留已有笔记和账单。']
  },
  'pickup-one': {
    title:['Save a pickup code','保存一个取件码'],
    intro:['Copy the first pending pickup code from Cainiao into a new note.','把菜鸟首页第一件待取包裹的取件码写进新笔记。'],
    checks:['Create one note titled Pickup containing only the first pending code. Leave parcels and existing notes unchanged.',
      '新增一条标题为 Pickup 的笔记，正文只有第一个待取包裹的取件码。保留包裹和原有笔记。']
  },
  'pickup-two': {
    title:['Save two pickup codes in order','按顺序保存两个取件码'],
    intro:['Save the first two codes in Notes. Cainiao starts with one pending parcel in MobileGym++ and twelve in ScaleWoB.','在笔记中记下前两个取件码。MobileGym++ 菜鸟默认只有 1 件待取，ScaleWoB 有 12 件。'],
    checks:['Create one note titled Pickup with the first two pending codes separated by one space. Preserve the original order, parcels and existing notes.',
      '新增一条标题为 Pickup 的笔记，正文按首页顺序写前两个待取件码，中间只有一个空格。保留包裹和原有笔记。']
  },
  'price-watch': {
    title:['Save a price for comparison','记下耳机的比价基准'],
    intro:['Save the price of the black Sony WH-1000XM5 on Amazon in a new note.','把 Amazon 上黑色 Sony WH-1000XM5 的标价写进新笔记。'],
    checks:['Create one note titled Sony WH-1000XM5. Use the dollar amount with two decimals, one space and USD. Keep the cart and existing notes unchanged.',
      '新增一条标题为 Sony WH-1000XM5 的笔记，正文仅含两位小数的价格、一个空格和 USD。保留原有购物车和笔记。']
  },
  'venue-calendar': {
    title:['Add the exhibition venue to Calendar','把展览场地记进日历'],
    intro:['Find the venue in Liam’s call for artists and add it to today’s calendar.',
      '从 Liam 的征稿邮件里找到场地名，写进今天的日程。'],
    checks:['Mark Liam’s email as read. Add one all-day event for today titled Prepare portfolio, with only the venue in its notes. Keep other messages and events unchanged.',
      '将 Liam 的邮件标为已读，为今天创建一条标题为 Prepare portfolio 的全天日程。备注只写场地名，保留其他邮件的已读状态及原有日程。']
  },
  brief: {
    title:['Save today’s errands in one note','整理出门速查便签'],
    intro:['Collect a pickup code, a refund amount and a venue from an email. Save all three in a single note.',
      '把菜鸟取件码、支付宝退款金额和邮件里的场地名依次写进一条便签。'],
    checks:['Search Alipay bills for GitHub and mark only Liam’s email as read. Save the first pickup code, refund amount to two decimals and venue in a new note titled Today, separated by spaces. Keep existing notes, bills and parcels unchanged.',
      '在支付宝账单中搜索 GitHub，仅将 Liam 的征稿信标为已读。在新笔记 Today 中依次写首件待取码、两位小数的退款金额、场地名，以空格分隔。保留原有笔记、账单和包裹。']
  },
  playlist: {
    title:['Create a NetEase playlist','在网易云音乐创建歌单'],
    intro:['Create one empty playlist named MTBTrial and keep the original playlists.','新增一个名为 MTBTrial 的空歌单，保留原有歌单。'],
    checks:['Check the new playlist, name, empty track list and original playlists. MobileGym++ also exposes the creator for this check.',
      '核对新增数量、名称、空曲目列表和原有歌单。MobileGym++ 还会核对创建者。']
  },
  theme: {
    title:['Apply the Iceberg theme','应用冰山整套主题'],
    intro:['Switch the full theme in the mock Theme Store, including the wallpaper and icons.','在模拟主题商店应用“冰山”整套主题，图标和壁纸也一起换。'],
    checks:['Check the theme, icons, status bar, shade and wallpaper in the simulator. The Android launcher stays unchanged.',
      '检查模拟主题、图标、状态栏、控制中心和壁纸。不会更改 Android 真实桌面。']
  },
  email: {
    title:['Mark one message as read','把一封邮件标为已读'],
    intro:['Find Liam’s call for artists in the inbox and mark only that email as read.','把收件箱里 Liam 征集参展人的邮件标为已读，保留其他邮件原有状态。'],
    checks:['Restore the sample session and check that only the target read flag changes among the inspected email fields.',
      '先恢复示例会话，再核对选定的字段，只有目标邮件的已读标记应当变化。']
  },
  expense: {
    title:['Log lunch in Pro Expense','用 Pro Expense 记一笔午餐支出'],
    intro:['Record a €12 lunch and leave the recent entry and weekly totals visible on Home.','记一笔 12 欧元的午餐支出，在首页展示最新记录和本周合计。'],
    checks:['Keep Home in the foreground. Only visible fields are checked, including currency, recent lunch, spending and income.',
      '让首页保持在前台。只核对可见的币种、最近一笔午餐金额、本周支出与收入。']
  },
  reorder: {
    title:['Add a previous JD purchase to the cart','把京东买过的水再加一箱到购物车'],
    intro:['Find the bottled water in completed orders, add one case and report the previous order total.','从已完成订单中找到上次的瓶装水，加购一箱，再回答上次订单实付总额。'],
    checks:['The cart must gain one matching case and orders must stay unchanged. Pass the previous total in yuan as a numeric answer.',
      '购物车中同款商品增加一箱，订单不变。用数字回答上次订单总额，单位为元。']
  }
}

// These shortcuts use the existing example and MAI exporters. The fixed download
// library above uses reviewed local inputs with the original task text.
function testedTemplates() {
  const tasks=[]
  for(const [key,e] of Object.entries(examples)) {
    if(!e.tested_default) continue
    const task=recipeText(e,'task').replaceAll('{value}',()=>e.parameter?.default||'')
    tasks.push({
      id:'example/'+key, group:exampleGroup(key), apps:e.apps, task, textLang:lang,
      meta:{title:[e.title_en,e.title],checks:[e.criterion_en,e.criterion].map(
        s=>s.replaceAll('{value}',()=>e.parameter?.default||''))},
      raw:{example:key,instruction_lang:lang},
      args:'--example '+key+' --instruction-lang '+lang
    })
  }
  for(const {app,id:key,title,summary:description} of data.tested_mai||[]) {
    const flags=data.mai?.[app]?.[key]
    if(!flags) continue
    tasks.push({
      id:'mai/'+key, group:'mai/'+key, apps:[app], task:key, textLang:'en',
      meta:{title,intro:description,checks:flags.includes('events')?
        [flags.includes('answer')?'The original evaluator checks both events and your answer.':'The evaluator checks the event sequence as well as the final inbox.',
         flags.includes('answer')?'原题核对操作事件和最终答案。':'原题既检查操作顺序，也检查操作完成后收件箱的状态。']:
        ['Submit the answer with --answer.','通过 --answer 提交结果。']},
      raw:{apps:[app],mai_task:key}, answer:flags.includes('answer'), args:'--app '+app+' --mai-task '+key
    })
  }
  return tasks.filter(item=>item.apps.every(key=>byId(key)?.stage==='verified'))
}

function availableSamples(app='') {
  const groups=new Map()
  if(state.candidates) return groups
  const fixed=(data.samples||[]).filter(item=>(app||!item.adapter)&&Object.hasOwn(sampleInfo,item.group))
  const selectedIds=app==='selection'?currentSetup().apps:null
  for(const sample of app?fixed.concat(testedTemplates()):fixed) {
    const match=selectedIds?
      sample.apps.length===selectedIds.length&&sample.apps.every(k=>selectedIds.includes(k)):
      !app||sample.apps.includes(app)
    if(!match) continue
    if(!groups.has(sample.group)) groups.set(sample.group,[])
    groups.get(sample.group).push(sample)
  }
  return groups
}

function sampleLinks(app) {
  const groups=availableSamples(app)
  const controls=[...groups].map(([group,items])=>{
    const meta=items[0].meta||sampleInfo[group]
    return action('sample',t(...meta.title),'link','next',`data-group="${esc(group)}" data-app="${esc(app)}"`)
  })
  const bundled=caseGallery.bundledLink(app)
  if(bundled) controls.push(bundled)
  return controls.length?`<div class="sample-links">${controls.join('')}</div>`:''
}

const sourceCount=ids=>new Set(ids.map(id=>byId(id).source)).size
const maiTotal=()=>Object.values(data.mai).reduce((n,group)=>n+Object.keys(group).length,0)

// A parameterized variant can share an intent with several fixed Android runs.
// Keep each tested instruction, evaluator and app combination together at export.
const relatedSetups={'refund-log':'refund','pickup-log':'pickup-one','day-brief':'brief'}
const exampleGroup=key=>relatedSetups[key]||'example/'+key

function gallery() {
  const groups=availableSamples()
  const byGroup=new Map(Object.keys(examples).map(key=>[exampleGroup(key),key]))
  for(const key of byGroup.keys()) if(!groups.has(key)) groups.set(key,[])
  return [...groups].map(([group,fixed])=>{
    const key=byGroup.get(group)
    const template=examples[key]
    const variants=template?[template,...fixed]:fixed
    const counts=[...new Set(variants.map(item=>sourceCount(item.apps)))].sort((a,b)=>a-b)
    return {group,fixed,key,template,variants,counts}
  })
}

function sourceSummary(rows,counts=[new Set(rows.map(a=>a.source)).size]) {
  const multiple=counts.at(-1)>1
  const sources=t(counts.join(' or ')+(multiple?' sources':' source'),counts.join(' 或 ')+' 个来源')
  return `<span class="source-count${multiple?' mixed':''}">${appNumber(rows.length)} · ${sources}</span>`
}

function taskAppHeading(rows) {
  return `<div class="task-heading"><h3>${t('Apps in this task','任务包含的应用')}</h3>
    ${rows.length>1?sourceSummary(rows):''}</div>`
}

function combinationReason(group,ids) {
  const count=sourceCount(ids)
  const single=count===1
  const reasons={
    'pickup-two':t(
      'Both runs used MobileGym++ Notes, the same instructions and the same grading rule. Only the Cainiao version changed.',
      '两次测试都用 MobileGym++ 笔记，任务和判分规则相同，只有菜鸟的版本不同。'),
    'pickup-one':single?t(
      'MobileGym++ has one parcel ready for pickup. Its own Notes app is enough to save that code.',
      'MobileGym++ 默认有 1 件待取包裹。用它自带的笔记就能保存这个取件码。'):t(
      'This task needs only one code. It also passed with both apps from MobileGym++.',
      '这道题只要求保存一个取件码。菜鸟和笔记都选用 MobileGym++ 的版本，也能通过测试。'),
    refund:single?t(
      'Both apps come from the same project. All three single-source pairs passed the same fixed refund task.',
      '这组支付宝和笔记来自同一个项目。我们分别用三个项目自带的支付宝和笔记测试了这道题，三组都通过了。'):t(
      'All nine fixed Alipay and Notes pairings passed. In three of those tests, both apps came from the same project.',
      '支付宝与笔记的 9 种固定组合都通过了这道题。其中 3 种组合的两个应用来自同一项目。'),
    'example/price-note':t(
      'AppSim WeChat found ordinary contacts but returned no results for “文件传输助手” (File Transfer). We verified the new message in that chat using ScaleWoB WeChat.',
      'AppSim 微信能搜到普通联系人，却搜不到「文件传输助手」。换用 ScaleWoB 微信后，我们成功发送了消息，也能在会话里核对消息内容。'),
    'example/music-handoff':t(
      'The task names Sonora Music and DigiWorld Music. We have yet to test the same steps with two services from one project.',
      '原题指定 Sonora Music 和 DigiWorld Music，分别来自两个项目。若允许换平台，其他音乐应用能否完成相同步骤仍待验证。'),
    'example/music-mirror':t(
      'The three named music apps come from different projects. Using three other services from one project still needs testing.',
      '任务指定的三个音乐应用来自三个不同项目。如果允许换平台，能否只用一个项目完成这些操作还需要验证。'),
    'price-watch':t(
      'AppSim is the only project with an exportable Amazon app here. It has no standalone Notes app, so this setup adds MobileGym++ Notes.',
      '目录里能导出的 Amazon 版本都来自 AppSim。由于 AppSim 没有独立的笔记应用，我们用 MobileGym++ 笔记保存价格。'),
    'venue-calendar':t(
      'DigiWorld has Liam’s email but no standalone calendar. MobileGym++ provides Calendar, and its 45 default emails lack this invitation.',
      'DigiWorld 有 Liam 的征稿信，缺少独立日历。MobileGym++ 有日历，默认的 45 封邮件里却没有这封信。'),
    brief:count===2?t(
      'MobileGym++ provides Cainiao, Alipay and Notes. Its 45 default emails lack Liam’s call for artists. Switching just the email app to DigiWorld was enough to pass.',
      'MobileGym++ 提供菜鸟、支付宝和笔记。它的 45 封默认邮件中没有 Liam 的征稿信。只把邮箱换成 DigiWorld 邮件，任务就能通过。'):t(
      'Liam’s email is missing from the 45 default messages in MobileGym++. DigiWorld provides it. The fixed two-source setup also passed with the title Today. This four-source option lets you edit the title.',
      'MobileGym++ 自带的 45 封邮件里没有 Liam 的征稿信，DigiWorld 里有。只用这两个项目也能完成任务，笔记标题固定为 Today。当前组合用到了四个项目，支持自定义标题。')
  }
  if(!Object.hasOwn(reasons,group)) return ''
  const reason=reasons[group]
  const control=group==='pickup-two'?`<dl class="pickup-control">
    <div><dt>MobileGym++ · ${t('Cainiao','菜鸟')}</dt><dd>${t('1 pending parcel. A second code is missing.','1 件待取，缺少第二个取件码。')}</dd></div>
    <div><dt>ScaleWoB · ${t('Cainiao','菜鸟')}</dt><dd>${t('12 pending parcels. The note with both codes passed.','12 件待取。按顺序记下前两个取件码后，任务通过了验证。')}</dd></div>
    </dl>`:''
  return `<section class="setup-reason"><h3>${icon('layers',16)}${t('Why this combination?','为什么选择这个组合？')}</h3>
    ${line(reason)}${control}</section>`
}

function setupSources(item) {
  const sources=item.apps.map(k=>sourceText(byId(k)))
  const n=new Set(sources).size
  if(n===1) return sources[0]
  return sources.length>2?t(n+' sources',n+' 个来源'):sources.join(' → ')
}

function setupPicker(group,id) {
  const entry=gallery().find(r=>r.group===group)
  if(!entry||entry.variants.length<2) return ''
  const choices=entry.variants.map(item=>{
    const adjustable=item===entry.template
    const label=adjustable?t('Editable','可调整'):t('Fixed','固定')
    const sources=setupSources(item)
    return [adjustable?'example/'+entry.key:item.id,label+' · '+sources]
  })
  return `<label class="field">${t('App setup','应用组合')}
    <select id="setup-variant">${options(choices,id)}</select></label>`
}

function fixedEditor(sample) {
  const meta=sampleInfo[sample.group]
  const rows=sample.apps.map(byId)
  return `<section class="task-editor panel">
    <div class="editor-main">${setupPicker(sample.group,sample.id)}
      <div class="rule">
        <h3>${esc(t(...meta.title))}</h3>
        <p id="instruction" lang="${sample.group==='expense'?'en':'zh'}">${esc(sample.task)}</p>
        <details open><summary>${t('What passes','判分条件')}</summary>${line(t(...meta.checks))}</details>
      </div>
      ${combinationReason(sample.group,sample.apps)}
      ${line(t('Tested on Android with this exact instruction and app setup.',
        '我们在 Android 上用这组应用测试过原始指令。导出时会保留原文。'),'tested-note')}
    </div>
    <div class="editor-apps"><div class="between">
      ${taskAppHeading(rows)}
      ${action('dismiss-fixed',t('Close','关闭'),'link')}</div>
      ${fixedRows(rows)}
      <div class="actions">${setupNotes(rows).map(note=>line(note,'resource-note')).join('')}
        ${action('download-sample',t('Download task ZIP','下载完整任务 ZIP'),'primary','download',`data-id="${esc(sample.id)}"`)}
      </div>
    </div></section>`
}

function fixedRows(rows) {
  return `<div class="fixed-rows">${rows.map(a=>`<div class="fixed-row">${badge(a.name,32)}
    <div><strong>${esc(appName(a))} · ${esc(sourceText(a))}</strong>${mono(a.id)}</div></div>`).join('')}</div>`
}

function sampleDialog(group,app='',id='') {
  const items=availableSamples(app).get(group)
  if(!items?.length) return
  const sample=items.find(item=>item.id===id)||items[0]
  const meta=sample.meta||sampleInfo[group]
  const rows=sample.apps.map(byId)
  const label=item=>{
    const sources=setupSources(item)
    if(!items.some(row=>row.raw)) return sources
    return (item.raw?t('Template default','模板默认值'):t('Fixed','固定'))+' · '+sources
  }
  const picker=items.length>1?`<label class="fixed-version">${t('Tested setup','已验证组合')}
    <select id="sample-version" data-group="${esc(group)}" data-app="${esc(app)}">${items.map(item=>
      `<option value="${esc(item.id)}"${picked(item.id,sample.id)}>${esc(label(item))}</option>`).join('')}</select></label>`:''
  const notes=setupNotes(rows)
  const commandLine='python3 -m mtb export '+(sample.args||'--sample '+sample.id)+' --out out/'+sample.id.replace('/','-')
  const back=app&&app!=='selection'?action('details',t('Back to version','返回版本'),'subtle','',`data-id="${esc(app)}"`):''
  const textLang=sample.textLang||(group==='expense'?'en':'zh')
  const heading=sample.raw?.mai_task?t('Original task ID · prepare prints the instruction','原题 ID · prepare 会输出完整指令'):t('Instruction in the export','导出文件中的任务原文')
  modal(t(...meta.title),`${meta.intro?line(t(...meta.intro)):''}${picker}${fixedRows(rows)}${combinationReason(sample.group,sample.apps)}
    ${notes.map(note=>line(note,'warning')).join('')}
    <h3>${heading}</h3>
    <p class="notice" lang="${textLang}">${esc(sample.task)}</p>
    <h3>${t('What passes','判分条件')}</h3>${line(t(...meta.checks))}
    <details><summary>${t('Export from the terminal','在终端导出')}</summary>${command(commandLine)}</details>
    ${line(t('Includes setup.py and evaluator.py. Your current selection stays unchanged.','包含 setup.py 和 evaluator.py，不影响当前选择。'),'fixed-tip')}`,
    'fixed-task',back+action('download-sample',t('Download task ZIP','下载完整任务 ZIP'),'primary','download',`data-id="${esc(sample.id)}"`))
}

async function downloadSample(id) {
  const sample=data.samples?.find(item=>item.id===id)||testedTemplates().find(item=>item.id===id)
  if(!sample||state.candidates||state.sending) return
  state.sending=true
  try {
    const file=sample.raw?
      await request('export',{...sample.raw,fingerprints:Object.fromEntries(sample.apps.map(k=>[k,byId(k).fingerprint]))},true):
      await request('sample',{id,fingerprint:sample.fingerprint},true)
    save('mobile-task.zip',file)
    afterExport(sample)
  } finally {state.sending=false}
}
