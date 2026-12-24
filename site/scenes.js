'use strict'

// Original diagrams, not screenshots. Checkpoint indices follow mtb/data/cases.json.
// These helpers only interpolate fixed art, labels and stage numbers.
function bridgeScene(id, stage, zh) {
  const empty = stage===0, wrong = stage===1
  const route = wrong?'M162 334C287 350 298 210 377 238':'M207 308C299 318 303 210 377 238'
  const backdrop = `<svg class="mtb-flow" viewBox="0 0 630 540"><defs><pattern id="mtb-hero-grid" width="19" height="19" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#829789" opacity=".43"/></pattern><radialGradient id="mtb-hero-air"><stop offset=".54" stop-color="white"/><stop offset="1"/></radialGradient><mask id="mtb-hero-fog"><ellipse cx="319" cy="258" rx="384" ry="311" fill="url(#mtb-hero-air)"/></mask></defs>
<path d="M0 0h630v540H0z" fill="url(#mtb-hero-grid)" mask="url(#mtb-hero-fog)"/>
<g fill="none" stroke-width="1.3" opacity=".64">
    ${Array.from({length:10},(_,i)=>`<path stroke="${i<7?'#92cabb':'#eea540'}"
      d="M-10 ${360+i*5} C130 ${420+i*6} 208 ${89+i*5} 350 ${84+i*6} S490 ${356+i*5} 640 ${252+i*6}"/>`).join('')}
  </g>
<g stroke="#d9a04f" stroke-width="2"><path d="M524 47v18m-9-9h18M47 227v12m-6-6h12"/></g><g fill="#087461"><circle cx="5" cy="364" r="4"/><circle cx="635" cy="255" r="4"/></g></svg>
`
  const illustration = id==='diary'?`<div class="mtb-phone mtb-music">
    <div class="mtb-screen">
    <div class="mtb-status">9:41 <svg aria-hidden="true" viewBox="0 0 39 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M1 9V8M4 9V6M7 9V4M10 9V2 M14 4Q18 1 22 4M16 6Q18 4 20 6M18 8V8.5 M26 3h10v6H26ZM38 5V7M28 6h6"/></svg></div>
    <div class="mtb-phnav">
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M5 9l7 7 7-7"/></svg>Sonora Music<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M6 12h.15m5.9 0h.15m5.9 0h.15"/></svg></div>
<svg class="mtb-cover" viewBox="0 0 240 240" xmlns="http://www.w3.org/2000/svg">
<defs>
    <linearGradient id="mtb-hero-sky" x2="0" y2="1"><stop stop-color="#fb7644"/><stop offset=".58" stop-color="#ffc77e"/><stop offset="1" stop-color="#eb9a68"/></linearGradient>
    <linearGradient id="mtb-hero-bay" x2=".1" y2="1"><stop stop-color="#74ad9e"/><stop offset=".7" stop-color="#10716f"/><stop offset="1" stop-color="#074c4b"/></linearGradient><filter id="mtb-hero-grain"><feTurbulence baseFrequency=".78" numOctaves="3" stitchTiles="stitch"/></filter></defs>
<path d="M0 0h240v240H0z" fill="url(#mtb-hero-sky)"/><circle cx="145" cy="97" r="50" fill="#fff1b0"/>
<path fill="#ffdb9a" d="M0 68q18-1 35-9t33-6l35 1-30 2q-10 3-27 7L0 70M240 39q-30-1-42 3l-25 2 47-1 20-2"/>
<path fill="#d58458" d="M0 93l20-5 24 6 17-1 28 12 14-5 18 5 17 14 18 3 36-27 48-6v69H0"/>
<path fill="#837456" d="M0 90l19 1 17 12 14 2 18 13 37 3 26 10 41-14 23-20 22-5 23-12v63H0"/>
<path fill="#3f6455" d="M0 82l27 8 6 6 19 17 11 2 13 11 36 6 10 5H0M240 93l-19 6-5 10-20 6-19 13-22 4-8 6h93"/>
<path fill="url(#mtb-hero-bay)" d="M0 134h240v106H0z"/>
<path fill="#ffc37e" d="M132 135h34l-10 4-1 1-20 1 28 1-28 4h21l-1 3-15 2 28 2-39 1 28 3-6 1-18 1 32 3-48 2 38 3-17 4 11 1-14 2 31 1-30 3-8 1 22 2-36 2-6 3h32l26 3-39 2-17 3 47-1-6 3-39 3 21 2-6 2-20-1-26 2 43-7-36-2 46-7-33 1 23-6-16-2 29-3-24-4 19-5-18-2 37-1-34-6 20-4-6-4 11-6-10-6 13-2z"/>
<g stroke="#f9dda9" opacity=".85" stroke-width=".9">
    <path d="M52 147h64m-12 4h50m18 4h30m-36 16h42m-107 1H65m46 8H73m27 11H52m40 3H58m95 8h34m-69 14h38M84 217h12m-3-4h34m-41 10h40M78 165h31m-18 1h9m94-19h39"/></g>
<path fill="#103e3c" d="M0 103l28 11 9 10 20 6 21 14H39l19 7-58 7M240 111l-21 9-14 14-35 6 70 2M0 226l52-18 21 10 24 2 25 20H0M240 186l-22 10-16 16-22 10-36 18h96"/>
<g fill="#062c2b">${[[-3,242,1.03],[7,239,1.35],[20,238,0.8],[32,236,0.64],[46,232,0.49],[54,235,0.64],[65,244,0.34],[82,245,0.23],[235,237,0.84],[226,240,0.61],[213,250,0.58],[188,242,0.28],[201,244,0.44],[218,239,0.65]].map(([x,y,s])=>
    `<path transform="translate(${x} ${y}) scale(${s})" d="M0-100L-6-71-3-73-12-51-6-53-16-30-8-33-21 0H19L10-33 16-30 7-55 12-51 4-76 6-71Z"/>`).join("")}</g>
<g fill="none" stroke="#203d36" stroke-width="1.6">
    <path d="M57 43q8 0 12 4 3-7 13-10m-33 18 6 2q1-4 6-6m18-1 6 2 5-6"/></g>
<g transform="translate(146 167)">
    <path d="M-7 6h42l-7 7H0Z" fill="#132e29"/>
    <path d="M1 6V0h24v6m-19-6v-4h12v4" fill="#fff3cc"/>
    <path d="M7 0h11v-3H7" fill="#194442"/>
    <path stroke="#a24b20" stroke-width="3" stroke-dasharray="2 2" d="M3 3h21"/>
    <path d="M10-4v-5" stroke="#163d35"/></g>
<path fill="#fdf2c2" d="M138 177l-29 4 37-2-3-1z"/>
    <path fill="#fff" filter="url(#mtb-hero-grain)" opacity=".20" class="mtb-grain" d="M0 0h240v240H0z"/></svg>
    <div class="mtb-song"><strong>Ferry Lights</strong></div>
    <div class="mtb-muted">Mira Voss</div>
    <div class="mtb-bar"></div>
    <div class="mtb-timing"><span>1:23</span><span>3:18</span></div>
    <div class="mtb-playbar">
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M6 5v14M18 6L9 12l9 6Z"/></svg>
    <svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="20" fill="#133a33"/>
    <path d="M16 13v14m8 0V13" stroke="white" stroke-width="3.5"/></svg>
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M18 5v14M6 6l9 6-9 6Z"/></svg></div></div></div>
<div class="mtb-phone mtb-notes">
    <div class="mtb-screen">
    <div class="mtb-status">9:41 <svg aria-hidden="true" viewBox="0 0 39 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M1 9V8M4 9V6M7 9V4M10 9V2 M14 4Q18 1 22 4M16 6Q18 4 20 6M18 8V8.5 M26 3h10v6H26ZM38 5V7M28 6h6"/></svg></div>
    <div class="mtb-phnav"><span class="mtb-notes-nav">
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M15 5l-7 7 7 7"/></svg> Notes</span>
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M12 2a10 10 0 1 0 .01 0M7 12h.15m4.9 0h.15m4.9 0h.15"/></svg></div>
    <div class="mtb-title">${empty?"Notes":"Now Playing"}</div>
    <div class="mtb-date">${empty?(zh?"没有新笔记":"No new notes"):"Today &nbsp; 9:41 AM"}</div>
    <div class="mtb-paper"><span class="mtb-note" >${wrong?"Mira Voss":empty?"":"Ferry Lights"}</span></div>
    <div class="mtb-tools">
    <svg aria-hidden="true" viewBox="0 0 155 25" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M4 6h14M11 6v14m10 0 5-14 6 14m-8-5h6 M53 8a3 3 0 1 0 .01 0m7 3h11m-11 6h11m-18-3a3 3 0 1 0 .01 0 M92 7h18v14H92ZM98 7v14m6-14v14m-12-9h18m-18 4h18 M133 15l12-12 5 5-12 12-7 1zM143 6l4 4"/></svg></div></div>
    <div class="mtb-extra" ${stage===3?"":"hidden"}><b>Now Playing</b><br>Ferry Lights</div></div>
<svg color="#006958" class="mtb-arrow" viewBox="0 0 630 540" fill="none">
    <path d="${route}" stroke="#fffef9" stroke-width="8"/>
    <path d="${route}" stroke="currentColor" stroke-width="3.6" stroke-linecap="round" stroke-dasharray="7 7"/><circle cx="${wrong?162:207}" cy="${wrong?334:308}" r="5" fill="currentColor"/>
    <path d="m367 226 10 12-16 4" stroke="currentColor" stroke-width="3.8" stroke-linejoin="round" stroke-linecap="round"/></svg>
<div class="mtb-source"><b></b> MAI-Gym</div>
    <div class="mtb-source mtb-second"><b></b> MobileGym++</div>`:sceneIllustration(id, stage, zh)
  return `<div class="mtb-art ${id==='diary'?(wrong?'mtb-wrong':empty?'mtb-empty':''):''}">${backdrop}${illustration}</div>`
}

// Illustrate the two checkouts and two views of SMS Tables. Each stage
// summarizes the corresponding recorded check, using the synthetic fixtures.
function sceneIllustration(id, stage, zh) {
  const shop = id === 'prices'
  const prefix = shop ? 'mtb-checkout' : 'mtb-inbox'
  const ink = '#142d2b', muted = '#596663', green = '#006858', red = '#af3517'
  const t = (cn, en) => zh ? cn : en
  const paint = name => `url(#${prefix}-${name})`
  const box = (x,y,w,h,r,color) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${color}"/>`
  const text = (x,y,label,size=13,color=ink,weight=500,anchor='start') =>
    `<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" fill="${color}">${label}</text>`
  const center = (x,y,label,size,color,weight) => text(x,y,label,size,color,weight,'middle')
  const grad = (name,from,to) => `<linearGradient id="${prefix}-${name}" x2="0" y2="1">
    <stop stop-color="${from}"/><stop offset="1" stop-color="${to}"/></linearGradient>`
  const defs = `<defs>
    <filter id="${prefix}-shadow" x="-45%" y="-30%" width="200%" height="180%">
      <feDropShadow dy="14" stdDeviation="12" flood-color="#1c352e" flood-opacity=".23"/>
    </filter>
    ${grad('body','#828e8b','#192726')}
    ${grad('left',shop?'#ffddb3':'#e1d9fb','#fffcf6')}
    ${grad('right',shop?'#ffd1cb':'#bfe8d6','#fffefa')}
    ${grad('glass','#101e2a','#538b93')}
  </defs>`

  function phone(right, title, body, caption) {
    const side = right?'right':'left'
    const position = right?'translate(357 89) rotate(5 106 203)':'translate(64 43) rotate(-6 106 203)'
    return `<g transform="${position}">
      <rect x="-1" y="-1" width="214" height="411" rx="36" fill="${paint('body')}" filter="${paint('shadow')}"/>
      ${box(0,0,212,406,35,'#172624')}${box(6,6,200,394,30,paint(side))}
      ${text(24,26,'9:41',10,ink,700)}<circle cx="106" cy="21" r="4"/>
      <path d="M160 24v-1m3 1v-3m3 3v-5m4 2q3-3 6 0m-4 2h2m6-3h8v4h-8Z" fill="none" stroke="${ink}" stroke-width="1.6"/>
      <path d="M29 44l-6 6 6 6m146-6h.2m5 0h.2m5 0h.2" fill="none" stroke="${ink}" stroke-width="2.2" stroke-linecap="round"/>
      ${center(106,55,title,16,ink,700)}${body}
      ${box(76,387,60,3,2,ink)}
    </g>
    <g transform="translate(${right?463:170} ${right?530:490})">
      <circle cx="${zh&&!shop?-43:-58}" cy="-4" r="4" fill="${right?'#dc7132':green}"/>
      ${center(5,0,caption,13,ink,650)}
    </g>`
  }

  function checkout(jd) {
    const pink = jd && stage===1
    const applied = jd && stage===3
    const total = jd ? (pink?'5,299':applied?'5,599':'5,799') : '5,699'
    const color = jd?'#b82630':'#a63c00'
    const coupon = !jd?t('无可用券','None'):pink?t('未满门槛','Ineligible'):applied?'− ¥200':t('未使用','Unused')
    const variant = pink?t('粉色','Pink'):t('黑色','Black')
    const product = `<g transform="translate(106 126)">
      <ellipse cy="47" rx="62" ry="5" fill="#352a22" opacity=".12"/>
      <g transform="translate(-44 -52) rotate(-10 26 50)">
        <rect width="52" height="102" rx="11" fill="${pink?'#ffc1cd':'#373c43'}" stroke="${pink?'#cc7389':'#191a1d'}" stroke-width="2"/>
        ${box(4,4,19,36,10,pink?'#e799ae':'#242629')}
        ${[14,30].map(y=>`<circle cx="13" cy="${y}" r="7" stroke="#7a8189" fill="#0b1721"/><circle cx="15" cy="${y-2}" r="2" fill="#8ab8cf" opacity=".7"/>`).join('')}
        <circle cx="30" cy="22" r="3" fill="#fff1cf"/>
      </g>
      <g transform="translate(-8 -49) rotate(9 26 50)">
        <rect width="53" height="102" rx="11" fill="${paint('glass')}" stroke="#151c20" stroke-width="3"/>
        <path d="M2 32q40 18 49-14v32Q20 74 2 56Z" fill="#68b9bd"/>
        <path d="M2 48q18 10 49-8v31Q15 80 2 48" fill="#f2af81"/>
        <circle cx="16" cy="27" r="8" fill="#ffe5a8"/>
        ${box(18,4,17,4,2,'#101817')}
      </g>
    </g>`
    const priceLine = (y,key,value,fg=ink) =>
      text(28,y,key,12,muted)+text(185,y,value,13,fg,650,'end')
    const body = `${product}${center(106,201,'iPhone 16',21,ink,700)}
      ${box(47,210,118,21,10,pink?'#ffbcca':stage===1?'#d6e2e3':'#fffaf5')}
      ${center(106,225,`256 GB  ·  ${variant}`,13,ink,600)}
      ${box(17,243,178,124,15,'#fff')}
      ${stage===0 ? `
        <path d="M94 273h24v26l-4-3-4 3-4-3-4 3-4-3-4 3ZM99 281h14m-14 6h10" stroke="${muted}" stroke-width="2.2" fill="none"/>
        ${center(106,330,t('未打开结算页','No checkout'),15,muted,600)}` : `
        ${priceLine(267,t('商品金额','Item'),'¥'+(applied?'5,799':total))}
        ${jd?box(22,277,168,25,6,applied?'#ffebcf':'#ffe6e0'):''}
        ${priceLine(294,t('优惠券','Coupon'),coupon,jd?color:muted)}
        <path d="M26 314h160" stroke="#d8dcd8" stroke-dasharray="4 3"/>
        ${text(28,345,t('合计','Total'),14,ink,650)}
        ${text(185,346,'¥'+total,24,color,700,'end')}`}`
    return phone(jd,jd?t('京东','JD.com'):t('淘宝','Taobao'),body,'MobileGym++')
  }

  function alerts(table) {
    const duplicate = stage===1, empty = stage===0
    const count = [0,2,4,6,8][stage]
    const rows = empty ? [] : duplicate?[0,0]:stage===4?[0,1]:[0]
    const entries = [
      ['16:30',t('青麓书店','Bookshop'),'48.70','CB190045'],
      ['17:50',t('海石咖啡','Café'),'12.30','CB190046']
    ]
    const accent = table?green:'#634595'
    const icon = table?
      `<path d="M84 85h44v35H84zM84 97h44m-44 12h44m-30-12v23m16-23v23" stroke="#fff" fill="none" stroke-width="3"/>` :
      `${box(80,86,52,35,4,'#fffdfa')}<path d="M80 89l26 19 26-19" stroke="${accent}" fill="none" stroke-width="3"/>
       <circle cx="130" cy="85" r="13" fill="#f6ba61"/>${center(130,90,count,15,ink,700)}`
    const item = (entry,i) => {
      const [time,merchant,amount,tx] = entries[entry]
      const repeat = duplicate && i
      const y = 214 + 55*i
      return table?
        `${box(20,y,172,47,7,repeat?'#ffe4d7':'#f0f7f4')}
         ${text(24,y+29,time,12)}
         ${center(102,y+29,merchant,12)}
         ${text(186,y+30,'¥'+amount,13,repeat?red:green,700,'end')}` :
        `${box(20,y,172,47,8,'#f5f2fd')}
         ${text(28,y+18,repeat?t('补发通知','Resent'):merchant,13,ink,650)}
         ${text(184,y+18,'−¥'+amount,13,accent,700,'end')}
         ${box(27,y+24,68,17,3,duplicate?'#ffceb5':'#fee6a5')}
         ${text(30,y+37,tx,12)}${text(183,y+37,time,11,muted,500,'end')}`
    }
    const countLabel = table ? t('交易明细','Transactions') : 'City Bank'
    const info = table ? (duplicate?t('重复入账','Duplicate row'):empty?t('暂无记录','No entries'):t('共 '+rows.length+' 笔',rows.length===1?'1 entry':'2 entries')) :
      [t('仅启用规则','Rule enabled'),t('同一笔交易','Same transaction'),t('一笔扣款','One debit'),t('同一笔通知三次','Three matching alerts'),t('其中三条重复','Three duplicates')][stage]
    const body = `<circle cx="106" cy="103" r="36" fill="${accent}"/>${icon}
      ${center(106,166,countLabel,20,ink,700)}${box(15,180,182,185,13,'#fff')}
      ${table ? text(26,203,t('时间','Time'),11,muted)+center(102,203,t('商家','Merchant'),11,muted)+text(186,203,t('金额','Amount'),11,muted,500,'end')
        :center(106,203,t('按'+(duplicate?'短信原文':'交易号')+'去重',duplicate?'Match message text':'Match transaction ID'),13,accent,600)}
      ${empty ? `<path d="M39 233h134m-134 23h134m-134 23h134" fill="none" stroke="#eceeeb" stroke-width="5"/>
        ${center(106,306,table?'—':t('未收到新短信','No new messages'),13,muted)}` : rows.map(item).join('')}
      ${center(106,346,info,14,duplicate?red:accent,650)}`
    return phone(table,table?t('表格','Table'):t('收件箱','Inbox'),body,t('行信','SMS Tables'))
  }

  const wrong = stage===1 || stage===0 || shop && stage===2
  const color = wrong?red:green
  const link = shop ? `
    <path d="M270 372Q317 369 360 413" fill="none" stroke="${color}" stroke-width="3" stroke-dasharray="6 6"/>
    <circle cx="316" cy="381" r="22" fill="#fffdf5" stroke="${color}" stroke-width="2"/>
    ${center(316,390,['?','≠','&lt;','&gt;'][stage],28,color,700)}` : messageLink()
  function messageLink() {
    return stage===0 ? '' : `<path d="M262 282C308 275 311 342 365 316" fill="none"
      stroke="${color}" stroke-width="3.5" stroke-dasharray="7 6"/>
      <path d="M350 311l15 5-6 14" fill="none" stroke="${color}" stroke-width="4" stroke-linecap="round"/>
      <circle cx="262" cy="282" r="5" fill="${color}"/>`
  }
  const draw = shop?checkout:alerts
  return `<svg viewBox="0 0 630 540" width="100%" height="100%" aria-hidden="true"
    font-family="Arial, 'PingFang SC', sans-serif" stroke-linejoin="round">
    ${defs}${draw(false)}${draw(true)}${link}</svg>`
}


// The four labels correspond to catalog entries, not to one recorded task.
function bridgeInventory(zh) {
  const sources=['MAI-Gym','ScaleWoB','MobileGym++','DigiWorld']
  const apps=zh?['音乐','淘宝','笔记','邮件']:['Music','Taobao','Notes','Email']
  const icons=[
    '<path d="M9 24V8l16-4v16M9 13l16-4"/><circle cx="6" cy="24" r="3"/><circle cx="22" cy="20" r="3"/>',
    '<path d="M6 10h20l2 18H4zM11 14V9a5 5 0 0 1 10 0v5"/>',
    '<path d="M8 6h17v21H8zM5 11h5M5 16h5M5 21h5M14 12h7M14 17h5"/>',
    '<path d="M3 7h26v18H3zM4 9l12 9 12-9"/>'
  ]
  const colors=['#8251aa','#cb591d','#b3811b','#157a82']
  return `<svg viewBox="0 0 610 390">
    <defs><pattern id="bridge-dots" width="17" height="17" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="1" fill="#b6c6b9"/></pattern></defs>
    <ellipse cx="305" cy="199" rx="272" ry="187" fill="url(#bridge-dots)"/>
    <rect x="199" y="21" width="212" height="354" rx="36" fill="#193633"/>
    <rect x="206" y="28" width="198" height="340" rx="30" fill="#c4e5d9"/>
    <circle cx="305" cy="43" r="4" fill="#16312e"/>
    <path d="M207 230Q228 180 287 228T404 236V337A30 30 0 0 1 374 368H236A30 30 0 0 1 206 337Z" fill="#91c9bb"/>
    <path d="M206 297 Q264 334 320 290T404 291V337A30 30 0 0 1 374 368H236A30 30 0 0 1 206 337Z" fill="#5ba293"/>
    <rect x="275" y="354" width="60" height="4" rx="2" fill="#233c35"/>
    ${sources.map((source,i)=>{
      const x=i%2?347:263, y=i<2?130:226, p=i%2?515:95
      const from=i%2?p-73:p+73, to=i%2?x+25:x-25, row=y+(i<2?-28:50)
      return `<path d="M${from} ${row} C${(from+to)/2} ${row} ${(from+to)/2} ${y} ${to} ${y}" fill="none" stroke="${colors[i]}" stroke-width="2.6" stroke-dasharray="5 4"/>
        <rect x="${p-78}" y="${row-24}" width="156" height="48" rx="14" fill="#fffef9" stroke="#bccfc5"/>
        <text x="${p}" y="${row+6}" fill="#193633" text-anchor="middle" font-size="18" font-weight="600">${source}</text>
        <rect x="${x-26}" y="${y-26}" width="52" height="52" rx="15" fill="${colors[i]}"/>
        <g transform="translate(${x-16} ${y-16})" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">${icons[i]}</g>
        <text x="${x}" y="${y+45}" fill="#183730" text-anchor="middle" font-size="15" font-weight="620">${apps[i]}</text>`
    }).join('')}
  </svg>`
}

// Keep the layer diagrams free of global IDs. A wide view uses a sticky copy.
function bridgeLayer(i,zh) {
  const t=(en,cn)=>zh?cn:en
  const chip=(label,color)=>`<b class="step-icon ${color}">${label}</b>`
  const title=[['MAI-Gym','MobileGym++'],['Taobao','JD'],[t('Before','修复前'),t('After','修复后')],['JD',t('Saved evidence','保存的证据')],['City Bank',t('SMS Tables','行信')]][i]
  const model=`<div class="mini-phone"><i></i><i></i></div><b>iPhone 16</b><small>256 GB · ${t('Black','黑色')}</small>`
  const checkout=fixed=>`<strong>¥5,699</strong><div class="mini-cta ${fixed?'fixed':''}">${t('Checkout','去结算')}</div>`
  const receipt=t('Debit alert','扣款通知')
  const pair=[
    [`${chip('♫','purple')}<b>Sonora Music</b><mark>Ferry Lights</mark>`,
     `${chip('✎','ochre')}<b>Now Playing</b><mark>Ferry Lights</mark>`],
    [model,model],
    [checkout(false),checkout(true)],
    [`<small>${t('List price','商品金额')} &nbsp; ¥5,799</small><small>${t('Coupon','优惠券')} &nbsp; −¥200</small><strong>¥5,599</strong>`,
     `<small>${t('Coupon applied','已使用优惠券')} ✓</small><mark>¥5,599</mark>`],
    [`<small>${receipt} #01</small><small>${receipt} #01</small><small>${receipt} #02</small>`,
     `<b>${t('Two entries','两条记录')}</b><mark>#01 &nbsp; #02</mark>`]
  ][i]
  const captions=[t('Same title, two apps','同一首歌，两个应用'),t('Match model, color and storage','对齐型号、颜色和容量'),
    t('Restore button contrast','修复按钮对比度'),t('Capture the final price','记录用券后的价格'),t('One row per transaction ID','按交易号去重')]

  return `<div class="layer-panel layer-${i}">
    <div class="intro-kicker">L${i} &nbsp; / &nbsp; ${captions[i]}</div>
    <div class="layer-pair">
      ${pair.map((body,j)=>`<div><div class="layer-window">${body}</div><span>${title[j]}</span></div>`).join(`<i>${i===1?'=':'→'}</i>`)}
    </div></div>`
}
