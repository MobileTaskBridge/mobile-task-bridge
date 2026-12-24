'use strict'
// Localized descriptions are independent of the language of the mock app and the exported task.
let params = new URLSearchParams(location.search)
let lang = params.get('lang') === 'zh' ? 'zh' : 'en'
const t = (en, zh) => lang === 'zh' ? zh : en
const appName = row => t(row.english_name, row.name)
const setupLabels = {
  plan:['Exportable','可导出'],
  verified:['Task tested','任务已验证'], catalog:['Reference only','仅收录']
}
const stageNames = {
  verified:setupLabels.verified, state:['State inspected','已读取状态'],
  planned:['Awaiting verification','待验证'], launch:['Opened','已启动'], plan:['System prompt','待系统确认'], catalog:setupLabels.catalog
}
const stageHelp = {
  verified:['At least one task passed a positive test and failed negative controls on Android. Check the exact task before reusing its evaluator.','我们在 Android 上验证过至少一项任务，判分器能区分测试中的正确和错误操作。复用前请核对任务要求。'],
  state:['The app exposed internal state. A task still needs a rule and positive and negative tests.','已能读取部分应用数据。还需根据你的任务编写判分规则，并用正确和错误的操作分别测试。'],
  planned:['You can export setup.py. This version still needs a device check.','可以导出 setup.py，尚未在设备上验证这个版本。'],
  launch:['The app opened in a test device. Its initial page may require sign-in, permissions or onboarding.','应用已在测试设备上成功打开。使用前可能还需要完成初始设置、登录或授权。'],
  plan:['The app installed, and Android showed a permission or default-app dialog. No system choice was made.','应用已安装。Android 提示授予权限或选择默认应用，测试时未作选择。'],
  catalog:['Preview or research this version and save its ID. It has no installation plan in this checkout.','可以查看预览和项目资料，也可以保存版本 ID。这个版本还没有 Android 安装方案。']
}
const categoryNames = {
  communication:['Messaging','通讯'],education:['Education','教育'],files:['Files','文件'],finance:['Finance','金融'],
  food:['Food & delivery','餐饮外卖'],health:['Health','健康'],music:['Music & audio','音乐音频'],news:['Reading & news','阅读资讯'],
  photos:['Photos & media','拍摄与媒体'],productivity:['Productivity','效率办公'],shopping:['Shopping','购物'],
  social:['Social','社交'],travel:['Travel & maps','出行地图'],utilities:['Utilities','工具'],video:['Video','视频']
}
const languages = {zh:['Chinese','中文'],en:['English','英文'],symbols:['Symbols','符号界面'],unknown:['Unknown','未知']}
const bases = {
  android:['Android screen','Android 首屏'],web:['Web interface','网页界面'],screenshot:['Published screenshot','官方截图'],
  source:['Source strings only','源码资源推断'],tag:['Regional tag only','上游地区标签推断'],unknown:['Unconfirmed','未核实']
}
const types = {mock:['Mock apps','模拟应用'],open_source:['Open source','开源应用'],system:['System apps','系统与预装']}
const linkKinds = {
  bundled:['Local preview','本地预览'],
  launcher:['Launcher','启动页'],device:['Simulator','整机预览'],project:['Project','项目资料'],screenshot:['Screenshot','截图'],
  interactive:['Open app','在线体验'],local:['Local guide','本地预览'],overview:['Overview','概览图'],list:['App list','名单'],
  novnc:['noVNC guide','noVNC 说明'],scenario:['Setup guide','场景说明'],vnc:['VNC guide','VNC 说明'],system:['System info','组件资料']
}
const roleLabels = {
  simulation:['Mock app','模拟应用'],simulated_system:['Simulated system tool','模拟系统组件'],
  device_tool:['System or preinstalled tool','系统或预装工具'],showcase:['Screenshot only','展示用截图'],
  integrated:['Integrated client','模拟系统内置的开源应用'],independent:['Independent project','独立开源项目']
}
const drivers = {
  mw_mail:['Mail APK with a synthetic inbox','邮件 APK 与合成收件箱'],
  taodian:['Local Taodian WebView','本地构建的淘店 WebView'],
  docker:['WebView with a local Docker backend','WebView 与本地 Docker 后端'],
  local_web:['Offline WebView built locally','本地打包的离线 WebView'],
  native:['Pinned Android APK','固定版本 APK'],phoneworld:['Local Kotlin build','本地 Kotlin 构建'],
  maigym:['Single-app WebView','单应用 WebView'],mobilegym:['Isolated WebView','独立 WebView'],
  digiworld:['APK with optional session','可选会话的 APK'],appsim:['Published mock APK','模拟应用 APK'],
  scale_web:['Standalone WebView','独立 WebView']
}
const readMethods = {
  mw_mail:['Check only the last outgoing message. Earlier sends and read status are unavailable.','可核对最后一封发信的收件人、主题、正文和附件名。无法核实已读状态和发送次数。'],
  taodian:['Compare quantities by SKU in the local cart. SMS and order callbacks are unavailable.','按商品规格逐一核对购物车数量。暂未接入短信及订单回调。'],
  meituan:['Check the demo account’s cart and order count in MongoDB. Delivery estimates are simulated.','从 MongoDB 读取演示账号的购物车和订单数。配送时间和距离为模拟值。'],
  gma_hmdp:['Check the demo account’s favorite shops by ID, name, area and address.',
    '按店铺编号、名称、地区和地址核对演示账号收藏的店铺。'],
  gma_mall:['Compare the delivery addresses saved on the demo account before and after the task.',
    '对比任务前后演示账号保存的收货地址。'],
  gma_travel:['Check the profile name, username and email on the same Travel account.',
    '核对同一账号的姓、名、用户名和登录邮箱。'],
  gma_xiaoshiliu:['Check the posts the account liked or saved and the people it follows.',
    '核对当前账号点赞和收藏的笔记，以及关注的用户。'],
  local_web:['The evaluator can compare the app’s saved data and action log before and after the task. Reloading the page invalidates the run.',
    '评估器能对比任务前后的应用数据和操作记录。执行期间如果页面重新加载，本轮记录就会失效。'],
  maigym:['Tasks can use app state, actions and accepted events. Original MAI tasks include their own graders.','可根据应用状态、用户操作和应用实际受理的事件判分。MAI-Gym 原题自带判分器。'],
  mobilegym:['The evaluator can check app state inside this WebView. Shared data and callbacks from other apps are unavailable. A WebView restart invalidates the run.','可以检查 WebView 中的应用状态。单独打包后，应用间的回调和共享数据不可用。若 WebView 重启，本轮结果会失效。'],
  scale_web:['The evaluator can compare app state and local storage before and after the task.','可比较任务前后的应用状态和本地存储。'],
  digiworld:['The evaluator can check data in a session backup. Creating a backup may bring the app to the foreground.','可核对会话备份中的数据。备份时可能将应用切到前台。'],
  phoneworld:['The evaluator can check the local database. Some screen content comes from bundled assets, even when the database is empty.','可核对本地数据库。数据库为空时，界面仍可能展示应用内置的内容。'],
  appsim:['The evaluator can compare files saved by the app. Unchanged sample data alone cannot confirm an action.','可比较应用保存的文件。仅凭静态样例数据无法确认用户是否执行过操作。'],
  native:['Only the visible screen of the foreground app is available. Screen text alone cannot prove a backend change.','只能核对前台应用当前可见的界面。界面文字本身无法证明后端状态发生了变化。']
}
function localName(table,key) {return table[key] ? t(...table[key]) : key || '—'}
// The five GMA adapters share one installation filter, but each has its own grader.
const installMethod = a => a.acquisition==='docker'?'docker':a.driver
function acquisition(a) {
  if(a.driver==='taodian') return 'source_build'
  if(a.acquisition==='docker') return 'docker'
  if(a.acquisition==='bundled') return 'bundled'
  if(a.driver==='scale_web'||a.acquisition==='official_freeze') return 'official_freeze'
  if(a.driver==='phoneworld'||a.acquisition==='research_source') return 'research_source'
  return a.driver?'standard':'reference'
}
const acquisitionLabels={
  source_build:['Local web build','本地网页构建'],
  docker:['Local Docker','本地 Docker'],
  bundled:['Included in project','项目自带'],
  official_freeze:['Web snapshot','网页冻结'],
  research_source:['Research build','研究版编译'],
  standard:['Automatic download','自动下载'],
  reference:['No installation plan','暂无安装方案']
}
function setupNotes(rows) {
  const methods=new Set(rows.map(acquisition))
  const notes=[]
  if(methods.has('source_build')) notes.push(t(
    'Taodian needs Node.js, npm, a JDK and the Android SDK for its first build.',
    '首次构建淘店需要 Node.js、npm、JDK 和 Android SDK。'))
  if(methods.has('docker')) notes.push(t(
    'These GMA apps need local Docker with Linux amd64 support, the Android SDK and a JDK. The first download can take several GB.',
    '这些 GMA 应用需要本机 Docker 支持 Linux amd64 容器，并安装 Android SDK 和 JDK。首次下载可能需要几 GB 空间。'))
  if(methods.has('bundled')) notes.push(t(
    'The project includes the app source. Build its APK offline with the Android SDK and a JDK.',
    '项目自带应用源码。安装 Android SDK 和 JDK 后，可以离线打包 APK。'))
  if(methods.has('official_freeze')) notes.push(t(
    'Setup downloads official ScaleWoB pages and builds one APK per app. Check that you may save the pages locally. A certificate error can block the download.',
    '脚本从 ScaleWoB 官网下载页面，每个应用单独打包。请确认有权在本地保存页面。上游证书异常可能阻止下载。'))
  if(methods.has('research_source')) notes.push(t(
    'Setup downloads the pinned PhoneWorld source and builds locally. Use it for non-commercial academic research only. Do not redistribute APKs.',
    '脚本从 PhoneWorld 官方获取固定版本源码并在本地编译。仅限非商业学术研究，请勿分发 APK。'))
  if(rows.some(a=>a.ref==='theme_store'&&a.driver==='mobilegym')) notes.push(t(
    'The first build downloads about 54 MB of theme media for non-commercial use.',
    '首次构建时还需下载约 54 MB 的主题素材，仅限非商业使用。'))
  return notes
}
function versionNotes(a) {
  const notes=[]
  const o=a.observations
  if (a.id==='mtb/sms-tables') notes.push(t(
    'SMS Tables simulates incoming messages. It cannot read your phone’s SMS inbox. Refreshing the preview clears its data.',
    '行信使用模拟来信，不会读取手机短信。刷新预览页会清除预览数据。'))
  if (a.rolling_download) notes.push(t('The official URL is updated in place. Cache this APK now. A later file with a different hash will be rejected.','官方可能会替换同一下载地址下的 APK。建议提前缓存。若文件校验值与预期不符，脚本会停止运行。'))
  if (a.driver==='scale_web' && a.ref==='spotify') notes.push(t(
    'The original Spotify task script has a syntax error. Check app state for a custom rule.',
    'Spotify 上游任务脚本有语法错误，可按应用状态编写自定义规则。'))
  if (a.driver==='phoneworld') {
    if(a.eager_database) notes.push(t('The research build opens its own database at launch to provide an initial schema.','研究版会在启动时创建数据库，以便读取初始表结构。'))
    if(a.animation_compatibility) notes.push(t('The local build omits incompatible animation debug labels.','临时构建副本移除了不兼容的动画调试标签。'))
    if(o?.counts&&!Object.values(o.counts).some(Boolean)) notes.push(t('All app tables are empty at first launch.','首次启动时业务表均为空。'))
  }
  if (a.driver==='mobilegym'&&a.ref==='map') notes.push(t('The map background was unavailable offline.','离线测试时底图不可用。'))
  if (a.driver==='mobilegym'&&a.ref==='theme_store') notes.push(t('Only the simulated theme changes. Includes previews and wallpapers for 11 themes. Seven always-on display previews are missing. See the non-commercial media terms.','仅修改应用内模拟主题。含 11 套主题的预览及壁纸。缺少 7 张息屏预览图。请查阅素材的非商业使用条款。'))
  else if (a.driver==='mobilegym'&&a.source_id!=='mobilegym-plusplus') notes.push(t('The isolated phone build omits the separate media pack and multiwindow behavior. Check upstream data and media terms before use.','单独打包的手机版不包含额外的媒体资源包，也不支持多窗口。使用前请查阅原项目的数据和媒体使用条款。'))
  if (a.source_only) notes.push(t('The upstream installer skips this module. The local build enables it only in the temporary copy.','上游默认安装器会跳过此模块。独立构建只在临时副本中启用它。'))
  if (o?.same_app_files?.length) notes.push(t('The packaged app files match ','这个版本的应用文件与 ')+o.same_app_files.join(', ')+t('. Shared OS code and initial data can differ.',' 完全相同，但底层系统代码和初始数据可能有差异。'))
  if (a.id==='digiworld/qwikshop') notes.push(t('Restoring the default session caused a blank screen and a backup timeout. Keep guest mode for this version.','测试时，恢复默认会话后出现白屏，备份也超时了。建议使用访客模式。'))
  if (a.preview_type==='device') notes.push(t('Open the simulator and select “'+a.name+'”. Switching apps keeps the same page URL.','打开模拟器，选择“'+a.name+'”。切换应用时，网页地址保持不变。'))
  if (a.role==='integrated') notes.push(t('This client is reused by the environment. Its independent release may have different data or services.','模拟环境使用了这个开源应用。单独安装的版本可能使用不同的数据和后端服务。'))
  if (a.service) notes.push(t(a.service+' server, data and account setup are separate.',a.service+' 服务器、账号和数据需另备。'))
  if (a.client_family) notes.push(t('Candidate for a PhoneBench client role. The exact benchmark build is unconfirmed.','这个应用可以充当 PhoneBench 所需的客户端，但尚未确认是否与论文使用的版本一致。'))
  if(o?.failed_images?.length || Number(o?.failed_images)>0) notes.push(t('Some initial images did not load offline.','离线首屏部分图片未加载。'))
  if(o?.changed_during_read && Object.keys(o.changed_during_read).length) notes.push(t('Changed without input during this run','本次测试中未操作就发生变化的字段')+' · '+Object.keys(o.changed_during_read).join(', '))
  if(o?.changed_on_reset && Object.keys(o.changed_on_reset).length) notes.push(t('Reset changed ','重置后出现变化的字段为 ')+Object.keys(o.changed_on_reset).join(', '))
  if(o?.fields_on_reset) {
    const fields=Object.entries(o.fields_on_reset).flatMap(([name,cols])=>cols.map(c=>name+'.'+c))
    notes.push(fields.length?t('Reset changed ','重置后出现变化的字段为 ')+fields.join(', '):t('The two initial databases were byte-identical.','两次初始化的数据库逐字节相同。'))
  }
  return notes
}

const testedTask = {
 'mobileworld/mail':'Android 13 · The last reply survived a restart. A wrong code failed, including when sent after a correct reply.',
 'mobileworld/mall':'Android 13 · The correct item quantity survived a restart. Changing another item to reach the same total failed.',
 'gma/meituan':'Android 13 · Tested the cart and order count against local Docker, including restart, reset, disconnection and offline replay.',
 'gma/hmdp':'Android 13 · Saved Ruby Slipper at 200 Magazine St as the account’s only favorite shop.',
 'gma/mall':'Android 13 · Added two iPhone 17 Pro phones without placing an order.',
 'gma/travel':'Android 13 · Changed the first and last name without changing the username or email.',
 'gma/xiaoshiliu':'Android 13 · Liked one packing list and checked that no other post’s like status changed.',
 'mtb/sms-tables':'Record each City Bank debit once in the transaction table, even when multiple messages refer to the same transaction.',
 ...Object.fromEntries(['mobilegym','mobilegym-plusplus','foldmobilegym'].map(s => [
   s+'/theme_store','Apply the full Iceberg theme. Changing just the wallpaper and icons does not pass.'
 ])),
 'appsim/amazon':'Add the football from the product page. The list shortcut is unfinished and the cart can reset on restart.',
 'appsim/netease-cloud-music':'Create one named empty playlist and keep the existing ones. The local file omits the creator.',
 'digiworld/email':'Mark only the requested message as read in a restored session. See examples/mark-email-read.',
 'digiworld/music':'Create a playlist after restoring the session and check it via a SQLite backup.',
 'maigym/grid_puzzle':'T11 requires both a press on Check and a correct answer.',
 'maigym/marlin_mail':'T12 requires archiving a specific message and undoing it. The final inbox alone cannot prove either action.',
 'maigym/sonora_music':'T03 likes and undo, T08 answers, and naming a playlist in a different app after the current track.',
 'mobilegym-plusplus/alipay':'Search bills for GitHub and record the refund in Notes. Recent searches can disappear on restart.',
 'mobilegym/alipay':'Search bills for GitHub and record the refund in Notes.',
 'foldmobilegym/alipay':'Search bills for GitHub and record the refund in Notes.',
 'mobilegym/notes':'Create one note with the refund from Alipay and preserve the other notes.',
 'mobilegym-plusplus/notes':'Create one note with the refund from Alipay and preserve the other notes.',
 'foldmobilegym/notes':'Create one note with the refund from Alipay and preserve the other notes.',
 'mobilegym-plusplus/wangyiyun':'Create a named empty playlist, verify the creator and preserve existing playlists.',
 'phoneworld/mjd':'Report a past payment, add one case of the same product to the cart and leave the orders unchanged.',
 'scalewob/cainiao':'Copy the first two pending pickup codes to one new note, preserving their order.',
 'mobilegym-plusplus/cainiao':'One pickup code can be copied into Notes. The default data has only one parcel awaiting pickup.',
 'upstream/pro-expense':'Check the latest lunch, amount, currency and weekly total on screen. This does not verify the database.'
}
const promptNames = {microphone:['Microphone','麦克风'], contacts:['Contacts','通讯录'],sms_role:['Default SMS app','默认短信应用'],
  audio:['Music & audio','音乐和音频'],calendar:['Calendar','日历'],photos:['Photos','照片'],location:['Location','位置'],notifications:['Notifications','通知']}
