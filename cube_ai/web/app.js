const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let statusInfo, current=null, working=false, activeView='home', lastAdvice=null;
let viewChanges=0;
const cubeUndoStack=[];
window.cubeReady=false;
function onCubeReady(fn){if(window.cubeReady)fn();else document.addEventListener('cube-ready',fn,{once:true});}
async function api(path,data){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),30000);
  try{
    const response=await fetch(path,{signal:controller.signal,...(data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})});
    let result;try{result=await response.json();}catch{throw Error('助手返回的内容不完整，请稍后重试。');}
    if(!response.ok){const e=Error(result.error||`请求未完成（${response.status}）`);if(response.status>=500)e.retryable=true;throw e;}
    return result;
  }catch(error){
    if(error.name==='AbortError'||error instanceof TypeError){
      const message=error.name==='AbortError'?'助手暂时没有响应。后台任务可能仍在运行，连接恢复后可在任务区查看。':'未能连接本地助手，请重新双击项目入口，再查看任务区。';
      const connectionError=Error(message);connectionError.retryable=true;throw connectionError;
    }
    throw error;
  }finally{clearTimeout(timer);}
}
function notice(message,error=false){$('notice').hidden=false;$('notice').className=error?'error':'';$('notice').textContent=message;}
function view(id){viewChanges++;activeView=id;document.querySelectorAll('.view').forEach(s=>s.hidden=s.id!==id);document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.view===id));$('page-title').textContent=({home:'从这里开始。',guide:'好 Cube，来自有目的的设计。',design:'让每一张牌都有位置。',cards:'每张牌，都可以追溯。',report:'检验结构，发现缺口。',advisor:'有依据的构筑建议。','ai-settings':'连接你的 AI。',learning:'让构筑更懂你的偏好。'})[id];document.dispatchEvent(new Event('workspace-view'));if(id==='learning')refreshFeedbackStatus().catch(error=>notice(error.message,true));}
document.querySelector('.brand').onclick=e=>{if(!e.ctrlKey&&!e.metaKey){e.preventDefault();view('home');}};
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>view(b.dataset.view));
function fillSpec(s){$('varied_play').value=s.varied_play?'varied':'standard';for(const [k,d] of [['interaction_min_ratio',.18],['wipe_min_ratio',.035],['finisher_min_ratio',.085]])$(k).value=Number(((s[k]??d)*100).toFixed(3));$('curve_profile').value=s.curve_profile||'balanced';$('deck_policy').value=s.deck_policy||'quality';for(const [k,d] of [['players',s.mode==='classic'?8:3],['rounds',s.mode==='classic'?3:10],['pack_size',15],['pick_count',s.mode==='classic'?1:2]])$(k).value=s[k]??d;$('discard_after_pass').checked=s.discard_after_pass??(s.mode!=='classic');$('pack_collation').value=s.pack_collation||'seeded';if($('report-deck-policy'))$('report-deck-policy').value=$('deck_policy').value;$('bracket').value=s.bracket??'';$('power_tuning').value=s.power_tuning||'balanced';$('commander_tuning').value=s.commander_tuning||'matched';$('cube_gc_limit').value=s.cube_gc_limit??'';for(const k of ['mode','name','size','commanders','lands','seed'])$(k).value=s[k];for(const k of ['avoid_tribal','exclude_game_changers','allow_fast_mana','allow_infinite_combos','allow_mass_land_destruction','allow_colorless_costs','allow_setup_commanders','allow_extra_turns'])$(k).checked=s[k]??(k==='allow_extra_turns'&&s.bracket==null);for(const k of ['pins','exclude'])$(k).value=(s[k]||[]).join('\n');const basic=new Set(['interaction_min_ratio','wipe_min_ratio','finisher_min_ratio','curve_profile','deck_policy','varied_play','mode','name','size','commanders','lands','seed','avoid_tribal','exclude_game_changers','allow_fast_mana','allow_infinite_combos','allow_mass_land_destruction','allow_colorless_costs','allow_setup_commanders','allow_extra_turns','pins','exclude','bracket','power_tuning','commander_tuning','cube_gc_limit','players','rounds','pack_size','pick_count','discard_after_pass','pack_collation']);$('advanced').value=JSON.stringify(Object.fromEntries(Object.entries(s).filter(([k])=>!basic.has(k))),null,2);if(window.updateBracketControls)window.updateBracketControls();}
function spec(){const s={...statusInfo.presets[$('mode').value],...JSON.parse($('advanced').value||'{}')};for(const k of ['mode','name'])s[k]=$(k).value;for(const k of ['size','commanders','lands','seed'])s[k]=Number($(k).value);for(const k of ['players','rounds','pack_size','pick_count'])s[k]=Number($(k).value);s.discard_after_pass=$('discard_after_pass').checked;s.pack_collation=$('pack_collation').value;for(const k of ['avoid_tribal','exclude_game_changers','allow_fast_mana','allow_infinite_combos','allow_mass_land_destruction','allow_colorless_costs','allow_setup_commanders','allow_extra_turns'])s[k]=$(k).checked;for(const k of ['pins','exclude'])s[k]=$(k).value.split(/\n/).map(x=>x.trim()).filter(Boolean);s.bracket=$('mode').value==='commander'&&$('bracket').value?Number($('bracket').value):null;s.power_tuning=$('power_tuning').value;s.commander_tuning=$('commander_tuning').value;s.cube_gc_limit=s.bracket&&$('cube_gc_limit').value!==''?Number($('cube_gc_limit').value):null;for(const k of ['interaction_min_ratio','wipe_min_ratio','finisher_min_ratio'])s[k]=Number($(k).value)/100;s.varied_play=$('varied_play').value==='varied';s.curve_profile=$('curve_profile').value;s.deck_policy=$('deck_policy').value;return s;}
$('mode').onchange=()=>fillSpec(statusInfo.presets[$('mode').value]);
function lock(value){working=value;document.querySelectorAll('button').forEach(b=>{if(!b.closest('nav')&&!b.classList.contains('task-control')&&!['close-dialog','card-prev','card-next','home-cards','home-check','home-guide'].includes(b.id)&&!b.classList.contains('name-link'))b.disabled=value;});if(!value)refreshActions();}
function refreshActions(){if(working)return;if($('undo-edit'))$('undo-edit').disabled=!cubeUndoStack.length;const connected=!!statusInfo?.gpt.configured;$('plan').disabled=!connected;$('chat').disabled=!connected||!current;for(const id of ['repair','stress'])$(id).disabled=!current;const commanderReady=!!current&&current.spec?.mode==='commander'&&current.spec?.players===3;const forgeReady=commanderReady||!!current&&current.spec?.mode==='classic'&&!!statusInfo?.features?.classic_forge;if($('deck-study-run')){$('deck-study-run').disabled=!commanderReady||current.audit.hard_errors>0||!statusInfo?.features?.deck_study;$('deck-study-run').title=commanderReady&&current.audit.hard_errors===0?'':'先载入并修复一套三人 Commander Cube';}$('forge-run').disabled=!forgeReady;$('forge-run').title=forgeReady?'':'需要载入三人 Commander 或传统 Cube';for(const id of ['optimize-run','calibrate-speed']){$(id).disabled=!commanderReady||(id==='calibrate-speed'&&statusInfo?.speed_version!==2);$(id).title=commanderReady?'':'需要先载入三人 Commander Cube';}}
function updateForgeMode(){
  const classic=current?.spec?.mode==='classic',players=current?.spec?.players||8;
  const games=$('forge-games'),description=$('forge-mode-description');
  if(!games||!description)return;
  const step=classic?2*Math.floor(players/2):3,minimum=classic&&players%2?step*2:step;
  games.min=String(minimum);games.step=String(step);
  if(Number(games.value)<minimum||Number(games.value)>30||Number(games.value)%step)games.value=String(minimum);
  description.textContent=classic?'传统轮抽每桌按配对进行两人对局，40 张牌组、20 点生命；对手交换先后手。引擎不支持的牌组仅跳过相关配对，不替换卡牌。':'三人 Commander 轮抽使用 60 张牌组（含指挥官）、40 点生命，每三局轮换座位。Forge 原生 AI 实际结算牌效、战斗与胜负。';
}
async function guard(fn){if(working)return;lock(true);try{await fn();}catch(e){notice(e.message,!e.cancelled);}finally{lock(false);}}
async function job(operation,extra={}){
  const payload={operation,spec:spec(),cards:current?.cards||[],run_id:current?.run_id,...extra};
  if(operation==='chat'||operation==='plan')payload.language=$('ui-language')?.value==='en'?'en':'zh-CN';
  // Submit exactly once: a lost response cannot prove whether the task started.
  const {job_id}=await api('/api/tasks',payload);window.scheduleTaskMonitor?.(true);
  let failures=0;
  for(;;){
    let j;
    try{j=await api('/api/job?id='+encodeURIComponent(job_id));failures=0;}
    catch(error){
      if(!error.retryable||++failures>3)throw error;
      notice('连接暂时中断，正在重新读取任务状态；任务可能仍在后台运行。');
      await new Promise(r=>setTimeout(r,Math.min(5000,failures*1500)));continue;
    }
    notice(j.progress);
    if(j.state==='failed')throw Error(j.error);
    if(j.state==='cancelled'){const e=Error(j.progress||'任务已结束，已保存的结果保留。');e.cancelled=true;throw e;}
    if(j.state==='done'){window.scheduleTaskMonitor?.(true);return j.result;}
    await new Promise(r=>setTimeout(r,document.hidden?5000:j.state==='paused'?3000:1000));
  }
}
async function refreshRuns(lib){if(lib===undefined)lib=await api('/api/library');$('runs').innerHTML='<option value="">选择记录…</option>'+lib.saved.map(x=>`<option value="${esc(x.id)}">${esc(x.label)}${x.status==='experimental'?' · 实验候选':''}</option>`).join('');if(window.refreshHomeLibrary)window.refreshHomeLibrary(lib);}

function setCube(c,{remember=true}={}){if(remember&&current&&JSON.stringify(current.cards.map(x=>[x.name,x.role]))!==JSON.stringify(c.cards.map(x=>[x.name,x.role]))){cubeUndoStack.push(current);if(cubeUndoStack.length>8)cubeUndoStack.shift();}current=c;$('cube-name').dataset.userContent='';$('cube-name').textContent=c.spec?.name||'当前 Cube';if(c.spec)fillSpec(c.spec);updateForgeMode();$('exports').innerHTML=(c.run_id?['cube.csv','cube.json','cubecobra.txt','report.md','spec.json'].map(f=>`<a href="/exports/${encodeURIComponent(c.run_id)}/${f}">${esc({'cube.csv':'下载牌表','cube.json':'完整备份','cubecobra.txt':'用于 CubeCobra','report.md':'检查报告','spec.json':'构筑参数'}[f])}</a>`).join(''):'')+'<button id="undo-edit">撤销上次修改</button><button id="save-version">保存为新版本</button>';$('undo-edit').disabled=!cubeUndoStack.length;$('undo-edit').onclick=()=>guard(async()=>{const previous=cubeUndoStack.pop();if(previous){setCube(previous,{remember:false});notice('已撤销上次牌表修改，保存记录仍保留。');}});$('save-version').onclick=()=>guard(async()=>{setCube(await api('/api/save',{spec:spec(),cards:current.cards}));await refreshRuns();notice('已保存新版本，CSV 和 JSON 会保留主牌 / 指挥官槽位。');});renderCards();renderReport();$('stress-result').innerHTML='';$('forge-result').innerHTML='';if(window.updateHome)window.updateHome();document.dispatchEvent(new Event('cube-changed'));if(!working)refreshActions();}
function displayLabel(key){return ({creature:'生物',interaction:'互动',wipe:'扫场',ramp:'法术力加速',draw:'抓牌',finisher:'终结手段'})[key]||statusInfo?.themes?.[key]||key;}
function bars(values,label){const max=Math.max(1,...Object.values(values));return `<h3>${esc(label)}</h3><div class="bars">`+Object.entries(values).map(([k,v])=>`<div class="bar-row"><span>${esc(displayLabel(k))}</span><div class="bar-track"><div class="bar-fill" style="width:${Number(v)/max*100}%"></div></div><span>${esc(v)}</span></div>`).join('')+'</div>';}
function renderReport(){const a=current.audit;const issues=a.issues.map(i=>`<div class="issue ${esc(i.severity)}">${esc(i.message)}${i.cards.length?'<br>'+i.cards.slice(0,8).map(esc).join(' · '):''}</div>`).join('')||'<p class="muted-note">当前检查器未发现问题。实际牌效与对局体验仍需游玩验证。</p>';$('report-content').innerHTML=`<article class="panel"><div class="metrics"><div class="metric"><b>${a.total}</b><small>总牌数</small></div><div class="metric"><b>${a.roles.Commander||0}</b><small>指挥官槽位 / 合格传奇 ${a.eligible_commanders}</small></div><div class="metric"><b>${a.role_counts.finisher}</b><small>主牌终结手段</small></div><div class="metric"><b>${a.hard_errors}</b><small>硬性错误</small></div></div></article><div class="grid"><article class="panel">${bars(a.curve,'主牌费用分布（5 = 5 费及以上）')}${bars(a.role_counts,'主牌角色计数（角色可重叠）')}${a.casting_costs?.length?`<p class="sub">费用分布计入 ${a.casting_costs.length} 张牌中识别到的附加法术力；部分费用可用其他资源支付。</p>`:''}<p class="sub">当前最低要求：互动 ${a.density_targets?.interaction??'—'} 张 · 扫场 ${a.density_targets?.wipe??'—'} 张 · 终结 ${a.density_targets?.finisher??'—'} 张。</p></article><article class="panel">${bars(a.main_colors,'主牌颜色数量')}${bars(a.fixing,'地牌提供的修色来源')}<p class="sub">启发式评价：${Object.entries(a.quality_by_group).map(([k,v])=>`${esc(k)} ${v}`).join(' · ')}</p></article></div><article class="panel"><h2>审计发现</h2>${issues}<p class="sub">${esc(a.limitation)}。合法性快照：${esc(a.snapshot)}</p></article><article class="panel"><h2>色组的可用支持</h2><div class="table-wrap"><table><thead><tr><th>色组</th><th>可用主牌</th><th>互动 / 扫场 / 终结</th><th>主题：资源 / 回报</th></tr></thead><tbody>${Object.entries(a.pairs).map(([g,p])=>`<tr><td>${esc(g)}</td><td>${p.main_cards}</td><td>${p.interaction} / ${p.wipes} / ${p.finishers}</td><td>${Object.entries(p.themes).map(([t,v])=>`${esc(displayLabel(t))} ${v.enablers}/${v.payoffs}`).join('<br>')}</td></tr>`).join('')}</tbody></table></div></article>`;if(a.bracket)$('report-content').insertAdjacentHTML('afterbegin',renderBracketReport(a.bracket));if(a.wipe_breakdown){const w=a.wipe_breakdown;$('report-content').insertAdjacentHTML('beforeend',`<p>主牌有 ${Number(w.creatures)} 张群体生物解牌，另有 ${Number(w.limited)} 张范围有限、${Number(w.other)} 张只处理非生物。只有第一类计入扫场下限，实际效果取决于费用、时机和场面。</p>`)}if(a.variety)$('report-content').insertAdjacentHTML('beforeend',renderVariety(a.variety));if(a.design)$('report-content').insertAdjacentHTML('beforeend',renderDesignCheck(a.design));
 const trial=current.provenance?.draft_activity;
 if(trial)$('report-content').insertAdjacentHTML('afterbegin','<p>'+(trial.selected==='alternative'?'两套合规方案各轮抽八桌，选择模型预测前期行动率更高的方案。':'保留原构筑方案，备选方案没有显示足够的前期行动率优势。')+'</p>');
}
function renderVariety(v){
  const rows=v.examples.map(card=>`<tr><td data-user-content>${esc(card.name)}</td>${card.paths.map(([g,t])=>`<td>${esc(g)} · <span>${esc(displayLabel(t))}</span></td>`).join('')}</tr>`).join('');
  return `<article class="panel"><h2>轮抽时有哪些选择？</h2>
    <p>${v.enabled?'娱乐 · 更多选择和转色机会':'经典 · 稳定选牌'}</p>
    <div class="metrics"><div class="metric"><b>${v.choices}</b><small>有多种用法的主牌</small></div><div class="metric"><b>${v.pivots}</b><small>能转向不同色组的低费主牌</small></div></div>
    <p class="sub">前者包括模式咒语、循环、增幅等。后者是三费以内、能支持两个不同色组和不同主题的单色牌。两项可以重叠，实际配合取决于你抓到了什么。</p>
    ${rows?`<div class="table-wrap"><table><thead><tr><th>早期可抓的牌</th><th>路线一</th><th>路线二</th></tr></thead><tbody>${rows}</tbody></table></div>`:''}</article>`;
}
function renderDesignCheck(d){
  const rows=Object.entries(d.guild_packages).flatMap(([g,packages])=>Object.entries(packages).filter(([_,p])=>p.active).map(([name,p])=>`<tr><td>${esc(g)} · ${name==='sacrifice'?'牺牲':'返场'}</td><td>${Object.values(p.components).map(v=>`${esc(v.label)} ${v.count}`).join(' / ')}</td><td>${esc(p.status)}</td></tr>`));
  return `<article class="panel"><h2>思路的配合是否齐全？</h2><p>逐个检查材料、手段和回报。参考来源为相同玩法的 Cube，当前 ${d.reference_count} 张牌在参考列表中出现过；名单只提供小幅选牌加分。</p><details><summary>查看各色组可用的牺牲与返场组件</summary><div class="table-wrap"><table><thead><tr><th>色组与思路</th><th>识别到的组件</th><th>提示</th></tr></thead><tbody>${rows.join('')}</tbody></table></div></details><p class="sub">${esc(d.limitation)} 轮抓测试还会检查实际选入牌组里的组件。</p></article>`;
}
function renderCards(){window.renderWorkspaceCards?.();}
['card-search','color-filter','role-filter'].forEach(id=>$(id).oninput=renderCards);
async function detail(name){const c=await api('/api/card?name='+encodeURIComponent(name));$('card-detail').innerHTML=`<h2>${esc(c.name)}</h2>${c.image?`<img class="card-art" src="${esc(c.image)}" alt="${esc(c.name)} 牌面" loading="lazy" referrerpolicy="no-referrer">`:''}<p>${esc(c.type)} · ${esc(c.mana_cost)} · 颜色身份 ${esc(c.identity)}</p><p class="oracle">${esc(c.text)}</p>${c.casting_notes?.length?`<p class="sub"><b>施放费用估算：</b>牌面法术力值 ${esc(c.mv)}；不使用协助时估算 ${esc(c.cast_mv)}。${c.casting_notes.map(esc).join('；')}</p>`:''}${c.commander_setup_notes?.length?`<p class="issue warning"><b>指挥官施放条件：</b>${c.commander_setup_notes.map(esc).join('；')}。默认自动组牌不会选择，需要专门配合时可在构筑参数开启。</p>`:''}${c.entry_cost_notes?.length?`<p class="issue warning"><b>进场代价：</b>${c.entry_cost_notes.map(esc).join('；')}。此项已计入评分，专门配合需结合牌组判断。</p>`:''}<p class="sub">启发式评价 ${c.quality} · 主题 ${[...c.enablers,...c.payoffs].map(key=>esc(displayLabel(key))).join(' / ')} · 部族依赖 ${Array.isArray(c.tribal)&&c.tribal.length?c.tribal.map(esc).join(' / '):'未检测到'}${c.narrow_subtypes?.length?' · 窄配合依赖 '+c.narrow_subtypes.map(esc).join(' / '):''}</p><a href="${esc(c.url)}" target="_blank" rel="noopener">查看 Scryfall 原始牌面 ↗</a>`;const art=$('card-detail').querySelector('.card-art');if(art)art.onerror=()=>{art.hidden=true;};$('card-dialog').showModal();}
$('close-dialog').onclick=()=>$('card-dialog').close();
async function analyzeRows(rows){return api('/api/analyze',{spec:spec(),cards:rows});}
async function replace(name){const candidates=await api('/api/recommend',{spec:spec(),cards:current.cards,name});$('card-detail').innerHTML=`<h2>替换 ${esc(name)}</h2><p class="sub">候选是同颜色身份、同槽位的牌。应用前重新检查密度、曲线和构筑限制，不合规时保留当前牌表。</p>`+candidates.map(c=>`<div class="swap"><b>${esc(c.name)}</b> · ${c.mv} 费 · 评价 ${c.quality}<p>${esc(c.reason)}</p><button data-add="${esc(c.name)}">应用替换</button> <button data-prefer="${esc(c.name)}">记录更偏好这张</button></div>`).join('');$('card-dialog').showModal();$('card-detail').querySelectorAll('[data-add]').forEach(b=>b.onclick=()=>guard(async()=>{setCube(await api('/api/apply-swap',{spec:spec(),cards:current.cards,remove:name,add:b.dataset.add}));$('card-dialog').close();notice('已应用替换并重新审计；旧生成记录保留。');}));$('card-detail').querySelectorAll('[data-prefer]').forEach(b=>b.onclick=()=>guard(async()=>{const f=await api('/api/feedback',{spec:spec(),winner:b.dataset.prefer,loser:name,note:'替换界面记录的人工选择'});renderFeedback(f);notice('已记录比较。');}));}
$('spec-form').onsubmit=e=>{e.preventDefault();guard(async()=>{setCube(await job('build'));await refreshRuns();view('report');});};
$('repair').onclick=()=>guard(async()=>{if(!current)throw Error('请先载入牌表');setCube(await job('repair'));await refreshRuns();view('report');});
$('analyze').onclick=()=>guard(async()=>{setCube(await api('/api/analyze',{spec:spec(),text:$('import-text').value}));view('report');notice('牌表已载入。');});
$('upload').onchange=async()=>{try{const file=$('upload').files[0];if(file){const t=await file.text();if(file.name.endsWith('.json')){const j=JSON.parse(t);if(!j.cards||!j.spec)throw Error('请选择本工具导出的 cube.json');fillSpec(j.spec);setCube(await analyzeRows(j.cards));view('report');}else $('import-text').value=t;}}catch(e){notice(e.message,true);}};
$('load-example').onclick=()=>guard(async()=>{const run=$('runs').value;if(run){const j=await api(`/exports/${encodeURIComponent(run)}/cube.json`);fillSpec(j.spec);const c=await analyzeRows(j.cards);c.run_id=run;c.solver=j.solver;c.provenance=j.provenance;setCube(c);}else{const id=$('examples').value;if(!id)throw Error('请选择一套牌表');const {text}=await api('/api/example?id='+encodeURIComponent(id));$('import-text').value=text;setCube(await api('/api/analyze',{spec:spec(),text}));}view('report');notice('已载入牌表。');});
$('runs').onchange=()=>{if($('runs').value)$('examples').value='';};$('examples').onchange=()=>{if($('examples').value)$('runs').value='';};
function renderAttachments(rows){
  if(!rows?.length)return '';
  const body=rows.map(d=>`<tr><td data-user-content>${esc(d.name)}</td><td>${d.plan==='both'?'装备或增益灵气':'仅装备'}</td><td>${Number(d.decks)}</td><td>${(d.total/d.decks).toFixed(1)}</td><td>${Number(d.low)}</td></tr>`).join('');
  return `<details><summary>装备指挥官的配合牌</summary>
    <p class="sub">只统计实际入组的装备、能产生装备的牌，以及适用的增益灵气。少于三张时建议检查配合。按牌面估计，未涵盖所有指挥官。</p>
    <div class="table-wrap"><table><thead><tr><th>指挥官</th><th>配合牌类型</th><th>牌组数</th><th>平均配合牌</th><th>少于三张的牌组</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
}
function renderCombatMix(mix){
  if(!mix)return '';
  const rows=Object.entries(mix).sort((a,b)=>b[1].decks-a[1].decks||a[0].localeCompare(b[0]));
  const body=rows.map(([color,d])=>`<tr><td>${esc(color)}</td><td>${Number(d.decks)}</td><td>${Number(d.creatures).toFixed(1)}</td><td>${Number(d.gear).toFixed(1)}</td><td>${Number(d.pressure).toFixed(1)}</td><td>${Number(d.heavy)}</td></tr>`).join('');
  return `<details><summary>实际成牌的生物与装备</summary>
    <p class="sub">按最终颜色身份统计，不含指挥官。需佩戴者的装备不含自带生物的牌。进攻支援包括部分攻击铺场、全队连击和额外战斗效果。</p>
    <div class="table-wrap"><table><thead><tr><th>最终色组</th><th>牌组数</th><th>平均生物</th><th>平均需佩戴者的装备</th><th>平均进攻支援</th><th>带至少五张此类装备的牌组</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
}
function renderStress(s){
  const groups=Object.entries(s.guilds||{}).map(([guild,value])=>{
    const sample=value.decks?`${value.decks} / ${(value.buildable_rate*100).toFixed(0)}%`:'尚无样本';
    const mana=value.buildable_rate>0?Object.values(value.ready_by_turn).map(x=>(x*100).toFixed(0)+'%').join(' / '):'—';
    return `<tr><td>${esc(guild)}</td><td>${sample}</td><td>${mana}</td></tr>`;
  }).join('');
  $('stress-result').innerHTML=`
    <p><strong>${s.trials} 桌 · 可组牌率 ${(s.buildable_rate*100).toFixed(1)}%</strong> · 组牌：${deckPolicyLabel(s.deck_policy)} · 抓牌池张数 ${esc(JSON.stringify(s.drafted_pool_sizes))} · 每包弃 ${s.cards_discarded_per_pack} 张</p>
    <div class="table-wrap"><table><thead><tr><th>预设色组</th><th>样本 / 可组牌率</th><th>第 1 / 2 / 3 / 4 回合法术力准备度</th></tr></thead><tbody>${groups}</tbody></table></div>
    ${s.bracket_check?.target?`<p>Bracket ${s.bracket_check.target} 构筑限制检查：${s.bracket_check.decks_checked} 副牌 · ${s.bracket_check.violations} 副违规 · 每副牌最多观察到 ${s.bracket_check.max_deck_game_changers} 张 Game Changers。</p>`:''}
    ${s.commander_usage?`<details><summary>实际选用 ${s.commander_usage.distinct} 位指挥官 · 最常用的前五位占 ${s.commander_usage.most_used.reduce((sum,row)=>sum+row.decks,0)} / ${s.commander_usage.decks} 副</summary><ul data-user-content>${s.commander_usage.most_used.map(row=>`<li>${esc(row.name)} × ${row.decks}</li>`).join('')}</ul></details>`:''}
    ${renderCombatMix(s.combat_mix)}
    ${renderAttachments(s.attachment_support)}
    ${s.fixing_coverage?`<p>双色牌组中，${s.fixing_coverage.both_colors} / ${s.fixing_coverage.two_color} 副选入了能覆盖两色的地。包含找地地，部分地的产色取决于场面。</p>`:''}
    ${s.early_curve?.decks?`<p>每副平均有 ${(s.early_curve.total/s.early_curve.decks).toFixed(1)} 张两费以内咒语，另有 ${(s.early_curve.excluded/s.early_curve.decks).toFixed(1)} 张因 X 或没有法术力费用而排除。每个 X 按 1 估算，不计指挥官。</p>`:''}
    ${s.role_gaps?.decks?`<p>组好的 ${s.role_gaps.decks} 副牌中，${s.role_gaps.no_wipe} 副没有扫场，${s.role_gaps.no_finisher} 副没有终结手段。按牌张标签估计。</p>`:''}
    ${s.component_check?`<p>实际组牌中 ${s.component_check.decks_with_incomplete_packages} / ${s.component_check.decks} 副的牺牲或返场组件需要复核。</p>`:''}
    ${s.draft_strength?`<p>Vintage 抓牌参考 CubeCobra 全站选牌评分：${s.draft_strength.covered} / ${s.draft_strength.total} 张有数据；其余牌沿用本项目评分。来源快照：${esc(s.draft_strength.source_last_modified)}。这不是实战胜率。</p>`:''}
    ${s.mill_pair?`<p>Painter’s Servant + Grindstone · 同时抓到 ${esc(s.mill_pair.drafted_together)} 副 · 同时入组 ${esc(s.mill_pair.played_together)} 副 · 单独入组 ${esc(s.mill_pair.played_single)} 副。入组不代表实战中完成了组合。</p>`:''}
    ${s.external_evaluation?.decks?`<p>外部评估（<a href="https://github.com/albertngo1/mtg-draft" target="_blank" rel="noopener">mtg-draft</a>）：${esc(s.external_evaluation.decks)} 副牌的平均可识别去除评价 ${esc(s.external_evaluation.mean_removal_power)}；识别 ${esc(s.external_evaluation.classified)} / ${esc(s.external_evaluation.interactions)} 张互动。${esc(s.external_evaluation.limitation)}</p>`:''}
    ${s.mana_model?.assumptions?`<details><summary>费用准备度如何计算</summary><p class="sub">${esc(s.mana_model.assumptions)}</p>${s.mana_model.hands_per_deck!=null?`<p class="sub">每副牌 ${esc(s.mana_model.hands_per_deck)} 手 · 每手观察 ${esc(s.mana_model.cards_per_hand)} 张牌。准备度抽样不影响后续轮抓。</p>`:''}</details>`:''}
    <p class="sub">${esc(s.limitation)}</p>
    <details><summary>查看抓牌包与实际组牌样例</summary><pre>${esc(JSON.stringify(s.examples,null,2))}</pre></details>`;
}
$('stress').onclick=()=>guard(async()=>{
  if(!current)throw Error('请先载入牌表');
  renderStress(await job('stress',{trials:Number($('trials').value)}));
});
$('plan').onclick=()=>guard(async()=>{const p=await job('plan',{message:$('message').value});fillSpec(p.spec);$('ai-output').innerHTML=`<h3>参数已填入构筑表单</h3><p>${esc(p.explanation||'请检查参数，再点击生成 Cube。')}</p><p>总计 ${p.spec.size} 张 · ${p.spec.mode==='commander'?'Commander':'传统 Cube'} · 互动最低 ${(p.spec.interaction_min_ratio*100).toFixed(1)}% · 曲线：${esc(({balanced:'均衡',low:'低费行动更多',late:'后期更多'})[p.spec.curve_profile])}</p>${(p.unapplied_requests||[]).length?'<div class="issue warning"><b>以下要求尚未落实：</b><br>'+p.unapplied_requests.map(esc).join('<br>')+'</div>':''}<button id="review-plan" class="primary">检查参数并生成 Cube →</button><details><summary>查看完整构筑参数</summary><pre>${esc(JSON.stringify(p.spec,null,2))}</pre></details>`;$('review-plan').onclick=()=>view('design');notice('需求已转换，请检查参数后生成。');});
$('chat').onclick=()=>guard(async()=>{if(!current)throw Error('先载入 Cube，顾问才有可分析的牌表');lastAdvice=await job('chat',{message:$('message').value});const a=lastAdvice;$('ai-output').innerHTML=`<h3>顾问建议</h3><p data-user-content>${esc(a.answer)}</p>`+(a.swaps||[]).map((s,i)=>`<div class="swap">${esc(s.remove)} → <b>${esc(s.add)}</b><p data-user-content>${esc(s.reason)}</p><button data-swap="${i}">应用并审计</button></div>`).join('')+`<p class="sub">${(a.cautions||[]).map(esc).join('<br>')}</p><details><summary>检索记录与被拒绝的建议</summary><pre>${esc(JSON.stringify({trace:a.tools,rejected:a.rejected},null,2))}</pre></details>`;$('ai-output').querySelectorAll('[data-swap]').forEach(b=>b.onclick=()=>guard(async()=>{const s=lastAdvice.swaps[Number(b.dataset.swap)];if(!current.cards.some(r=>r.name===s.remove)||current.cards.some(r=>r.name===s.add))throw Error('当前牌表已变化，请重新咨询');setCube(await api('/api/apply-swap',{spec:spec(),cards:current.cards,remove:s.remove,add:s.add}));notice('已应用建议，请查看重新审计的结果。');}));});
$('knowledge-search').onclick=()=>guard(async()=>{const k=await api('/api/knowledge?q='+encodeURIComponent($('knowledge-query').value));$('knowledge-results').innerHTML=k.map(h=>`<div class="knowledge-hit"><b>${esc(h.source)}</b><p>${esc(h.text)}</p></div>`).join('')||'<p>没有匹配片段。</p>';notice('本地检索完成。');});
let feedbackRequest=0;
function feedbackContext(){
 let target;try{target=spec();}catch{target=current?.spec||statusInfo?.presets?.commander;}
 return (target?.legality_format||'commander')+':'+(target?.mode||'commander');
}
async function refreshFeedbackStatus(){
 if(!statusInfo?.features?.feedback_scope)return;
 const context=feedbackContext(),request=++feedbackRequest;
 const result=await api('/api/feedback/status?context='+encodeURIComponent(context));
 if(request===feedbackRequest&&context===feedbackContext())renderFeedback(result);
}
document.addEventListener('cube-changed',()=>{if(activeView==='learning')refreshFeedbackStatus().catch(error=>notice(error.message,true));});
function renderFeedback(f){
 const count=Math.max(0,Number(f.comparisons)||0),minimum=Number(f.minimum)||8;
 const direct=Array.isArray(f.weights),model=f.model??(direct?f:null);
 const usable=typeof f.model_compatible==='boolean'?f.model_compatible:(direct&&f.feature_version?true:null);
 const reasons={feature_version_changed:'无法确认模型适用于当前卡牌特征，旧权重暂不使用。已有比较记录保留，可以重新训练。',catalog_changed:'牌库校验信息已变化，旧权重暂不使用。已有比较记录保留，可以重新训练。',context_changed:'这份模型的玩法不匹配，暂不使用。可以为当前玩法重新训练。',invalid_model:'上次模型数据不完整，暂用固定评分。比较记录仍可用于重新训练。',catalog_unknown:'需要核对当前牌库后才能使用这份模型。'};
 const message=reasons[f.model_reason]||(model?(usable===true?'模型与当前卡牌特征匹配，可用于个人偏好加分。':usable===false?'这份模型暂不使用，可以重新训练。':'已有偏好模型，当前后台尚未提供版本检查结果。'):'尚未训练偏好模型，当前使用固定评分。');
 $('feedback-status').innerHTML=`<p><b>已记录 ${esc(count)} 次偏好比较</b> · ${count<minimum?`再记录 ${esc(minimum-count)} 次即可训练`:'可以训练或更新偏好模型'}</p><p>${esc(message)}</p>${model?`<p class="sub">上次训练使用 ${esc(model.comparisons??'未知')} 条比较；小样本只反映个人偏好，不证明对局更强。</p><details><summary>查看上次模型的详细记录</summary><pre>${esc(JSON.stringify(model,null,2))}</pre></details>`:''}`;
}
$('save-feedback').onclick=()=>guard(async()=>{const f=await api('/api/feedback',{spec:spec(),winner:$('winner').value,loser:$('loser').value,note:$('feedback-note').value});renderFeedback(f);notice('已记录人工偏好。');});
$('train').onclick=()=>guard(async()=>{const f=await api('/api/train',{spec:spec()});renderFeedback(f);notice('偏好模型已训练。');});
function renderEngineDiagnostics(games=[]){
  const findings=new Map();
  for(const game of games)for(const finding of game.diagnostics||[]){const old=findings.get(finding.code);if(old)old.count++;else findings.set(finding.code,{...finding,count:1});}
  const abnormal=games.filter(game=>!['win','draw'].includes(game.outcome)).length;
  if(!findings.size)return abnormal?'<p class="issue">有 '+abnormal+' 局异常或未识别结果。旧记录未保存详细诊断，请下载原始日志；这些局不计作正常胜负。</p>':'';
  return '<details class="engine-diagnostics"><summary>查看引擎提示与异常原因</summary>'+[...findings.values()].map(f=>`<div class="issue ${f.severity==='error'?'error':''}"><strong>${esc(f.message)} · ${f.count} 局</strong><p>${esc(f.hint)}</p></div>`).join('')+'<p class="sub">提示根据日志症状归类，不推断是哪张牌造成，也不改变原始比赛结果分类。</p></details>';
}
function renderAdoptionGates(gates){
  const labels={hard_constraints:'合法性、颜色与密度限制',all_buildable:'测试牌组均可合法构筑',structural_mean:'结构均值改善',structural_lower_tail:'较弱牌组没有退步',structural_interval:'结构差异区间支持改善',structural_balance:'色组差距没有明显扩大',no_guild_regression:'各色组没有明显回退',native_completion:'新版正常完成情况',cross_evidence:'交叉对局有效记录充足',sampling_adequacy:'独立样本量充足',observed_cross_regression:'交叉胜负差异区间支持新版改善',cross_advantage:'交叉胜负差异区间支持新版改善',equal_start_advantage:'平衡三种先手情况后仍支持新版改善'};
  return Object.entries(gates||{}).map(([key,passed])=>`<p><strong>${passed?'✓ 通过':'未达到'}</strong> · ${esc(labels[key]||key)}</p>`).join('');
}
function renderDiagnosticActions(games,sourceType,sourceId){
  const cases=games.map((game,index)=>({game,index})).filter(({game})=>!['win','draw'].includes(game.outcome));
  if(!cases.length)return '';
  const enabled=!!statusInfo?.features?.native_diagnostic;
  return `<details><summary>复现异常：比较常驻与原生入口</summary><p class="sub">选择一局，使用原牌组、顺序和种子分别运行两种入口。共两局，不改牌表，不计入新增学习样本；可在任务区暂停或结束。这里只列前八局异常，其余原始记录仍保留。</p>${!enabled?'<p class="sub">后台更新后可用；有任务时请先让它完成。</p>':''}<div class="actions">${cases.slice(0,8).map(({game,index})=>`<button data-diagnose="${index}" data-source-type="${esc(sourceType)}" data-source-id="${esc(sourceId)}" ${enabled?'':'disabled'}>复现第 ${game.pod+1} 桌 / ${game.game+1} 局${game.policy?` · ${game.policy==='balanced'?'均衡费用':'单卡优先'}`:''}</button>`).join('')}</div></details>`;
}
$('report').insertAdjacentHTML('beforeend','<article class="panel" id="native-diagnostic-panel" hidden></article>');
function renderNativeDiagnostic(result){
  const base='/diagnostics/'+encodeURIComponent(result.diagnostic_id)+'/';
  $('native-diagnostic-panel').hidden=false;
  $('native-diagnostic-panel').innerHTML=`<h2>对局异常诊断</h2><p>${esc(result.interpretation)}</p><p class="sub">相同牌组、顺序与种子；两种入口各一局。${esc(result.limitation)}</p><div class="table-wrap"><table><thead><tr><th>入口</th><th>结果</th><th>实际方式</th></tr></thead><tbody>${result.games.map(game=>`<tr><td>${game.requested_backend==='resident'?'常驻入口':'Forge 原生命令入口'}</td><td>${esc(({win:'正常胜负',draw:'正常和局',engine_error:'引擎报错',engine_timeout:'引擎时限',process_timeout:'进程超时',unrecognized:'未识别'})[game.outcome]||game.outcome)}</td><td>${esc(({'resident-1':'常驻引擎',isolated:'独立进程'})[game.backend]||game.backend)}</td></tr>`).join('')}</tbody></table></div>${renderEngineDiagnostics(result.games)}<div class="actions"><a href="${base}report.md">诊断报告</a><a href="${base}report.json">完整结果</a><a href="${base}evidence.zip">下载牌组与日志</a></div>`;
}
document.addEventListener('click',event=>{
  const button=event.target.closest('button[data-diagnose]');if(!button)return;
  guard(async()=>{const result=await job('diagnose-game',{source_type:button.dataset.sourceType,source_id:button.dataset.sourceId,game_index:Number(button.dataset.diagnose)});renderNativeDiagnostic(result);view('report');$('native-diagnostic-panel').scrollIntoView({block:'start'});notice('两种入口的复现已保存；原有结果与 Cube 均保留。');});
});
function renderStarts(data){
 if(!data?.games)return '';
 const rows=Object.entries(data.groups).map(([name,row])=>`<tr><td>${esc(name)}</td><td>${Number(row.starts)}</td><td>${Number(row.seats)}</td></tr>`).join('');
 return `<details><summary>实际先手</summary><p>可确认先手的 ${Number(data.games)} 局中，先手赢了 ${Number(data.wins)} 局。另有 ${Number(data.missing)} 局无法确认先手，已排除。</p>
 <p class="sub">轮换的是座次，实际先手由 Forge 决定。</p>
 <div class="table-wrap"><table><thead><tr><th>最终色组</th><th>先手次数</th><th>出场人次</th></tr></thead><tbody>${rows}</tbody></table></div></details>`;
}
function renderCrossStarts(data,passed){
 const x=data?.starts;
 if(!x)return '';
 const interval=data.equal_start_interval;
 const pct=n=>(Number(n)*100).toFixed(1);
 const verdict=passed?'等权比较也支持新版。':'等权比较未能确认新版占优。';
 const result=interval?`<p>等权差值为 ${pct(data.equal_start_difference)}%，95% 区间为 ${pct(interval[0])}% 至 ${pct(interval[1])}%。</p><p>${verdict}</p>`:'<p>先手样本不足，无法可靠估算区间。</p>';
 return `<article><h3>交叉对局的实际先手</h3>
 <p>旧版先手 ${Number(x.old)} 次，新版先手 ${Number(x.new)} 次，固定对手先手 ${Number(x.anchor)} 次。另有 ${Number(x.missing)} 局无法确认先手，未计入等权比较。</p>
 ${result}<p class="sub">三种先手情况各占三分之一，比较新版与旧版获胜比例之差。按原轮抓桌重采样估算区间。</p><p class="sub">每种先手至少覆盖 6 桌，至少 90% 的已完成对局可确认先手，且等权差值的 95% 区间下限高于零，才通过此项检查。</p></article>`;
}
function renderCardMode(info){
 if(!info)return '';
 return info.active?'实验模式已启用。仅在独立副本中允许 AI 尝试使用十张非地牌，不改变牌面异能。':info.requested?'实验模式未能启用。本次使用原有牌张脚本。':'本次使用原有牌张脚本。';
}
function renderCardReview(result){
 const mode=renderCardMode(result.engine?.ai_cards);
 if(!mode)return '';
 const data=result.coverage?.ai_cards;
 const list=(title,names)=>names?.length?'<details><summary><span>'+title+'</span> ('+names.length+')</summary><ul>'+names.map(n=>'<li>'+esc(n)+'</li>').join('')+'</ul></details>':'';
 return '<article><h3>Forge 试打用牌</h3><p>'+mode+'</p>'+list('本套 Cube 中已适配的牌',data?.adapted)+list('仍有 AI 使用限制的非地牌',data?.restricted)+(data?.restricted?.length?'<p class="sub">这些牌的施放次数可能偏低。请结合牌面和实际配合判断强度。</p>':'')+'</article>';
}
function renderActivationReview(review){
 if(!review?.examples)return '';
 const heading='<article><h3>未施放也能发挥作用的牌</h3>';
 if(!review.examples.length)return heading+'<p>本次训练没有记录到仅启动、未施放的牌。</p></article>';
 const intro=heading+'<p class="sub">训练对局中，施放或启动异能都算使用。同一张牌每局最多加分一次，自动触发单独列出。下表按只启动、未施放的局数列出前八张。</p>';
 const rows=review.examples.map(s=>'<tr><td>'+esc(s.name)+'</td>'+[s.deck_games,s.cast_games,s.used_games-s.cast_games,s.activated,s.triggered].map(n=>'<td>'+Number(n)+'</td>').join('')+'</tr>').join('');
 return intro+'<div class="table-wrap"><table><thead><tr><th>牌名</th><th>入组局数</th><th>施放局数</th><th>仅启动局数</th><th>启动次数</th><th>触发次数</th></tr></thead><tbody>'+rows+'</tbody></table></div></article>';
}
function renderOpeningCycles(data){
 if(!data?.total)return '';
 const row=(name,stats)=>'<tr><td>'+esc(name)+'</td>'+['cycles','own','off','ability','attack','quiet'].map(key=>'<td>'+Number(stats[key])+'</td>').join('')+'</tr>';
 const groups=Object.entries(data.groups).sort(([a],[b])=>a.localeCompare(b)).map(([name,stats])=>row(name,stats)).join('');
 return '<article><h3>前四个完整行动周期</h3><p class="sub">每个周期从自己的回合开始，到下个己方回合前结束。只统计打到第五个己方回合的座位。每个周期按表中从左到右第一个符合的行动计一次。下地和自动触发不计入，未记录行动也可能是留费等待。</p>'+
  '<div class="table-wrap"><table><thead><tr><th>最终色组</th><th>完整周期</th><th>己方回合施法</th><th>其他回合施法</th><th>启动异能</th><th>宣告进攻</th><th>未记录行动</th></tr></thead><tbody>'+
  row('全部',data.total)+groups+'</tbody></table></div></article>';
}
function renderOpeningActions(data){
 if(!data?.total)return '';
 const ratio=(row,key)=>Number(row[key+'_seats'])?Number(row[key])+'/'+Number(row[key+'_seats']):'—';
 const row=(name,stats)=>'<tr><td>'+esc(name)+'</td><td>'+ratio(stats,'cast')+'</td><td>'+ratio(stats,'attacked')+'</td></tr>';
 const groups=Object.entries(data.groups).sort(([a],[b])=>a.localeCompare(b)).map(([name,stats])=>row(name,stats)).join('');
 return '<article><h3>前期行动</h3><p class="sub">每局每个座位只统计一次，须打到相应的己方回合。只计己方回合施放的咒语。宣告进攻即计入，即使被阻挡。</p>'+
  '<div class="table-wrap"><table><thead><tr><th>最终色组</th><th>前两回合施法</th><th>前五回合进攻</th></tr></thead><tbody>'+
  row('全部',data.total)+groups+'</tbody></table></div></article>';
}
function renderLifeReview(f,base){
 const review=f.summary?.life_review;
 if(!review)return '';
 const h=review.highlight;
 const game=h&&f.games.find(g=>g.pod===h.pod&&g.game===h.game);
 const link=game?.log?`<p><a href="${base+encodeURIComponent(game.log)}">第 ${Number(h.pod)+1} 桌第 ${Number(h.game)+1} 局。第 ${Number(h.turn)} 回合胜者剩 ${Number(h.life)} 点生命，落后 ${Number(h.gap)} 点。</a></p>`:'';
 return `<article><h3>胜者血量回顾</h3>
 <p>可追踪胜局 ${Number(review.sampled)}/${Number(review.wins)}。从全桌第 ${Number(review.after_turn)} 回合结束后开始，按胜者自己的回合开始时统计。</p>
 <p>有 ${Number(review.behind)} 局胜者曾落后至少 ${Number(review.gap_threshold)} 点生命，有 ${Number(review.low)} 局曾剩 ${Number(review.low_threshold)} 点或更少。</p>
 ${link}<p class="sub">两项可重叠，血量只能反映部分局势。</p></article>`;
}
function renderForge(f){const s=f.summary,base='/matches/'+encodeURIComponent(f.match_id)+'/';$('forge-result').innerHTML=`<div class="metrics"><div class="metric"><b>${s.completed}/${s.games}</b><small>正常完成 / 已运行</small></div><div class="metric"><b>${s.outcomes.win||0}</b><small>分出胜负</small></div><div class="metric"><b>${(s.outcomes.engine_timeout||0)+(s.outcomes.process_timeout||0)}</b><small>超时</small></div><div class="metric"><b>${s.outcomes.engine_error||0}</b><small>引擎错误</small></div></div>${renderCardReview(f)}${renderOpeningActions(s.opening_actions)}${renderOpeningCycles(s.opening_cycles)}${renderStarts(s.turn_order)}${renderLifeReview(f,base)}${renderEngineDiagnostics(f.games)}${f.spec?.mode==='classic'?'':renderDiagnosticActions(f.games,'match',f.match_id)}${f.skipped_games?`<p>因牌组未获引擎支持跳过 ${f.skipped_games} 个配对，原始牌组未更改。</p>`:""}<p>Forge ${esc(f.engine.version)} · 组牌：${deckPolicyLabel(f.spec?.deck_policy)} · ${s.executed_games??s.games} 局新运行 / ${s.reused_games??0} 局复用 · ${f.pods} 桌 · 每桌 ${f.games_per_pod} 局 · ${f.rules.deck_total_exported??60} 张${(f.rules.commander_in_total??true)?"含指挥官":"传统牌组"} · ${f.rules.starting_life} 点生命</p>${f.execution?`<p>同时最多 ${f.workers} 局 · 组牌与对局并行 · 耗时 ${f.execution.wall_seconds.toFixed(1)} 秒 · 正常完成的独立轮抓桌 ${s.completed_draft_pods} 桌。</p>`:""}<div class="actions"><a href="${base}report.md">实战报告</a><a href="${base}report.json">结构化结果</a><a href="${base}evidence.zip">下载全部牌组与日志</a></div><div class="table-wrap"><table><thead><tr><th>桌 / 局</th><th>结果</th><th>先手</th><th>胜者</th><th>总回合</th><th>原始日志</th></tr></thead><tbody>${f.games.map(r=>`<tr><td>${r.pod+1} / ${r.game+1}</td><td>${esc(({win:'胜负',draw:'正常和局',engine_timeout:'引擎时限',process_timeout:'进程超时',engine_error:'引擎报错',unrecognized:'未识别'})[r.outcome]||r.outcome)}</td><td>${esc(r.first_player||'—')}</td><td>${esc(r.winner||'—')}</td><td>${r.turns??'—'}</td><td><a href="${base+encodeURIComponent(r.log)}">日志</a></td></tr>`).join('')}</tbody></table></div><details><summary>颜色身份的观测胜率（少量样本仅供检查）</summary><pre>${esc(JSON.stringify(s.guilds,null,2))}</pre></details><details><summary>这几桌实际抓到的牌与组牌</summary><pre>${esc(JSON.stringify(f.tables.map(t=>({pod:t.pod,decks:t.decks})),null,2))}</pre></details><p class="sub">${esc(f.limitation)} 未运行的轮抓桌数：${f.skipped_pods}。牌张支持 ${f.coverage.supported}/${f.coverage.total}。未实现：${(f.coverage.missing||[]).map(esc).join(", ")||"无"}。</p>`;
 if(f.learning)$('forge-result').insertAdjacentHTML('beforeend',classicLearningSummary(f.learning,f.spec.legality_format));
 if(f.learning_error)$('forge-result').insertAdjacentHTML('beforeend','<p>实战记录已保存，自动学习未完成。请重试更新模型。</p>');
}
async function refreshForge(){const f=await api('/api/forge/status');$('forge-status').textContent=f.available?'● Forge '+f.version+' 已就绪':f.reason;const h=await api('/api/forge/matches');$('forge-history').innerHTML='<option value="">选择记录…</option>'+h.map(id=>`<option>${esc(id)}</option>`).join('');}
$('forge-run').onclick=()=>guard(async()=>{if(!current)throw Error('请先载入一套 Cube');const f=await job('forge',{pods:Number($('forge-pods').value),games_per_pod:Number($('forge-games').value),clock_seconds:Number($('forge-clock').value),workers:Number($('forge-workers').value)});renderForge(f);await refreshForge();if(f.learning||f.learning_error)requestModelStatus();$('forge-history').value=f.match_id;notice('Forge 实战已完成，原始日志与牌组已保存。');});
$('forge-load').onclick=()=>guard(async()=>{const id=$('forge-history').value;if(!id)throw Error('请选择实战记录');renderForge(await api('/matches/'+encodeURIComponent(id)+'/report.json'));notice('已载入真实对局记录。');});
refreshForge().catch(e=>{$('forge-status').textContent=e.message;});
$('report').insertAdjacentHTML('beforeend',`<article class="panel" id="optimization-panel"><span class="eyebrow">DRAFT → PLAY → REVISE → VALIDATE</span><h2>用实战数据改进 Cube</h2><p>结合实际施放、终结与轮抓牌组缺口生成替换，保留独立轮抓桌验证，再让新旧牌组同桌对局。原版保留，导出带证据的新版本。</p><div class="fields"><label>评估规模<select id="optimization-profile"><option value="quick">快速排错</option><option value="standard" selected>标准改进（推荐）</option><option value="deep">深入评估</option></select></label><label>单轮最多替换<select id="optimization-swaps"><option value="">随评估规模</option><option value="10">10 张 · 小幅微调</option><option value="24">24 张 · 常规改进</option><option value="48">48 张 · 较大调整</option><option value="60">60 张 · 大幅调整</option></select></label><label>同时进行的对局<select id="optimization-workers"><option value="0">自动安排</option></select></label></div><label>候选搜索<select id="optimization-search"><option value="full">完整比较（推荐，已并行加速）</option><option value="adaptive">实验分轮筛选（可能漏掉好方案）</option></select></label><label>候选评分计算<select id="optimization-scoring"><option value="auto">自动选择更快的方式（推荐）</option><option value="cpu">CPU 批量评分</option><option value="gpu">尝试 GPU 评分</option></select></label><p id="optimization-budget" class="sub"></p><div class="actions"><button id="optimize-run" class="primary">运行实战改进</button><label>已有改进记录<select id="optimization-history"><option value="">选择记录…</option></select></label><button id="optimization-load">查看改进记录</button></div><p class="sub">先完成训练和候选选择，再冻结牌表做独立验证。预算较大的评估可能需要较长时间。替换数是上限；只有通过检查的牌才会替换，不会凑满数量。</p><div id="optimization-result"></div></article>`);
function renderOptimization(o){const p=o.structural,base='/optimizations/'+encodeURIComponent(o.optimization_id)+'/';$('optimization-result').innerHTML=`<h3>${o.status==='provisional'?'暂定改进版':'实验候选：部分门槛未通过'}</h3><div class="metrics"><div class="metric"><b>${o.swaps.length}</b><small>实际替换 / 上限 ${o.budget?.max_swaps??24}</small></div><div class="metric"><b>${(p.mean_difference*100).toFixed(2)}</b><small>结构指标变化（百分点）</small></div><div class="metric"><b>${o.forge_after.completed}/${o.forge_after.attempted}</b><small>新版独立对局完成</small></div><div class="metric"><b>${o.cross.new_wins||0} : ${o.cross.old_wins||0}</b><small>交叉对局新 : 旧获胜局数</small></div></div><p>候选评分实际使用：${esc(o.revision.provenance?.scoring?.backend||"CPU").toUpperCase()}。</p><p>独立 ${o.budget?.structural_pods??100} 桌 / ${(o.budget?.structural_pods??100)*3} 副牌组：结构均值 ${(p.mean_before*100).toFixed(2)} → ${(p.mean_after*100).toFixed(2)}；较弱牌组第10百分位 ${(p.p10_before*100).toFixed(2)} → ${(p.p10_after*100).toFixed(2)}；色组差 ${(p.gap_before*100).toFixed(2)} → ${(p.gap_after*100).toFixed(2)}。这些指标不是胜率。</p>${renderSpeedDetails(o)}${renderActivationReview(o.training?.activation_review)}${renderCrossStarts(o.sampling?.cross,o.gates?.equal_start_advantage)}<p>训练 ${o.training.completed}/${o.training.attempted} 局；旧版测试 ${o.forge_before.completed}/${o.forge_before.attempted} 局；交叉 ${o.cross_games} 局，固定第三副牌并轮换座位。</p><div class="actions"><button id="load-revision">载入这套新版本</button><a href="${base}report.md">评估与决策报告</a><a href="${base}swaps.csv">替换清单</a><a href="${base}evidence.zip">优化证据包</a><a href="/exports/${encodeURIComponent(o.revision.run_id)}/cube.csv">${o.revision.cards.length} 张新版 CSV</a></div><div class="table-wrap"><table><thead><tr><th>移出</th><th>加入</th><th>颜色</th><th>依据</th></tr></thead><tbody>${o.swaps.map(s=>`<tr><td>${esc(s.remove)}</td><td>${esc(s.add)}</td><td>${esc(s.identity)}</td><td>轮抓可用 ${s.draft_usage.eligible_pool||0} 次 / 入组 ${s.draft_usage.included||0} 次；${s.forge_usage.deck_games ? `训练实战 ${s.forge_usage.deck_games} 局 / 施放 ${s.forge_usage.casts||0} 次` : "暂无实战入组样本"}${s.forge_usage.used_games==null?'':`<br><small>使用 ${Number(s.forge_usage.used_games)} 局，启动 ${Number(s.forge_usage.activated)} 次，触发 ${Number(s.forge_usage.triggered)} 次</small>`}</td></tr>`).join('')}</tbody></table></div>${o.sampling?`<p>交叉对局来自 ${o.sampling.cross.independent_pods} 个原轮抓桌；样本门槛：${o.sampling.adequate?"通过":"不足，保留为实验候选"}。新旧差的整桌重采样 95% 区间：${o.sampling.cross.pod_bootstrap95?.map(v=>(v*100).toFixed(1)+"%").join(" 至 ")||"暂无"}。</p>`:""}<details><summary>各项采用门槛</summary>${renderAdoptionGates(o.gates)}</details><p class="sub">${esc(o.limitation)}</p>`;$('load-revision').onclick=()=>guard(async()=>{setCube(o.revision);renderOptimization(o);await refreshRuns();notice('已载入独立保存的新版本；原版保留。');});}
async function refreshOptimizations(){const ids=await api('/api/optimizations');$('optimization-history').innerHTML='<option value="">选择记录…</option>'+ids.map(id=>`<option>${esc(id)}</option>`).join('');}
$('optimize-run').onclick=()=>guard(async()=>{if(!current)throw Error('请先载入三人 Commander Cube');const result=await job('optimize',{clock_seconds:120,profile:$('optimization-profile').value,max_swaps:$('optimization-swaps').value?Number($('optimization-swaps').value):null,workers:Number($('optimization-workers').value),scoring_backend:$('optimization-scoring').value,search_mode:$('optimization-search').value});renderOptimization(result);await refreshOptimizations();$('optimization-history').value=result.optimization_id;await refreshRuns();notice('实战反馈与独立验证完成，新版本已保存。');});
$('optimization-load').onclick=()=>guard(async()=>{const id=$('optimization-history').value;if(!id)throw Error('请选择改进记录');renderOptimization(await api('/optimizations/'+encodeURIComponent(id)+'/report.json'));notice('已载入实战反馈与新旧对比记录。');});
refreshOptimizations().catch(e=>notice(e.message,true));

function configureExperiments(){
  const r=statusInfo.experiments.resources;
  for(const id of ['forge-workers','optimization-workers','deck-study-workers']){
    if(!$(id))continue;
    const selected=Number($(id).value)||0;
    $(id).innerHTML=`<option value="0">自动（${r.dynamic?'起始':'当前最多'} ${r.automatic} 局${r.dynamic?'，随剩余内存调整':''}）</option>`+[1,2,3,4,6,8].filter(n=>n<=r.maximum||n===selected).map(n=>`<option value="${n}">最多同时 ${n} 局${n>r.maximum?'（当前资源不足）':''}</option>`).join('');
    $(id).value=String(selected);
  }
  const freeMemory=r.available_memory_bytes==null?NaN:Number(r.available_memory_bytes);
  const memoryContext=Number.isFinite(freeMemory)&&freeMemory>=0?`页面更新时系统空闲约 ${(freeMemory/1e9).toFixed(1)} GB；新任务建议起始 ${r.automatic} 局。${r.maximum<Math.min(8,Math.max(1,Math.floor((r.cpu_count||1)/2)))?`按当前可用内存，新任务最多建议 ${r.maximum} 局。`:''}`:'';
  if($('execution-resource-context')){$('execution-resource-context').textContent=memoryContext;$('execution-resource-context').hidden=!memoryContext;}
  $('execution-hint').textContent=r.dynamic?`自动模式会检查剩余内存，逐步增加同时对局数（本机上限 ${r.ceiling} 局）；内存紧张时减少新开局，正在进行的对局正常完成。增加不同轮抓桌通常比同桌反复打更有帮助；每桌至少3局换座。`:'当前后台仍使用固定并行数；本轮任务结束后关闭并重新打开助手，可启用动态安排。';
  function updateBudget(){
    const b=statusInfo.experiments.profiles[$('optimization-profile').value];
    const cap=$('optimization-swaps').value||b.max_swaps;
    $('optimization-budget').textContent=`训练 ${b.training_pods} 桌 / ${b.training_pods*3} 局；新旧各 ${b.holdout_pods} 桌 / ${b.holdout_pods*3} 局；另做交叉对局（最多 ${b.maximum_cross_games} 局）。独立结构检查 ${b.structural_pods} 桌。最多替换 ${cap} 张。${b.profile==='quick'?'快速档只用于排错，不能据此确认新版本更强。':''}`;
  }
  $('optimization-profile').onchange=updateBudget;$('optimization-swaps').onchange=updateBudget;updateBudget();
}

let startupNotice='';
function showStartupNotice(message,error=false){startupNotice=message;notice(message,error);}
async function startupRead(path){
  for(let failures=0;;){
    try{return await api(path);}
    catch(error){
      if(!error.retryable||++failures>3||window.cubeServiceClosed)throw error;
      showStartupNotice('本地助手暂时未响应，正在重新连接…');
      await new Promise(resolve=>setTimeout(resolve,failures*1500));
    }
  }
}
let startupLoading=false;
async function startApp(){
  if(startupLoading||window.cubeReady||window.cubeServiceClosed)return;
  startupLoading=true;$('startup-retry').disabled=true;
  try{
    // Load first so a partial response cannot duplicate options on a retry.
    const status=await startupRead('/api/status');
    const examples=await startupRead('/api/examples');
    const library=await startupRead('/api/library');
    if(window.cubeServiceClosed)return;
    statusInfo=status;$('application-version').textContent='Cube 助手 '+statusInfo.version;configureExperiments();
    if(!window.workspaceHasDraftEdits?.())fillSpec(statusInfo.presets.commander);
    $('connection').textContent='● 本地服务已连接';$('snapshot').textContent='合法性快照 '+statusInfo.snapshot;
    $('catalog-count').textContent=statusInfo.cards.toLocaleString();$('knowledge-count').textContent=statusInfo.knowledge_chunks;
    if(window.updateAIStatus)updateAIStatus(statusInfo.gpt);renderFeedback(statusInfo.feedback);
    const filter=$('color-filter');
    if(!filter.dataset.startupLoaded){filter.innerHTML+=[...'WUBRG','UW','BU','BR','GR','GW','BW','RU','BG','RW','GU','C'].map(g=>`<option>${g}</option>`).join('');filter.dataset.startupLoaded='1';}
    const selected=$('examples').value;
    $('examples').innerHTML='<option value="">选择牌表…</option>'+examples.map(x=>`<option value="${esc(x.id)}">${esc(x.label)}</option>`).join('');
    $('examples').value=selected;await refreshRuns(library);
    if(startupNotice&&$('notice').textContent===startupNotice)$('notice').hidden=true;
    startupNotice='';await window.restoreWorkspace?.();
    if(window.cubeServiceClosed)return;
    $('startup-retry').hidden=true;lock(false);window.cubeReady=true;document.dispatchEvent(new Event('cube-ready'));
  }catch(error){
    if(!window.cubeServiceClosed){$('connection').textContent='● 本地服务未连接';$('startup-retry').hidden=false;showStartupNotice(error.message+' 请使用“重新连接本地助手”重试。',true);}
  }finally{startupLoading=false;$('startup-retry').disabled=false;}
}
$('startup-retry').onclick=()=>startApp();
startApp();

function renderBracketReport(b){return `<article class="panel"><h2>构筑目标：Bracket ${b.target} · ${esc(b.name)}</h2><p>主牌平均评价 ${b.main_mean}（项目目标 ${b.project_mean_band.join('–')}）· 高评价主牌 ${b.high_quality_main}/${b.project_high_quality_limit} · 指挥官平均评价 ${b.commander_mean}</p><p>整个 Cube 的 Game Changers ${b.game_changers.length}/${b.cube_gc_limit} · 组牌后的每副牌上限：${b.official_deck_gc_limit??'不限'}，含指挥官与地牌。</p><details><summary>查看 Game Changers 与标准来源</summary><p>${b.game_changers.map(esc).join(' · ')||'无'}</p><p>核验日期 ${esc(b.reviewed)} · ${b.sources.map((u,i)=>`<a href="${esc(u)}" target="_blank" rel="noopener">官方资料 ${i+1}</a>`).join(' · ')}</p></details><p class="sub">${esc(b.limitation)}</p></article>`;}

$('report').insertAdjacentHTML('beforeend',`<article class="panel" id="performance-panel"><h2>运行加速与实战学习</h2><div id="performance-summary">正在检查…</div><div class="actions"><button id="calibrate-speed">为这台电脑测速并自动设置</button><label>测速范围<select id="calibration-mode"><option value="quick">常用并行数与配置</option><option value="full">完整范围（含 6／8 局，耗时更长）</option></select></label><label>测速后优先考虑<select id="calibration-goal"><option value="balanced">均衡速度与内存（推荐）</option><option value="speed">尽快完成</option><option value="memory">尽量少占内存</option></select></label><button id="learn-games">更新实战评分模型</button></div><p class="sub">测速使用当前 Cube，重复运行固定比赛来比较速度，可能需要十几分钟或更久。只采用对局结果一致且正常完成数量足够的设置。均衡模式在最快耗时的 15% 以内优先低内存；也可以选择速度或内存优先。重复测速不计为新增学习样本。</p><div id="calibration-result"></div><p class="sub">传统轮抽完成新对局后自动检查学习数据。指挥官在实战改进后更新。两类模型分开验证。</p><div id="learning-result"></div></article>`);
let performanceRequest=0;
function classicScope(){
 const [fmt,mode]=feedbackContext().split(':');
 return mode==='classic'?fmt:'';
}
function requestModelStatus(){
 $('learning-result').innerHTML='';
 refreshPerformance().catch(e=>{$('performance-summary').textContent=e.message;});
}
document.addEventListener('cube-changed',requestModelStatus);
document.addEventListener('cube-ready',requestModelStatus);
$('mode').addEventListener('change',requestModelStatus);
$('advanced').addEventListener('change',requestModelStatus);
async function refreshPerformance(){
 const request=++performanceRequest,fmt=classicScope();
 $('performance-summary').textContent='正在检查…';
 let p;
 try{p=await api('/api/performance'+(fmt?'?classic='+encodeURIComponent(fmt):''));}
 catch(error){if(request===performanceRequest&&fmt===classicScope())throw error;return;}
 const m=p.learning.latest;
 if(request!==performanceRequest||fmt!==classicScope())return;
 $('learn-games').textContent=fmt?'更新传统轮抽模型':'更新指挥官模型';
 if(fmt){
   $('performance-summary').innerHTML=classicLearningSummary(m,fmt,p.learning.active,p.learning.latest_compatible);
 }else{
 $('performance-summary').innerHTML=`<p>Forge：${p.forge.backend==='resident'?'常驻引擎，复用已加载牌库':'每局独立启动'} · 缓存 ${p.cache.entries} 条。</p><p>自动测速：${p.tuning===undefined?'后台仍是旧版本，请在当前任务完成后关闭并重开助手':p.tuning.calibrated?`已保存测速，参考同时 ${p.tuning.workers} 局；运行时仍按空闲资源调整`:'尚未校准，按空闲资源安排'}。</p><p>GPU：${esc(p.gpu.device||p.gpu.reason||'不可用')}；评分按实测选择 CPU 或 GPU，组件不可用时回退 CPU。</p><p>实战模型：${p.learning.active?'已通过当前引擎的独立验证并启用':'使用固定评分'}${m?`；最近报告 ${m.games} 局 / ${m.independent_groups} 组不同牌组。${p.learning.latest_compatible===false?'该历史报告的引擎、牌库、证据校验或拆分规则与当前版本不同，记录已保留；请重新学习，记录不足时再积累新对局':`最近结果：${m.active?'通过采用门槛':m.status==='insufficient_data'?'数据不足，等待更多对局':'保留为研究候选，未启用'}`}`:''}。</p>`+(learningSourceText(m)?`<p>${esc(learningSourceText(m))}</p>`:'');
 }
 const compat=p.forge.compatibility;
 if(!$('forge-compat-panel'))$('performance-summary').insertAdjacentHTML('afterend',`<div id="forge-compat-panel"><p id="forge-compat-status"></p><p id="forge-card-mode"></p><div class="actions"><label>对局兼容修复<select id="forge-compat-mode"><option value="auto">自动启用已验证修复（推荐）</option><option value="ai">实验模式（含十张牌的 AI 适配）</option><option value="off">使用原始 Forge</option></select></label><button id="forge-compat-save">保存引擎设置</button></div><p class="sub">自动模式修复部分模式咒语的崩溃。实验模式还允许 AI 尝试使用十张受限非地牌，可能影响决策。原始文件保留。对局缓存、测速与模型按引擎配置区分。</p></div>`);
 $('forge-compat-status').textContent=compat?.active?'兼容修复已启用：模式咒语检查的控制者上下文。':compat?.reason==='disabled'?'当前使用原始 Forge，兼容修复已关闭。':compat?.reason==='different_engine'?'当前 Forge 版本与修复不匹配，使用原引擎。':compat?.reason==='asset_verification_failed'?'兼容组件校验未通过，已安全停用；请重新安装完整版本。':'兼容组件尚未安装或完成验证，使用原引擎。';
 $('forge-card-mode').textContent=renderCardMode(p.forge.ai_cards);
 const compatSelect=$('forge-compat-mode');
 if(compatSelect.dataset.edited!=='true')compatSelect.value=compat?.mode||'auto';
 compatSelect.onchange=()=>{compatSelect.dataset.edited='true';};
 $('forge-compat-save').onclick=()=>guard(async()=>{await api('/api/forge/compatibility',{mode:compatSelect.value});delete compatSelect.dataset.edited;await refreshPerformance();notice('引擎设置已保存，后续任务使用新设置。');});
}
function classicLearningSummary(r,fmt,active,compatible=true){
 const rate=r?.observed?.early_activity;
 const parts=['<h3>'+esc(fmt.slice(0,1).toUpperCase()+fmt.slice(1))+'</h3><p>两人对局累计学习记录</p>'];
 if(active!==undefined)parts.push('<p>'+(active?'已启用通过验证的两人对局模型':'使用固定评分')+'</p>');
 if(!compatible&&r)parts.push('<p>历史报告与当前版本不兼容，请重新学习。</p>');
 else if(!r)parts.push('<p>完成新的两人对局后会自动检查学习数据。</p>');
 else {
   parts.push('<p>可用于学习的对局 '+esc(r.games)+' · 轮抽桌 '+esc(r.independent_groups)+' · 牌池来源 '+esc(r.independent_cube_families)+'</p>');
   if(Number.isFinite(rate))parts.push('<p>前四个完整周期的行动率 '+(rate*100).toFixed(1)+'% · 玩家出场 '+esc(r.observed.players)+'</p>');
   parts.push('<p>引擎不匹配 '+esc(r.excluded_engine_games)+' · 牌池不匹配 '+esc(r.excluded_pool_games)+' · 证据不一致 '+esc(r.excluded_evidence_games)+' · 周期不足 '+esc(r.censored_games)+'</p>');
   parts.push('<p>'+(r.active?'本次模型通过验证。':r.status==='insufficient_data'?'需要更多独立牌池与轮抽桌，本次没有启用新模型。':'本次模型未通过验证，保留之前的评分。')+'</p>');
 }
 parts.push('<p class="sub">行动包括施放咒语、主动异能或宣攻。同一桌的配对留在同一组，缓存对局不重复计数。行动率不等于胜率。</p>');
 return parts.join('');
}
function learningSourceText(r){
 if(!Number.isFinite(r?.independent_cube_families))return '';
 let text=`相近 Cube 合并为 ${r.independent_cube_families} 组来源`;
 if(Number.isFinite(r.test_independent_sources))text+=`，最终测试覆盖 ${r.test_independent_sources} 组`;
 text+='。检测到的相近改版和重复牌组会留在同一拆分内。';
 if(Number.isFinite(r.test_independent_sources)&&r.test_independent_sources<3)text+='采用至少需要 3 组测试来源。请增加不同牌池的对局；只重复同一 Cube 不会增加来源数量。';
 return text;
}
function renderLearning(r){
 if(r.format?.startsWith('classic:')){
   $('learning-result').innerHTML=classicLearningSummary(r,r.format.slice(8));
   return;
 }
 const improvement=Number(r.relative_improvement),testGroups=r.split_groups?.test;
 const sourceSummary=learningSourceText(r)?`<p>${esc(learningSourceText(r))}</p>`:'';
 $('learning-result').innerHTML=`<h3>这次实战学习${r.active?'通过了验证':r.status==='insufficient_data'?'需要更多数据':'未达到采用门槛'}</h3><p>${esc(r.games)} 局 / ${esc(r.independent_groups)} 组不同牌组${testGroups?`，其中 ${esc(testGroups)} 组用于最终测试`:''}。</p>${sourceSummary}${r.reason?`<p>${esc(r.reason)}</p>`:''}${Number.isFinite(improvement)?`<p>保留数据上的预测误差比简单基准${improvement>=0?'低':'高'} ${(Math.abs(improvement)*100).toFixed(1)}%。${r.active?'已超过本次采用门槛。':'尚不能据此稳定改善评分，继续使用已有有效模型或固定评分。'}</p>`:''}<p class="sub">${r.excluded_engine_games?`引擎版本不同或实际入口无法核实，排除 ${esc(r.excluded_engine_games)} 次记录。`:''}${r.excluded_evidence_games?`原始日志与正常胜负标签不符，排除 ${esc(r.excluded_evidence_games)} 次记录。`:''}${r.excluded_pool_games?`牌池来源无法核对，跳过 ${esc(r.excluded_pool_games)} 次记录，原文件保留。`:''}${r.censored_games?`观察周期不足，跳过 ${esc(r.censored_games)} 次记录。`:''} 异常和重复比赛不参加训练。预测的是 Forge AI 的行动表现，不是人类娱乐性或牌力认证。当前是否启用以本页引擎与模型状态为准。</p>`;
}
$('learn-games').onclick=()=>guard(async()=>{const r=await job('learn-games');if(!r.format?.startsWith('classic:')&&!classicScope())renderLearning(r);else $('learning-result').innerHTML='';await refreshPerformance();notice(r.status==='insufficient_data'?'已完成检查；对局数据不足，继续积累后再学习。':'历史实战学习与分组检查完成。');});
if(window.cubeReady)requestModelStatus();

function renderSpeedDetails(o){
 const search=o.search,timing=o.timings;
 return `${search?`<p>搜索 ${search.proposals} 个候选，${search.full_evaluations} 个完成完整开发轮抓；复用 ${search.reused_tables} 桌，重新轮抓 ${search.redrafted_tables} 桌。${search.approximate?'分轮筛选可能遗漏候选；采用前均已通过完整开发检查。':''}</p>`:''}${timing?`<details><summary>查看各阶段耗时</summary><p class="sub">部分阶段重叠执行，时间不能直接相加。</p><table><thead><tr><th>阶段</th><th>耗时</th><th>状态</th></tr></thead><tbody>${timing.stages.map(s=>`<tr><td>${esc(({development_drafts:'开发轮抓',training_forge:'训练对局',training_trace_analysis:'训练记录分析',candidate_search:'筛选替换',holdout_structure_before:'原版结构验收',holdout_structure_after:'新版结构验收',holdout_forge_before:'原版实战验收',holdout_forge_after:'新版实战验收',holdout_trace_before:'原版记录分析',holdout_trace_after:'新版记录分析',cross_forge:'新旧交叉对局',export_evidence:'保存证据',learning_update:'更新评分模型'})[s.stage]||s.stage)}</td><td>${s.seconds.toFixed(1)} 秒</td><td>${s.status==='completed'?'完成':'异常'}</td></tr>`).join('')}</tbody></table></details>`:''}`;
}
function calibrationReferenceText(r){
 const c=r.reference_check;if(!c)return '';
 const messages={
  unstable:'相同参考设置的重复对局出现了事件差异。已提前停止后续测速，原设置已保留。',
  abnormal:'参考对局未全部正常完成，暂不能用于比较速度。已停止后续测速，原设置已保留。',
  backend_mismatch:'参考测量未全程使用同一常驻引擎或出现了缓存复用，暂不能比较速度。原设置已保留。',
  incomplete:'参考测量因内存余量变化而未完成，已停止后续测速，原设置已保留。',
  insufficient_repetitions:'参考设置的重复次数不足，结果仅作预览，不能自动采用。',
  pending:'尚未形成参考对照，原设置已保留。'
 };
 return c.status==='consistent'?`参考设置已完成 ${c.repetitions} 次重复，${c.compared_games} 个固定比赛的完整事件一致。`:messages[c.status]||'参考对照状态未确认，原设置已保留。';
}
function renderCalibration(r){
 const selected=r.adopted?r:r.recommendation;
 const referenceText=calibrationReferenceText(r);
 const profile=name=>({default:'默认内存设置',bounded_gc:'限制后台回收线程',parallel_gc:'吞吐量优先回收',compact_heap:'较小内存占用',parallel_small:'较小内存的吞吐回收'})[name]||name;
 $('calibration-result').innerHTML=`<h3>这次测速${selected?'找到了可用设置':'没有足够有效对照'}</h3><p>${selected?`选择同时 ${esc(selected.workers)} 局，${esc(profile(selected.jvm_profile))}。${r.adopted?'':'本次只作预览，保留当前设置。'}`:'保留原设置。'}当前是否采用以本页自动测速状态为准。</p>${referenceText?`<p class="sub">${esc(referenceText)}</p>`:''}<p class="sub">${r.profile_specific_concurrency?"已按每种内存配置重新检查可容纳的并行数。":"这是历史测速，沿用当时的并行数设置。"}表中耗时针对同一批固定比赛；内存为观测值，未测到的峰值可能更高。正常完成和完整事件一致是采用前提。含暂停的重复只保存记录，不参加配置计时。</p><details><summary>查看各配置对照（${r.phases.length} 项）</summary><div class="table-wrap"><table><thead><tr><th>同时对局</th><th>配置</th><th>中位耗时</th><th>观测引擎内存</th><th>每轮正常完成</th><th>事件一致</th></tr></thead><tbody>${r.phases.map(p=>`<tr><td>${esc(p.workers)}</td><td>${esc(profile(p.jvm_profile))}</td><td>${p.median_seconds==null?'未形成有效计时':Number(p.median_seconds).toFixed(1)+' 秒'}</td><td>${p.peak_engine_private_bytes?(p.peak_engine_private_bytes/2**20).toFixed(0)+' MiB':'未采集'}</td><td>${esc(p.normal_games)} / ${esc(p.attempted_games??r.fixture_games)}</td><td>${p.compatible?'是':'否'}</td></tr>`).join('')}</tbody></table></div></details>${r.skipped_configurations?.length?`<p>有 ${r.skipped_configurations.length} 项配置因当前内存不足而跳过。</p>`:''}`;
}
$('calibrate-speed').onclick=()=>guard(async()=>{
 if(!current)throw Error('请先载入一套三人 Commander Cube');
 const r=await job('calibrate',{mode:$('calibration-mode').value,goal:$('calibration-goal').value});
 renderCalibration(r);
 await refreshPerformance();statusInfo=await api('/api/status');configureExperiments();notice(r.adopted?'测速完成，后续任务将使用测得的设置。':r.stopped_early?calibrationReferenceText(r):r.skipped_configurations?.length?'测速检查完成；部分配置未满足当时的内存预算，已完成记录保留，本轮未更改自动设置。':'测速完成；本轮未更改自动设置。');
});
