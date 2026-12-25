'use strict'

// Original diagrams, not screenshots. Checkpoint indices follow mtb/data/cases.json.
// These helpers only interpolate fixed art, labels and stage numbers.
function bridgeScene(id, stage, zh) {
  const pickup=id==='pickup-two', diary=id==='diary'
  const empty=diary&&stage===0, wrong=diary&&stage===1
  const codes=['4-208','7-316']
  const note=stage===3?codes[0]:stage===2?codes.slice().reverse().join(' '):codes.join(' ')
  const t=(en,cn)=>zh?cn:en
  const status=`<div class="mtb-status">9:41 <svg aria-hidden="true" viewBox="0 0 39 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M1 9V8M4 9V6M7 9V4M10 9V2 M14 4Q18 1 22 4M16 6Q18 4 20 6M18 8V8.5 M26 3h10v6H26ZM38 5V7M28 6h6"/></svg></div>
`
  const parcel=`<svg viewBox="0 0 80 80" aria-hidden="true">
    <path fill="#f4ae56" d="M6 21 39 5l35 15-34 18Z"/>
    <path fill="#ffcd85" d="M6 21v37l34 18V38Z"/><path fill="#d68535" d="M40 76V38l34-18v37Z"/>
    <path fill="#fff0c9" d="m20 14 8-4 34 16v16l-8 4V30Z"/>
    <path fill="#fff9e6" d="m11 41 18 9v14l-18-9Z"/><path fill="none" stroke="#895438" stroke-width="2" d="m14 47 11 6m-11-2 7 4"/>
  </svg>`
  const parcels=`<div class="mtb-phone mtb-cainiao"><div class="mtb-screen">
    ${status}
    <div class="parcel-head"><b>${t('Cainiao','菜鸟')}</b><span>＋　⋯</span></div>
    <div class="parcel-inbox"><span>${t('To pick up','待取包裹')}</span><b>12</b>${parcel}</div>
    ${codes.map((code,i)=>`<div class="parcel-item">
      <b>${i?t('Parcel locker','自提柜'):t('Pickup station','菜鸟驿站')}</b>
      <div>${t('Pickup code','取件码')}<strong>${code}</strong></div>
    </div>`).join('')}
    <div class="parcel-more">${t('All parcels','查看全部包裹')} ›</div>
  </div></div>`
  const player=`<div class="mtb-phone mtb-music"><div class="mtb-screen">
    ${status}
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
`
  const editor=`<div class="mtb-phone mtb-notes"><div class="mtb-screen">
    ${status}
    <div class="mtb-phnav"><span class="mtb-notes-nav">
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M15 5l-7 7 7 7"/></svg> ${t("Notes","笔记")}</span>
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M12 2a10 10 0 1 0 .01 0M7 12h.15m4.9 0h.15m4.9 0h.15"/></svg></div>
    <div class="mtb-title">${pickup?(stage===0?`<span>${t("Title","标题")}</span>`:"Pickup"):empty?"Notes":"Now Playing"}</div>
    <div class="mtb-date">${empty?(zh?"没有新笔记":"No new notes"):t("Today &nbsp; 9:41 AM","今天 &nbsp; 上午 9:41")}</div>
    <div class="mtb-paper"><span class="mtb-note" >${pickup?note:wrong?"Mira Voss":empty?"":"Ferry Lights"}</span></div>
    <div class="mtb-tools">
    <svg aria-hidden="true" viewBox="0 0 155 25" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M4 6h14M11 6v14m10 0 5-14 6 14m-8-5h6 M53 8a3 3 0 1 0 .01 0m7 3h11m-11 6h11m-18-3a3 3 0 1 0 .01 0 M92 7h18v14H92ZM98 7v14m6-14v14m-12-9h18m-18 4h18 M133 15l12-12 5 5-12 12-7 1zM143 6l4 4"/></svg></div></div>
    <div class="mtb-extra" ${diary&&stage===3?"":"hidden"}><b>Now Playing</b><br>Ferry Lights</div></div>
`
  const illustration=pickup?parcels+editor:diary?player+editor:sceneIllustration(id,stage,zh)
  const connector=id==='prices'?['?','≠','&lt;','&gt;'][stage]:'→'
  return `<div class="mtb-art ${wrong?'mtb-wrong':empty?'mtb-empty':''}">
    ${illustration}<span class="mtb-connector">${connector}</span></div>`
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

  function phone(right, title, body) {
    const side = right?'right':'left'
    const position = right?'translate(349 20)':'translate(69 20)'
    return `<g transform="${position}">
      <rect x="-1" y="-1" width="214" height="411" rx="36" fill="${paint('body')}" filter="${paint('shadow')}"/>
      ${box(0,0,212,406,35,'#172624')}${box(6,6,200,394,30,paint(side))}
      ${text(24,26,'9:41',10,ink,700)}<circle cx="106" cy="21" r="4"/>
      <path d="M160 24v-1m3 1v-3m3 3v-5m4 2q3-3 6 0m-4 2h2m6-3h8v4h-8Z" fill="none" stroke="${ink}" stroke-width="1.6"/>
      <path d="M29 44l-6 6 6 6m146-6h.2m5 0h.2m5 0h.2" fill="none" stroke="${ink}" stroke-width="2.2" stroke-linecap="round"/>
      ${center(106,55,title,16,ink,700)}${body}
      ${box(76,387,60,3,2,ink)}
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
    return phone(jd,jd?t('京东','JD.com'):t('淘宝','Taobao'),body)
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
    return phone(table,table?t('表格','Table'):t('收件箱','Inbox'),body)
  }

  const draw = shop?checkout:alerts
  return `<svg viewBox="0 0 630 450" width="100%" height="100%" aria-hidden="true"
    font-family="Arial, 'PingFang SC', sans-serif" stroke-linejoin="round">
    ${defs}${draw(false)}${draw(true)}</svg>`
}


// Keep the layer diagrams free of global IDs. A wide view uses a sticky copy.
function bridgeLayer(i,zh) {
  const t=(en,cn)=>zh?cn:en
  const title=[['ScaleWoB','MobileGym++'],[t('Taobao','淘宝'),t('JD','京东')],[t('Before','修复前'),t('After','修复后')],[t('JD','京东'),t('Saved evidence','保存的证据')],['City Bank',t('SMS Tables','行信')]][i]
  const model=`<div class="mini-phone"><i></i><i></i></div><b>iPhone 16</b><small>256 GB · ${t('Black','黑色')}</small>`
  const checkout=fixed=>`<strong>¥5,699</strong><div class="mini-cta ${fixed?'fixed':''}">${t('Checkout','去结算')}</div>`
  const receipt=t('Debit alert','扣款通知')
  const pair=[
    [`<b>${t('Cainiao','菜鸟')}</b><mark>4-208</mark><mark>7-316</mark>`,
     `<b>Pickup</b><mark>4-208 7-316</mark>`],
    [model,model],
    [checkout(false),checkout(true)],
    [`<small>${t('List price','商品金额')} &nbsp; ¥5,799</small><small>${t('Coupon','优惠券')} &nbsp; −¥200</small><strong>¥5,599</strong>`,
     `<small>${t('Coupon applied','已使用优惠券')} ✓</small><mark>¥5,599</mark>`],
    [`<small>${receipt} #01</small><small>${receipt} #01</small><small>${receipt} #02</small>`,
     `<b>${t('Two entries','两条记录')}</b><mark>#01 &nbsp; #02</mark>`]
  ][i]
  const captions=[t('Two codes, one note','两个取件码，一条笔记'),t('Match model, color and storage','对齐型号、颜色和容量'),
    t('Restore button contrast','修复按钮对比度'),t('Capture the final price','记录用券后的价格'),t('One row per transaction ID','按交易号去重')]

  return `<div class="layer-panel layer-${i}">
    <div class="intro-kicker">L${i} &nbsp; / &nbsp; ${captions[i]}</div>
    <div class="layer-pair">
      ${pair.map((body,j)=>`<div><div class="layer-window">${body}</div><span>${title[j]}</span></div>`).join(`<i>${i===1?'=':'→'}</i>`)}
    </div></div>`
}
