const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

class Element {
  constructor(tag, children = []) { this.nodeType = 1; this.tagName = tag; this.childNodes = children; this.attrs = {}; children.forEach(c => c.parentElement = this); }
  hasAttribute(n) { return Object.hasOwn(this.attrs, n); }
  setAttribute(n, v) { this.attrs[n] = v; }
  getAttribute(n) { return this.attrs[n]; }
  addEventListener(n, f) { this[n] = f; }
}
const text = value => ({nodeType: 3, nodeValue: value});
const optionText = text('选项');
const option = new Element('OPTION', [optionText]);
const report = new Element('A');
report.setAttribute('href', '/exports/abc/report.md');
const content = text('你好');
const dynamic = text('找到 7 张牌：颜色身份 WU');
const metric = text('当前最低要求：互动 45 张 · 扫场 9 张 · 终结 22 张。');
const learning = text('可用于学习的对局 10 · 轮抽桌 2 · 牌池来源 1');
const pair = text('Painter’s Servant + Grindstone · 同时抓到 7 副 · 同时入组 6 副 · 单独入组 1 副。入组不代表实战中完成了组合。');
const usage = text('实际选用 86 位指挥官 · 最常用的前五位占 56 / 300 副');
const gaps = text('组好的 300 副牌中，15 副没有扫场，0 副没有终结手段。按牌张标签估计。');
const wipes = text('主牌有 39 张群体生物解牌，另有 7 张范围有限、3 张只处理非生物。只有第一类计入扫场下限，实际效果取决于费用、时机和场面。');
const fixing = text('双色牌组中，259 / 269 副选入了能覆盖两色的地。包含找地地，部分地的产色取决于场面。');
const root = new Element('HTML', [new Element('P',[wipes]),new Element('P',[fixing]),new Element('SUMMARY',[usage]),new Element('P',[gaps]),new Element('DIV',[pair]),new Element('DIV',[learning]),new Element('DIV', [content]), new Element('DIV', [dynamic]), new Element('DIV', [metric]), option, report]);
const selector = new Element('SELECT');
const preview = new Element('DIV');
let observer;
const context = {document: {documentElement: root, getElementById: id => id === 'ui-language' ? selector : preview},
  window: {}, localStorage: {getItem() { return 'en'; }, setItem() {}},
  MutationObserver: class { constructor(fn) { observer = fn; } observe() {} },
  fetch: async () => ({ok: true, json: async () => ({'你好': 'Hello', '选项': 'Option', '再见': 'Goodbye', '颜色身份': 'Color identity'})})};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), context);
setImmediate(() => {
  assert.equal(content.nodeValue, 'Hello');
  assert.equal(wipes.nodeValue, 'Mass creature removal in the main pool (39), narrow effects (7), other permanent types (3). Only the first group counts toward the wipe minimum. Mana, timing and board state matter.');
  assert.match(fixing.nodeValue,/259 of 269 two-color decks/);
  assert.equal(usage.nodeValue, '86 distinct commanders · Top five used in 56 of 300 decks');
  assert.equal(gaps.nodeValue, 'Of 300 decks, 15 had no board wipes and 0 had no finishers, based on card tags.');
  assert.match(pair.nodeValue,/Drafted together: 7 · Both in deck: 6 · One in deck: 1/);
  assert.equal(learning.nodeValue, 'Eligible games: 10 · Draft pods: 2 · Pool families: 1');
  assert.equal(optionText.nodeValue, 'Option');
  assert.equal(option.getAttribute('value'), '选项');
  assert.equal(report.getAttribute('href'), '/exports/abc/report.md?lang=en');
  assert.equal(dynamic.nodeValue, '找到 7 张牌：Color identity WU');
  assert.equal(metric.nodeValue, 'Configured minimums: 45 interaction · 9 board wipes · 22 finishers.');
  assert.equal(preview.hidden, false);
  content.nodeValue = '再见';
  observer([{type: 'characterData', target: content}]);
  assert.equal(content.nodeValue, 'Goodbye');
  context.window.cubeI18n.setLanguage('zh-CN');
  assert.equal(wipes.nodeValue, '主牌有 39 张群体生物解牌，另有 7 张范围有限、3 张只处理非生物。只有第一类计入扫场下限，实际效果取决于费用、时机和场面。');
  assert.equal(content.nodeValue, '再见');
  assert.match(pair.nodeValue,/同时入组 6 副/);
  assert.equal(learning.nodeValue, '可用于学习的对局 10 · 轮抽桌 2 · 牌池来源 1');
  assert.equal(dynamic.nodeValue, '找到 7 张牌：颜色身份 WU');
  assert.equal(metric.nodeValue, '当前最低要求：互动 45 张 · 扫场 9 张 · 终结 22 张。');
  assert.equal(optionText.nodeValue, '选项');
  assert.equal(option.getAttribute('value'), '选项');
  assert.equal(report.getAttribute('href'), '/exports/abc/report.md');
  assert.equal(preview.hidden, true);
  console.log('i18n checks passed');
});
