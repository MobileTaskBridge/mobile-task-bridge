'use strict'

// The catalog and both editors share settings controls, but retain separate plans.
const drafts={setup:{apps:[]},edit:{apps:[]},mai:{apps:[]}}
const draftKey=()=>state.view==='examples'?'edit':state.view==='mai'?'mai':'setup'
const currentSetup=()=>draftKey()==='setup'?serialize():drafts.setup
const destination=plan=>plan.example?'edit':plan.mai_task?'mai':'setup'
const draftView=key=>key==='setup'?'catalog':key==='mai'?'mai':'examples'
function showDraft(view,plan) {
  drafts[draftKey()]=serialize()
  state.view=view
  const key=draftKey()
  if(key==='edit'&&plan) state.fixedId=''
  if(key==='mai'&&!plan&&!drafts.mai.apps.length) {
    const matching=drafts.setup.apps.filter(k=>data.mai[k])
    if(matching.length===1) plan={apps:matching}
  }
  loadSelection(plan||drafts[key])
}
function taskStart() {
  const start=$('#task-start')
  const tasks=state.view==='examples'
  start.hidden=publicView||!!state.candidates||!['catalog','examples'].includes(state.view)
  if(start.hidden){start.replaceChildren();return}
  start.innerHTML=`<span class="terminal">${icon('terminal',23)}</span><div>
    <h2>${t('Have a task in mind?','想构建什么任务？')}</h2>
    ${line(t('Describe it here and copy the prompt into your coding agent.',
       '写下任务要求，再把生成的提示词发给 Coding Agent。提示词中会列出需要阅读的项目文档。'))}</div>
    <div class="start-actions">${action('guide',t('Build with an agent','用 Agent 构建任务'),'primary','terminal')}
    ${tasks?'':action('examples',t('Browse examples','浏览实测案例'),'subtle','next')}</div>`
}

function maiAppOptions() {
  const tested=new Set((data.tested_mai||[]).map(item=>item.app))
  const apps=Object.keys(data.mai).map(byId).sort((a,b)=>appName(a).localeCompare(appName(b)))
  const group=(replayed,label)=>{
    const rows=apps.filter(a=>tested.has(a.id)===replayed).map(a=>[a.id,appName(a)+' · '+Object.keys(data.mai[a.id]).length])
    return rows.length?`<optgroup label="${label}">${options(rows,maiKey())}</optgroup>`:''
  }
  return options([['',t('Choose an app','请选择应用')]],maiKey())+
    group(true,t('Apps with a replayed task','有原题回放记录的应用'))+
    group(false,t('Other apps','其他应用'))
}

function taskEditor() {
  const mai=state.view==='mai'
  const fixed=!mai&&state.fixedId&&data.samples.find(item=>item.id===state.fixedId)
  if(fixed) return fixedEditor(fixed)
  if(!mai&&!activeExample()) {
    const links=currentSetup().apps.length?sampleLinks('selection'):''
    return links?`<div class="rule match"><h3>${t('Tested with your selected apps','已选应用对应的实测任务')}</h3>${links}</div>`:''
  }
  const rows=selected()
  const inputs=mai?`<label class="field">${t('MAI-Gym app','MAI-Gym 应用')}
    <select id="mai-app">${maiAppOptions()}</select></label>
    ${line(t('Choose an app and task ID to use the original instruction and grader. Run setup.py prepare to read the full instruction.',
      '选好应用和题号后，任务会使用 MAI-Gym 的原始指令和判分器。运行 setup.py prepare 可查看完整指令。'))}`:''
  const focus=rows.length>1?`<label class="field">${t('Start in','起始应用')}<select id="focus">${options(rows.map(a=>[a.id,appName(a)+' · '+sourceText(a)]),state.focus)}</select></label>`:''
  const valid=!!(state.example||state.mai)
  return `<section class="task-editor panel">
    <div class="editor-main">${mai?inputs:setupPicker(exampleGroup(state.example),'example/'+state.example)}${ruleDetails()}
    ${mai?'':combinationReason(exampleGroup(state.example),activeExample().apps)}
    ${mai?'':line(activeExample().tested_default?t('The default values were tested on Android. Recheck changes on your device.','这个组合在 Android 上测试时用的是默认参数。改过参数后，请在设备上重新验证。'):t('This setup still needs device verification.','此组合仍需在设备上验证。'),'tested-note')}</div>
    <div class="editor-apps"><div class="between">${taskAppHeading(rows)}
    ${rows.length?action('empty',t('Clear draft','清空草稿'),'link'):''}</div>
    ${rows.length?`<div class="chosen">${rows.map(chosenRow).join('')}</div>${focus}`:line(t('Select an app to see its tasks.','先选择应用查看题目。'))}
    <div class="actions">${setupNotes(rows).map(note=>line(note,'resource-note')).join('')}
    ${action('export',t('Download task ZIP','下载完整任务 ZIP'),'primary','download',disabled(!valid||isConflicting(rows)))}
    ${valid?action('save',t('Save task selection JSON','保存任务选择 JSON'),'link','file'):''}</div></div></section>`
}

let promptDraft, promptVersion=0
function promptSettings() {
  const modes=[['ask',t('Ask first','先问我')],['allow',t('Allow','允许')],['forbid',t('Proposals only','禁止实施')]]
  const fields=[
    ['L1',t('L1 · Add synthetic data','L1 · 补充合成数据')],
    ['L2',t('L2 · Repair existing features','L2 · 修复已有功能')],
    ['L3',t('L3 · Add features','L3 · 新增功能')],
    ['L4',t('L4 · Reuse local apps','L4 · 复用本地应用')],
    ['design',t('L4 · Design and build new apps','L4 · 设计并新建应用')]
  ]
  const presets=[
    ['ask',t('Ask before changes','改动前先问我')],
    ['original',t('Original apps only','只用原版')],
    ['data',t('Allow synthetic data','允许补充合成数据')],
    ['extend',t('Allow L1–L3, L4 proposals only','允许 L1–L3，L4 只提方案')],
    ['custom',t('Custom permissions','自定义权限')]
  ]
  const reviews=[
    ['ask',t('Ask once at delivery','基础验收后问我')],
    ['standard',t('Basic checks only','只做基础验收')],
    ['enhanced',t('One offline review after checks','基础验收通过后审查一次')]
  ]
  return `<div id="prompt-settings">
    <label class="field">${t('Environment changes','环境改动')}
      <select id="prompt-preset">${options(presets,'ask')}</select></label>
    <label class="field">${t('Independent evaluator review','独立审查判分器')}
      <select id="prompt-review">${options(reviews,'ask')}</select></label>
    <div id="prompt-custom" hidden>
      ${fields.map(([id,title])=>`<label>${title}
        <select data-level="${id}" id="prompt-${id}">${options(modes,'ask')}</select></label>`).join('')}
      <p id="design-note">${t('To allow new apps, allow reuse first. Proposals cover design and cost.',
        '要让 Agent 新建应用，请先允许它复用本地应用。即使禁止实施，Agent 也可以提出设计方案并估算成本。')}</p>
    </div>
    ${line(t('Start with unchanged apps. Ask separately before changing task requirements.',
      'Agent 会优先使用原版应用。若要调整任务要求，会另行征求你的同意。'))}
    ${line(t('Independent review uses a fresh agent context and saved evidence. It may cost extra. See My Tasks for results.',
      '选择独立审查后，Agent 会另开会话，用已有测试记录离线复核判分规则。这可能产生额外费用。结果可在「我的任务」查看。'))}
  </div>`
}
function editSettings(el) {
  if(el?.id==='prompt-preset') {
    $('#prompt-custom').hidden=el.value!=='custom'
    if(el.value!=='custom') {
      const preset={
        ask:{},original:{default:'forbid'},data:{L1:'allow'},
        extend:{default:'allow',L4:'forbid',design:'forbid'}
      }[el.value]
      for(const field of document.querySelectorAll('#prompt-custom select')) {
        field.value=preset[field.dataset.level]||preset.default||'ask'
      }
    }
  }
  const design=$('#prompt-design')
  design.setAttribute('aria-describedby','design-note')
  const restricted=$('#prompt-L4').value!=='allow'
  design.querySelector('[value=allow]').disabled=restricted
  if(restricted&&design.value==='allow') design.value='ask'
  const reuse=$('#prompt-reuse')
  if(reuse) reuse.textContent={
    ask:t('Using a project app in a new task requires L4 reuse permission. Your coding agent will ask first.',
      '在新任务里使用项目自建应用属于 L4 复用。Coding Agent 会先征求你的同意。'),
    allow:t('L4 reuse is allowed. Your coding agent can use the selected project app in a new task.',
      '已允许 L4 复用，Coding Agent 可以在新任务里使用所选的项目自建应用。'),
    forbid:t('L4 reuse is disabled. Your coding agent can propose a project app but cannot use it in this task.',
      '当前禁止 L4 复用。Coding Agent 可以提出使用项目自建应用的方案，但不能直接用于本次任务。')
  }[$('#prompt-L4').value]
  if(el) editPrompt()
}

function promptVersions(setup) {
  if(!setup.apps.length) return ''
  const rows=setup.apps.map(byId)
  const modes=[
    ['candidates',t('Suggest these versions','推荐所选版本')],
    ['required',t('Require every version','所选版本都必须使用')],
    ['none',t('Leave apps out of the prompt','不指定应用')]
  ]
  return `<section class="prompt-versions">
    <label class="field" for="prompt-apps">${t('Versions in this prompt','如何使用已选应用')} · ${rows.length}</label>
    <select id="prompt-apps" aria-describedby="version-hint">${options(modes,setup.locked?'required':'candidates')}</select>
    <div id="version-details"><div class="code-chips">${rows.map(a=>
      `<span title="${esc(a.id)}">${esc(appName(a))} · ${esc(sourceText(a))}</span>`).join('')}</div>
    ${rows.some(a=>a.acquisition==='bundled')?'<p id="prompt-reuse" class="warning" aria-live="polite"></p>':''}
    ${rows.some(noData)?line(t('Some versions have no Android setup yet. Your agent will need to check feasibility.',
       '部分版本还没有 Android 安装方案，Agent 需要先确认能否使用。'),'warning'):''}
    ${isConflicting(rows)?line(t('Some versions share an Android package and cannot be installed together.',
       '部分版本使用同一 Android 包名，不能同时安装。'),'warning'):''}</div>
    <p id="version-hint" aria-live="polite"></p>
  </section>`
}
function explainVersions() {
  const mode=$('#prompt-apps')?.value
  if(!mode) return
  $('#version-details').hidden=mode==='none'
  $('#version-hint').textContent={
    candidates:t('Your agent can choose equivalent versions that meet the task.',
      '如果其他版本也能满足任务要求，Agent 可以自行选用。'),
    required:t('Your agent must ask before replacing or dropping any selected version.',
      'Agent 必须先征得你的同意，才能替换或移除已选版本。'),
    none:t('Your agent will search the catalog. Your app setup stays unchanged.',
      'Agent 会自行查找应用。「应用初始化」里已选的版本会保留。')
  }[mode]
}
function guide() {
  const setup=currentSetup()
  const ids=setup.apps
  const ready=ids.length&&ids.every(k=>byId(k).driver)&&!isConflicting(ids.map(byId))
  const example=t('Like the current song in Sonora Music. In DigiWorld Music, create a playlist named after that song. Keep all existing playlists.',
    '在 Sonora Music 里给正在播放的歌点个「喜欢」，再去 DigiWorld Music 新建一个歌单，用这首歌的歌名命名。保留原来的所有歌单。')
  const task=promptDraft??setup.task??''
  modal(t('Build with your coding agent','用 Coding Agent 构建任务'),`
    ${line(t('Open this project in your coding agent and paste the prompt to start building the task. This page never calls a model.',
      '先在这里生成提示词。用 Coding Agent 打开项目，把提示词粘贴到对话里就能开始构建任务。网页不会调用模型。'))}
    <div class="between"><label for="task-text">${t('Your task','任务需求')}</label>
      ${action('fill-task',t('Try an example','填入示例'),'link','',`data-text="${esc(example)}"`)}</div>
    <textarea id="task-text" rows="3" maxlength="4000" placeholder="${esc(example)}">${esc(task)}</textarea>
    ${promptVersions(setup)}
    ${promptSettings()}
    <div id="prompt-preview" hidden>
      <h3>${t('Your instructions','本次设置')}</h3>
      <p id="prompt-summary" aria-live="polite"></p>
      <label for="prompt-text">${t('Prompt to paste into your agent','发给 Coding Agent 的提示词')}</label>
      <textarea id="prompt-text" readonly rows="7"></textarea></div>
    <details class="prompt-refs"><summary>${t('Files referenced in the prompt','提示词引用的文档')}</summary>
      ${['@AGENTS.md','@.agents/skills/mtb-build-task/SKILL.md','@docs/authoring.md','@docs/initial.md','@docs/review.md',
        '@.agents/skills/mtb-review-evaluator/SKILL.md','@docs/evaluator-review.md'].map(mono).join('')}</details>
    <details class="advanced"><summary>${t('Agent workflow and developer tools','构建流程和开发工具')}</summary>
      ${line(t('Ask for alternatives or pause the task if a proposal is too costly. Only run trusted local rules.',
        '如果方案成本过高，可让 Agent 给出替代方案或暂缓任务。只运行可信的本地判分代码。'))}
      ${command('python3 -m mtb extensions')}
      ${command('python3 -m mtb export --selection selection.json --judge judge.py --out out/task')}
      ${ready?line(t('Developer starter ZIP for your app setup. The evaluator only captures data and has no grading rule.',
       '模板使用你在目录里选好的应用。自带的评估脚本只能采集数据，还需要补写判分规则。'))+action('starter',t('Download starter files','下载开发模板'),'subtle','download'):''}
    </details>`,'guide',
    action('generate',t('Generate prompt','生成提示词'),'primary','terminal',disabled(!task.trim()))+
    action('copy-prompt',t('Copy prompt','复制提示词'),'primary','copy','hidden'))
  editSettings()
  explainVersions()
}
function editPrompt() {
  promptVersion++
  promptDraft=$('#task-text').value
  $('#prompt-preview').hidden=$('[data-act=copy-prompt]').hidden=true
  $('#prompt-text').value=''
  $('#prompt-summary').textContent=''
  $('[data-act=generate]').hidden=false
  $('[data-act=generate]').disabled=!promptDraft.trim()
}
async function generatePrompt() {
  const input=$('#task-text')
  const task=input.value.trim()
  if(!task||state.candidates) return
  const mode=$('#prompt-apps')?.value||'none'
  const use=mode!=='none'
  const setup=use?{...currentSetup(),locked:mode==='required'}:{apps:[]}
  const button=$('[data-act=generate]')
  const version=++promptVersion
  button.disabled=true
  try {
    const changes=Object.fromEntries([...document.querySelectorAll('#prompt-custom select')].map(el=>[el.dataset.level,el.value]))
    const payload={task,lang,apps:setup.apps,locked:!!setup.locked,changes,review:$('#prompt-review').value}
    if(use) payload.selection={...setup,task}
    const {prompt,summary}=await request('prompt',payload)
    if(version!==promptVersion||input!==$('#task-text')) return
    if(!summary||!prompt) throw new Error(t('Restart the local server and try again.','请重启本地服务后重试。'))
    $('#prompt-summary').textContent=summary
    $('#prompt-text').value=prompt
    $('#prompt-preview').hidden=$('[data-act=copy-prompt]').hidden=false
    button.hidden=true
    $('#prompt-text').setSelectionRange(0,0)
    $('#prompt-text').focus({preventScroll:true})
    $('#prompt-text').scrollTop=0
    $('#prompt-preview').scrollIntoView({block:'start'})
  } finally {
    if(version===promptVersion) button.disabled=!input.value.trim()
  }
}
