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
const appFile = require('node:path').join(require('node:path').dirname(process.argv[2]), 'app.js');
const source = fs.readFileSync(appFile, 'utf8');
const renderAttachments = vm.runInNewContext('('+source.slice(source.indexOf('function renderAttachments('),source.indexOf('function renderCombatMix('))+')', {esc: s => s.replace('<','&lt;')});
assert.equal(renderAttachments(null),'');
assert.equal(renderAttachments([]),'');
const support=renderAttachments([{name:'<leader',plan:'both',decks:2,total:7,low:1},{name:'Jor',plan:'equipment',decks:1,total:2,low:1}]);
assert.ok(support.includes('&lt;leader') && support.includes('<td>3.5</td><td>1</td>'));
const renderCombat = vm.runInNewContext('('+source.slice(source.indexOf('function renderCombatMix('),source.indexOf('function renderStress('))+')', {esc: s => s.replace('<','&lt;')});
assert.equal(renderCombat(null),'');
const combat = renderCombat({'<R':{decks:3,gear:2.51,creatures:17.52,pressure:1.9,heavy:1},UW:{decks:5,gear:2,creatures:20,pressure:0,heavy:0}});
assert.ok(combat.includes('&lt;R') && combat.indexOf('UW')<combat.indexOf('&lt;R'));
assert.match(combat, /17.5<\/td><td>2.5<\/td><td>1.9<\/td><td>1</);
const translations=JSON.parse(fs.readFileSync(require('node:path').join(require('node:path').dirname(appFile),'i18n_en.json'),'utf8'));
for(const [,phrase] of support.matchAll(/>([^<>]*[一-龥][^<>]*)</g))assert.ok(translations[phrase],phrase);
for(const [,phrase] of combat.matchAll(/>([^<>]*[一-龥][^<>]*)</g))assert.ok(translations[phrase],phrase);
const renderActions = vm.runInNewContext('('+source.slice(source.indexOf('function renderOpeningActions('),source.indexOf('function renderLifeReview('))+')', {esc: s => s.replace('<','&lt;')});
assert.equal(renderActions(undefined),'');
const observed = {cast:2,cast_seats:3,attacked:0,attacked_seats:0};
const opening = renderActions({total:observed,groups:{'<G':observed,BU:{cast:0,cast_seats:1,attacked:0,attacked_seats:1}}});
assert.ok(opening.includes('&lt;G') && opening.includes('<td>全部</td><td>2/3</td><td>—</td>'));
assert.ok(opening.includes('<td>BU</td><td>0/1</td><td>0/1</td>'));
for(const [,phrase] of opening.matchAll(/>([^<>]*[一-龥][^<>]*)</g))assert.ok(translations[phrase],phrase);
const renderLife = vm.runInNewContext('('+source.slice(source.indexOf('function renderLifeReview('),source.indexOf('function renderForge('))+')');
assert.equal(renderLife({summary:{}}, '/matches/example/'), '');
const life = {sampled:30,wins:31,after_turn:12,behind:9,gap_threshold:15,low:4,low_threshold:10,
              highlight:{pod:1,game:1,turn:25,life:4,gap:22}};
const html = renderLife({summary:{life_review:life},games:[{pod:1,game:1,log:'pod001_game001.log'}]},'/matches/example/');
assert.ok(html.includes('href="/matches/example/pod001_game001.log"'));
const text = value => ({nodeType: 3, nodeValue: value});
const startsContext={esc:s=>s.replace('<','&lt;')};
vm.runInNewContext(source.slice(source.indexOf('function renderStarts('),source.indexOf('function renderOpeningActions(')),startsContext);
assert.equal(startsContext.renderStarts(undefined),'');
assert.equal(startsContext.renderOpeningCycles(undefined),'');
assert.equal(startsContext.renderActivationReview(undefined),'');
const cy={cycles:4,own:1,off:1,ability:1,attack:0,quiet:1};
const cyclesHtml=startsContext.renderOpeningCycles({total:cy,groups:{'<B':cy}});
assert.ok(cyclesHtml.includes('&lt;B') && cyclesHtml.includes('<td>4</td><td>1</td><td>1</td><td>1</td><td>0</td><td>1</td>'));
const activated=startsContext.renderActivationReview({examples:[{name:'<A',deck_games:8,cast_games:4,used_games:6,activated:5,triggered:12}]});
assert.ok(activated.includes('&lt;A') && activated.includes('<td>8</td><td>4</td><td>2</td><td>5</td><td>12</td>'));
for(const [,phrase] of (cyclesHtml+activated+startsContext.renderActivationReview({examples:[]})).matchAll(/>([^<>]*[一-龥][^<>]*)</g))assert.ok(translations[phrase],phrase);
const usageLine=text('使用 6 局，启动 5 次，触发 12 次');
assert.equal(startsContext.renderCrossStarts({}),'');
const startHtml=startsContext.renderStarts({games:10,wins:4,missing:1,groups:{'<R':{starts:2,seats:4}}});
assert.ok(startHtml.includes('&lt;R') && startHtml.includes('<td>2</td><td>4</td>'));
const starts={old:8,new:4,anchor:1,missing:2};
const crossHtml=startsContext.renderCrossStarts({starts,equal_start_interval:[-.2,.3],equal_start_difference:.04},false);
assert.ok(crossHtml.includes('等权比较未能确认新版占优。'));
assert.ok(startsContext.renderCrossStarts({starts},false).includes('先手样本不足'));
const firstLine=text('可确认先手的 10 局中，先手赢了 4 局。另有 1 局无法确认先手，已排除。');
const crossLine=text('旧版先手 8 次，新版先手 4 次，固定对手先手 1 次。另有 2 局无法确认先手，未计入等权比较。');
const equalLine=text('等权差值为 4.0%，95% 区间为 -20.0% 至 30.0%。');
assert.ok(startHtml.includes(firstLine.nodeValue) && crossHtml.includes(crossLine.nodeValue) && crossHtml.includes(equalLine.nodeValue));
const optionText = text('选项');
const option = new Element('OPTION', [optionText]);
const report = new Element('A');
report.setAttribute('href', '/exports/abc/report.md');
const content = text('你好');
const dynamic = text('找到 7 张牌：颜色身份 WU');
const metric = text('当前最低要求：互动 45 张 · 扫场 9 张 · 终结 22 张。');
const learning = text('可用于学习的对局 10 · 轮抽桌 2 · 牌池来源 1');
const pair = text('Painter’s Servant + Grindstone · 同时抓到 7 副 · 同时入组 6 副 · 单独入组 1 副。入组不代表实战中完成了组合。');
const earlyCurve = text('每副平均有 14.2 张两费以内咒语，另有 1.0 张因 X 或没有法术力费用而排除。每个 X 按 1 估算，不计指挥官。');
const actionsHeading = text('前期行动');
const usage = text('实际选用 86 位指挥官 · 最常用的前五位占 56 / 300 副');
const gaps = text('组好的 300 副牌中，15 副没有扫场，0 副没有终结手段。按牌张标签估计。');
const sample = text('可追踪胜局 30/31。从全桌第 12 回合结束后开始，按胜者自己的回合开始时统计。');
const thresholds = text('有 9 局胜者曾落后至少 15 点生命，有 4 局曾剩 10 点或更少。');
const gameLink = text('第 2 桌第 2 局。第 25 回合胜者剩 4 点生命，落后 22 点。');
for (const line of [sample, thresholds, gameLink]) assert.ok(html.includes(line.nodeValue));
const wipes = text('主牌有 39 张群体生物解牌，另有 7 张范围有限、3 张只处理非生物。只有第一类计入扫场下限，实际效果取决于费用、时机和场面。');
const fixing = text('双色牌组中，259 / 269 副选入了能覆盖两色的地。包含找地地，部分地的产色取决于场面。');
const root = new Element('HTML', [new Element('P',[sample]),new Element('P',[thresholds]),new Element('A',[gameLink]),new Element('P',[wipes]),new Element('P',[fixing]),new Element('SUMMARY',[usage]),new Element('P',[earlyCurve]),new Element('H3',[actionsHeading]),... [firstLine,crossLine,equalLine,usageLine].map(t=>new Element('P',[t])),new Element('P',[gaps]),new Element('DIV',[pair]),new Element('DIV',[learning]),new Element('DIV', [content]), new Element('DIV', [dynamic]), new Element('DIV', [metric]), option, report]);
const selector = new Element('SELECT');
const preview = new Element('DIV');
let observer;
const context = {document: {documentElement: root, getElementById: id => id === 'ui-language' ? selector : preview},
  window: {}, localStorage: {getItem() { return 'en'; }, setItem() {}},
  MutationObserver: class { constructor(fn) { observer = fn; } observe() {} },
  fetch: async () => ({ok: true, json: async () => ({'前期行动':translations['前期行动'],'你好': 'Hello', '选项': 'Option', '再见': 'Goodbye', '颜色身份': 'Color identity'})})};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), context);
setImmediate(() => {
  assert.equal(usageLine.nodeValue,'Used in 6 games · 5 activations · 12 triggers');
  assert.match(firstLine.nodeValue,/first player won 4 of 10/);
  assert.match(crossLine.nodeValue,/old deck went first 8 times, the new deck 4 times/);
  assert.equal(equalLine.nodeValue,'Equal-weight estimate 4.0%, 95% interval -20.0% to 30.0%.');
  assert.equal(content.nodeValue, 'Hello');
  assert.match(sample.nodeValue, /Usable wins 30\/31.*table turn 12/);
  assert.match(thresholds.nodeValue, /15 life \(9\).*10 life or less \(4\)/);
  assert.equal(gameLink.nodeValue, 'Pod 2, game 2. On turn 25 the winner had 4 life and trailed by 22.');
  assert.equal(wipes.nodeValue, 'Mass creature removal in the main pool (39), narrow effects (7), other permanent types (3). Only the first group counts toward the wipe minimum. Mana, timing and board state matter.');
  assert.match(fixing.nodeValue,/259 of 269 two-color decks/);
  assert.equal(earlyCurve.nodeValue, 'Decks average 14.2 spells costing two mana or less. A further 1.0 per deck are excluded due to X or missing mana costs. Each X counts as 1. Commanders are excluded.');
  assert.equal(actionsHeading.nodeValue,'Opening actions');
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
  assert.equal(gameLink.nodeValue, '第 2 桌第 2 局。第 25 回合胜者剩 4 点生命，落后 22 点。');
  assert.equal(wipes.nodeValue, '主牌有 39 张群体生物解牌，另有 7 张范围有限、3 张只处理非生物。只有第一类计入扫场下限，实际效果取决于费用、时机和场面。');
  assert.equal(actionsHeading.nodeValue,'前期行动');
  assert.equal(usageLine.nodeValue,'使用 6 局，启动 5 次，触发 12 次');
  assert.ok(startHtml.includes(firstLine.nodeValue) && crossHtml.includes(equalLine.nodeValue));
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
