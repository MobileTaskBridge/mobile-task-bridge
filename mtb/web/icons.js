'use strict'
const $ = selector => document.querySelector(selector)
const esc = x => String(x ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c])
const paths = {
  sliders:'M4 7h6m4 0h6M4 17h10m4 0h2M10 4v6m7 4v6',
  bookmark:'M5 3h14v18l-7-5-7 5z',
  upload:'M12 16V3M7 8l5-5 5 5M4 15v5h16v-5',
  gear:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8m-2-5h4l.5 2 2 .8 2-.8 2 3-1 2 .5 2-.5 2 1 2-2 3-2-.8-2 .8-.5 2h-4l-.5-2-2-.8-2 .8-2-3 1-2-.5-2 .5-2-1-2 2-3 2 .8 2-.8z',
  grid:'M3.5 3.5h6.7v6.7H3.5z M13.8 3.5h6.7v6.7h-6.7z M3.5 13.8h6.7v6.7H3.5z M13.8 13.8h6.7v6.7h-6.7z',
  layers:'m2.5 7 9.5-5 9.5 5L12 12z M2.5 12l9.5 5 9.5-5 M2.5 17l9.5 5 9.5-5',
  stack:'m12 2 9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 22V12 M7.5 4.5l9 5',
  search:'M18 10.5a7.5 7.5 0 1 0-15 0 7.5 7.5 0 0 0 15 0z M16 16l5 5',
  message:'M4 4h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H9l-6 4V5a1 1 0 0 1 1-1z M7 9h10 M7 13h6',
  terminal:'M3 3.5h18v17H3z M7 8l4 4-4 4 M13 16h4',
  download:'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5',
  plus:'M12 5v14M5 12h14', close:'M6 6l12 12M6 18 18 6', check:'m4 12 5 5L20 6',
  up:'m5 15 7-7 7 7', down:'m5 9 7 7 7-7', next:'m9 5 7 7-7 7', arrow:'M3 12h17m-7-7 7 7-7 7',
  link:'M7 17 19 5M7 5h12v12', copy:'M9 9h11v12H9zM15 5V3H4v12h1',
  info:'M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0zM12 11v5m0-9v.5',
  code:'M7 6l-5 6 5 6 M17 6l5 6-5 6 M14 3l-4 18',
  file:'M5 2h9l5 5v15H5z M14 2v6h5 M8.5 12h7m-7 4H14',
  phone:'M6 2.5h12v19H6z M10.5 18h3',
  star:'M12 2l2.5 7 7 2.5-7 2.5-2.5 7-2.5-7-7-2.5 7-2.5z',
}
function icon(key, size=17) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[key]}"/></svg>`
}


// Illustrative local glyphs. The catalog never fetches icons remotely.
const badges = {
  '支付宝':['#147cff','支'], '淘宝':['#ff611c','淘'], '京东':['#e82c35','京'],
  '美团':['#ffce34','美','#492600'], '美团外卖':['#ffce34','外','#492600'],
  '哔哩哔哩':['#f2779b','B'], '小红书':['#fa284d','小红书'],
  'Slack':['#69235a','S'], '网易云音乐':['#e72c35','♫'], '高德地图':['#3c88ec','➤'],
  'WPS':['#d92e36','W'], '微信读书':['#3773eb','读'], '铁路12306':['#1879bb','铁'],
  '淘宝闪购':['#f35c15','闪'], '大众点评':['#f87437','评'], '闲鱼':['#ffdb28','鱼','#3a2a10'],
  'QQ':['#2977e8','Q'], '微博':['#e85e27','微'], 'BOSS直聘':['#00a99d','B'],
  'Spotify':['#1bb45f','♫','#0a2621'], 'YouTube':['#e93133','▶'], 'Zoom':['#3875ef','Z'],
  'X':['#15171a','X'], '抖音':['#1c1e24','♪'], 'Gmail':['#faefe8','M','#bd3024']
}
const colored = {
  '微信':`<rect width="40" height="40" rx="11" fill="#13b963"/><path fill="white" d="M13 27 8 30l1.5-5A9.5 9.5 0 0 1 5 17c0-5.5 5-10 11.6-10 5.9 0 11 3.9 11.5 8.5C19.8 14 14 19 14.6 27z"/><circle cx="13" cy="15" r="1.5"/><circle cx="21" cy="15" r="1.5"/><path d="M26 16.6c5.3 0 9.6 3.5 9.6 8.1 0 2.5-1.3 4.6-3.6 6.3l.8 3.5-3.8-2c-6.7 1.6-12.8-2-12.8-7.8 0-4.6 4.4-8.1 9.8-8.1" fill="white"/><circle cx="23" cy="23" r="1.2"/><circle cx="29.5" cy="23" r="1.2"/>`,
  'Amazon':`<rect width="40" height="40" rx="11" fill="#202f43"/><text fill="#fff" x="19.5" y="25.5" font-size="29" font-family="Georgia,serif" text-anchor="middle" font-weight="bold">a</text><path d="M8 27.5Q18 35 30 28M27 27l5 .1-1.5 4" fill="none" stroke="#ffac3e" stroke-width="2.2" stroke-linecap="round"/>`,
  'Sonora Music':`<rect width="40" height="40" rx="11" fill="#6537bb"/><path d="M8 19v4m6-10v14m6-19v23m6-17v13m6-10v5" stroke="#f0d7ff" stroke-width="3.3" stroke-linecap="round"/>`,
  'Music':`<rect width="40" height="40" rx="11" fill="#172622"/><path d="M15 28V13l16-4v16M15 18l16-4" stroke-width="3" stroke="#59e39e" fill="none"/><g fill="#59e39e"><ellipse cx="11.7" cy="28" rx="5" ry="4.1"/><ellipse cx="27.5" cy="25" rx="5" ry="4.1"/></g>`
}
function badge(name, size=40) {
  const colors = ['#4971bf','#9b5943','#3b757a','#7766ae','#467053','#b06347','#785c87']
  const [bg, mark, fg='white'] = badges[name] || [colors[Array.from(name).reduce((n,x) => n+x.codePointAt(0),0)%colors.length], Array.from(name)[0].toUpperCase()]
  const content = colored[name] || `<rect width="40" height="40" rx="11" fill="${bg}"/><text x="20" y="21.5" fill="${fg}" text-anchor="middle" dominant-baseline="middle" font-size="${mark.length>2?11:22}" font-weight="700">${esc(mark)}</text>`
  return `<svg aria-hidden="true" class="badge" viewBox="0 0 40 40" width="${size}" height="${size}" fill="#199b56">${content}</svg>`
}
const illustration = `<svg class="empty-art" viewBox="0 0 260 152" aria-hidden="true">
  <defs><pattern id="dots" width="13" height="13" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".95" fill="#c9dbd7"/></pattern><radialGradient id="fade"><stop stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient><mask id="edge"><rect width="260" height="152" fill="url(#fade)"/></mask></defs>
  <rect width="260" height="152" fill="url(#dots)" mask="url(#edge)"/>
  <g fill="none" stroke="#aacdc0" stroke-width="1.3" stroke-dasharray="4 4">
   <path d="M67 53H46q-8 0-8 8v30q0 8 8 8h60M159 61h52q8 0 8 8v27q0 8-8 8h-45"/>
  </g>
  <g transform="rotate(9 134 74)"><rect x="106" y="17" width="69" height="119" rx="14" fill="#d9ece5" stroke="#80b4a8" stroke-width="1.7"/><rect x="101" y="14" width="69" height="119" rx="14" fill="white" stroke="#34796d" stroke-width="2"/>
  <path d="M128 22h15m-15 103h15" stroke="#96b8b1" stroke-width="3" stroke-linecap="round"/>
  <g fill="#f4faf8" stroke="#bed6ce" stroke-dasharray="3 2" stroke-width="1.25">
    <rect x="110" y="35" width="22" height="22" rx="6"/><rect x="139" y="35" width="22" height="22" rx="6"/>
    <rect x="110" y="65" width="22" height="22" rx="6"/><rect x="139" y="65" width="22" height="22" rx="6"/>
  </g></g>
  <g transform="rotate(-10 82 65)"><rect x="61" y="44" width="42" height="42" rx="12" fill="#d4efe5"/><rect x="60" y="41" width="42" height="42" rx="12" fill="#10856e"/><path stroke="white" stroke-width="3.2" stroke-linecap="round" d="M71 62h20m-10-10v20"/></g>
  <g transform="rotate(12 180 93)"><rect x="166" y="83" width="32" height="32" rx="8" fill="#f6d9a0"/><rect x="165" y="80" width="32" height="32" rx="8" fill="#fff3d8" stroke="#d29b3f" stroke-width="1.4"/><path d="m173 96 8-5 8 5-8 5zM173 101l8 5 8-5" fill="none" stroke="#be862b" stroke-width="1.9"/></g>
  <path d="M197 31v12m-6-6h12M76 106v8m-4-4h8" stroke="#82b6a7" stroke-width="2" stroke-linecap="round"/>
</svg>`
