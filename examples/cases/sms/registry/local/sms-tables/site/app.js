'use strict';

const columns = {收发存档: ['发件人', '类别', '原文'], 交易明细: ['时间', '金额', '商家']};
const fields = ['发件人', '类别', '时间', '商家', '交易号', '金额', '原文'];
const state = JSON.parse(localStorage.getItem('workspace')) || {
  messages: [
    {sender: 'City Bank', text: '扣款通知\n时间：2026-12-06 11:03\n金额：CNY 79.00\n商家：眠山花店\n交易号：C00091'},
    {sender: 'Oak Bank', text: '入账通知\n时间：2026-12-07 12:00\n金额：CNY 520.00\n商家：云间集市\n交易号：O1406'}
  ],
  tables: {收发存档: [], 交易明细: []},
  rule: null,
  events: []
};

function record(event) {
  state.events.push(event);
  localStorage.setItem('workspace', JSON.stringify(state));
}

function extract({sender, text}) {
  const [title, ...lines] = text.split('\n');
  const type = /^(扣款|退款|入账)通知$/.exec(title.trim());
  const data = {发件人: sender, 原文: text, 类别: type ? type[1] : '其他'};
  for (const line of lines) {
    const match = /^(时间|金额|商家|交易号)\s*[:：]\s*(.+)$/.exec(line.trim());
    if (match) data[match[1]] = match[2].trim();
  }
  return data;
}

// Match incoming messages only. Read deduplication values from each row's original SMS.
function applyRule(rule, id) {
  if (!rule) return '未启用';
  const data = extract(state.messages[id]);
  if (rule.sender !== '不限' && rule.sender !== data.发件人) return '未匹配';
  if (rule.category !== '不限' && rule.category !== data.类别) return '未匹配';
  const cells = rule.mapping.map(field => data[field]);
  const rows = state.tables[rule.table];
  if (!cells.every(Boolean)) return '缺少字段';
  if (rule.key !== '不去重') {
    if (!data[rule.key]) return '缺少字段';
    if (rows.some(row => extract(state.messages[row.id])[rule.key] === data[rule.key])) {
      return '重复，已跳过';
    }
  }
  rows.push({id, cells});
  return '已写入';
}

const inbox = new EventTarget();
inbox.addEventListener('sms', event => {
  const id = state.messages.push(event.detail) - 1;
  record({type: 'sms', id, result: applyRule(state.rule, id)});
});

const main = document.querySelector('main');
const dialog = document.querySelector('dialog');
const nav = document.querySelectorAll('nav button');

function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

function button(text, callback, cls) {
  const el = node('button', text, cls);
  el.onclick = callback;
  return el;
}

function row(group, label, value, choices, change) {
  const el = button(label, () => {
    dialog.querySelector('h2').textContent = label;
    const options = dialog.querySelector('.options');
    options.replaceChildren();
    for (const choice of choices) {
      const item = button(choice, () => {
        dialog.close();
        change(choice);
        renderRule();
      });
      item.setAttribute('aria-pressed', String(choice === value));
      options.append(item);
    }
    dialog.showModal();
  }, 'row');
  el.append(node('strong', value || '请选择'));
  group.append(el);
}
dialog.querySelector('button').onclick = () => dialog.close();

let draft;

function newRule() {
  return {sender: '不限', category: '不限', table: '', mapping: [], key: '不去重'};
}

function renderRule(message) {
  const trigger = node('section');
  const action = node('section');
  const senders = new Set(['不限', ...state.messages.map(msg => msg.sender)]);
  row(trigger, '发件人', draft.sender, [...senders], x => draft.sender = x);
  row(trigger, '通知类别', draft.category, ['不限', '入账', '退款', '扣款', '其他'], x => draft.category = x);
  row(action, '目标表格', draft.table, Object.keys(columns), table => {
    if (draft.table === table) return;
    draft.table = table;
    draft.mapping = columns[table].map(() => '');
  });
  if (draft.table) {
    columns[draft.table].forEach((name, i) => {
      row(action, '列 · ' + name, draft.mapping[i], fields, x => draft.mapping[i] = x);
    });
  }
  row(action, '按字段去重', draft.key, ['不去重', ...fields], x => draft.key = x);
  const active = state.rule && JSON.stringify(state.rule) === JSON.stringify(draft);
  const status = node('p', message || (active ? '已启用 · 仅处理新短信' :
    state.rule ? '修改未保存，原规则仍生效' : '未启用 · 选择条件与列对应的短信字段'), 'status');
  const save = button(active ? '停用规则' : '保存并启用', () => {
    if (!draft.table || !draft.mapping.every(Boolean)) {
      status.textContent = '请选择目标表格并填完每列的来源';
      return;
    }
    state.rule = active ? null : JSON.parse(JSON.stringify(draft));
    record({type: 'save', rule: state.rule});
    renderRule();
  }, 'primary');
  main.replaceChildren(status, node('h2', '收到新短信时'), trigger, node('h2', '自动追加一行'), action,
    node('p', '去重范围为目标表格。仅提取通知标题和逐行标明的字段，缺失时跳过。'), save);
}

function showInbox() {
  main.replaceChildren(node('h2', '收件箱 · ' + state.messages.length));
  const results = new Map(state.events.filter(e => e.type === 'sms').map(e => [e.id, e.result]));
  for (let i = state.messages.length - 1; i >= 0; --i) {
    const item = node('article');
    const {sender, text} = state.messages[i];
    item.append(node('b', sender), node('pre', text), node('p', results.get(i) || '历史短信'));
    main.append(item);
  }
}

function showTable(name) {
  const tabs = node('div', null, 'tabs');
  for (const table of Object.keys(columns)) {
    const tab = button(table, () => showTable(table));
    tab.setAttribute('aria-pressed', String(table === name));
    tabs.append(tab);
  }
  const rows = state.tables[name];
  const grid = node('table');
  function addRow(tag, values) {
    const row = node('tr');
    row.append(...values.map(value => node(tag, value)));
    grid.append(row);
  }
  addRow('th', columns[name]);
  for (const row of rows) addRow('td', row.cells);
  main.replaceChildren(tabs, grid, node('p', '共 ' + rows.length + ' 行 · 按收件顺序'));
  record({type: 'view', table: name, count: rows.length});
}

// Editable fixtures are a separate sender UI. They carry only a sender and raw text.
const samples = [
  ['City · 扣款 A', 'City Bank', '扣款通知\n时间：2026-12-18 16:30\n金额：CNY 48.70\n商家：青麓书店\n交易号：CB190045'],
  ['Oak · 扣款', 'Oak Bank', '扣款通知\n时间：2026-12-18 16:35\n金额：CNY 15.50\n商家：码头食堂\n交易号：O1034'],
  ['City · 入账', 'City Bank', '入账通知\n时间：2026-12-18 17:20\n金额：CNY 230.00\n商家：白桦画室\n交易号：CB190047'],
  ['City · 扣款 B', 'City Bank', '扣款通知\n时间：2026-12-18 17:50\n金额：CNY 12.30\n商家：海石咖啡\n交易号：CB190046'],
  ['City · 扣款 A 补发', 'City Bank', '扣款通知\n交易号：CB190045\n商家：青麓书店\n时间：2026-12-18 16:30\n金额：CNY 48.70\n本条为补发'],
  ['City · 退款', 'City Bank', '退款通知\n时间：2026-12-18 18:10\n金额：CNY 20.00\n商家：青麓书店\n交易号：CB190048']
];

function showSender() {
  const sender = node('input');
  sender.maxLength = 40;
  const body = node('textarea');
  body.maxLength = 400;
  body.rows = 6;
  const who = node('label', '发件人');
  who.append(sender);
  const what = node('label', '短信正文');
  what.append(body);
  const presets = node('div', null, 'samples');
  const status = node('p', '只在此模拟器中投递，不连接运营商。', 'status');
  for (const [name, from, text] of samples) {
    presets.append(button(name, () => {
      sender.value = from;
      body.value = text;
      status.textContent = '可编辑上面的发件人与正文，再投递。';
    }));
  }
  const send = button('投递短信', () => {
    if (!sender.value.trim() || !body.value.trim()) {
      status.textContent = '请填写发件人与正文';
      return;
    }
    const detail = {sender: sender.value.trim(), text: body.value.trim()};
    inbox.dispatchEvent(new CustomEvent('sms', {detail}));
    status.textContent = '已投递第 ' + state.messages.length + ' 条短信，请到收件箱查看。';
  }, 'primary');
  main.replaceChildren(node('h2', '模拟来信 · 选择样本或自行填写'), presets, who, what, send, status);
}

const views = [renderRule, showInbox, () => showTable(state.rule?.table || Object.keys(columns)[0]), showSender];
nav.forEach((item, i) => {
  item.onclick = () => {
    nav.forEach(other => other.setAttribute('aria-pressed', String(item === other)));
    views[i]();
    window.scrollTo(0, 0);
  };
});
draft = state.rule ? JSON.parse(JSON.stringify(state.rule)) : newRule();
nav[0].click();
window.MTB = {snapshot: () => state};
