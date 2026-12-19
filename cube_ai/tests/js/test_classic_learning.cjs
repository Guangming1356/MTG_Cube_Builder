const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[2],'utf8');
const start = source.indexOf('let performanceRequest=0;');
const end = source.indexOf("$('learn-games').onclick=",start);
assert(start>0 && end>start);
let scope='commander:commander';
const elements=new Map();
const pending=[];
const context={
  $:id=>{
    if(!elements.has(id))elements.set(id,{dataset:{},addEventListener(){},innerHTML:'',textContent:''});
    return elements.get(id);
  },
  document:{addEventListener(){}},
  esc:String,feedbackContext:()=>scope,
  api:path=>new Promise(resolve=>pending.push({path,resolve}))
};
vm.createContext(context);
vm.runInContext(source.slice(start,end),context);
(async()=>{
  const stale=context.refreshPerformance();
  scope='vintage:classic';
  const latest=context.refreshPerformance();
  assert.equal(pending[0].path,'/api/performance');
  assert.equal(pending[1].path,'/api/performance?classic=vintage');
  const report={games:10,format:'classic:vintage',independent_groups:2,independent_cube_families:1,
    observed:{players:20,early_activity:.6875},excluded_engine_games:1,excluded_pool_games:2,
    excluded_evidence_games:3,censored_games:4,status:'insufficient_data',active:false};
  pending[1].resolve({forge:{},learning:{latest:report,active:false,latest_compatible:true}});
  await latest;
  pending[0].resolve({learning:{latest:null}});
  await stale;
  const rendered=elements.get('performance-summary').innerHTML;
  assert.match(rendered,/Vintage/);
  assert.match(rendered,/68.8%/);
  assert.match(rendered,/牌池来源 1/);
  assert.match(rendered,/证据不一致 3/);
  assert.match(rendered,/本次没有启用新模型/);
  assert(!rendered.includes('undefined'));
  assert.equal(elements.get('learn-games').textContent,'更新传统轮抽模型');
  assert(!context.classicLearningSummary(report,'legacy',false,false).includes('68.8%'));
  console.log('Classic model scope and stale-response checks passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
