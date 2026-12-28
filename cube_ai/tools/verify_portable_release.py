"""Windows acceptance check for a fresh extracted portable release, without AI.

Always test a separate extraction, never repackage the used verification folder.
"""
import argparse
import ast
import json
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request


def request(url,data=None):
    encoded=json.dumps(data).encode() if data is not None else None
    value=urllib.request.Request(url,encoded,{'Content-Type':'application/json'} if encoded is not None else {})
    with urllib.request.urlopen(value,timeout=15) as response:return json.load(response)


def wait_until(probe,timeout=90):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:
            if value:=probe():return value
        except (OSError,ValueError):pass
        time.sleep(.2)
    raise TimeoutError('便携版验收等待超时')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--fixture',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve();python=root/'运行环境/python/python.exe'
    launch=root/'启动Cube助手.exe';url=None
    def start():
        subprocess.run([str(launch),'--no-browser'],cwd=root,check=True,capture_output=True,timeout=90)
        connection=json.loads((root/'cube_ai/runtime/entrance.json').read_text(encoding='utf8'))
        address=connection['url'];wait_until(lambda:request(address+'api/health'));return address
    try:
        url=start();status=request(url+'api/status')
        expected=next(ast.literal_eval(n.value) for n in ast.parse((root/'cube_ai/__init__.py').read_text(encoding='utf-8-sig')).body
                      if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='__version__' for t in n.targets))
        assert status['version']==expected and status.get('workspace_id')
        assert not status['gpt']['configured'] and status['forge']['available']
        assert status['presets']['commander']['deck_policy']=='balanced'
        assert status['presets']['classic']['deck_policy']=='quality'
        assert status['feedback']['comparisons']==0 and status['feedback']['model'] is None
        assert status['feedback']['model_compatible'] is False and status['feedback']['model_reason']=='not_trained'
        assert status['features']['feedback_scope'] is True
        assert status['features']['classic_forge'] is True
        assert request(url+'api/feedback/status?context=legacy%3Aclassic')['comparisons']==0
        for asset in ['workspace.js','tasks-ui.js','deck-study-ui.js','style.css','i18n.js','i18n_en.json','i18n_machine_en.json']:
            with urllib.request.urlopen(url+asset,timeout=10) as response:assert response.status==200
        with urllib.request.urlopen(url,timeout=10) as response:
            html=response.read().decode('utf8')
            assert '<html lang="en">' in html and '<option value="en" selected>' in html
        names_code='''import json,sys
from cube_ai.catalog import Catalog,exclusion_reasons,ReadOnlyLegalities,CATALOG_CACHE_FORMAT
from cube_ai.forge import configuration,card_index,engine_name,parse_log,verified_game_result
from cube_ai.forge_card_names import name_pairs,trace_name_pairs,ASSET,bundle_alias_asset
from cube_ai.cube_family import pool_counts,group_cubes
from cube_ai.surrogate import split_groups,VERSION as ACTIVITY_VERSION
from cube_ai.tuning import canonical_attackers,canonical_blockers,baseline_check
from cube_ai.config import BuildSpec,ROOT
from cube_ai.task_control import TaskControl
from pathlib import Path
import tempfile
from cube_ai.mana import requires_colorless_mana,commander_basic_sources,land_fixing_colors
from cube_ai.release_dates import paper_witness,ASSET as PAPER_ASSET,bundle_asset
from cube_ai.brackets import card_reasons,profile,score_adjustment
from cube_ai.design import applicable_themes,design_bonus
from cube_ai.features import VERSION as FEATURE_VERSION
assert not any(n=='scipy' or n.startswith('scipy.') for n in sys.modules)
c=Catalog();pairs=name_pairs();index=card_index(configuration())
from cube_ai.forge_ai_cards import NAMES,review
from cube_ai.forge_compat import signature as compat_signature
ai_mode=configuration('ai')
assert ai_mode['ai_cards']['active'] and len(NAMES)==10
assert compat_signature(ai_mode)!=compat_signature(configuration('auto'))
assert not configuration('off')['ai_cards']['active']
assert review(ai_mode,NAMES)['adapted']==sorted(NAMES)
assert review(configuration('auto'),NAMES)['restricted']==sorted(NAMES)
assert FEATURE_VERSION=='ontology-1.9'
from cube_ai.engine import completes_combo
assert completes_combo(['Felidar Guardian','Wispweaver Angel'])
assert not completes_combo(['Restoration Angel','Wispweaver Angel'])
from cube_ai.turn_order import first_player,summarize_starts
from cube_ai.opening_actions import opening_actions,summarize_actions,opening_review
from cube_ai.life_review import winner_life
test_log=chr(10).join([f'Turn: Turn {i} (Ai({1 if i%2 else 2})-{"a" if i%2 else "b"})' for i in range(1,9)]+['Life: Life: Ai(1)-a 20 > 5','Turn: Turn 9 (Ai(1)-a)'])
test_review=opening_review(test_log.replace('Turn: Turn 2','Add To Stack: Ai(1)-a activated Clue Token'+chr(10)+'Turn: Turn 2'),['a','b'])
assert test_review[1]==dict(a=['ability','quiet','quiet','quiet'])
from cube_ai.optimize import usage_bonus
assert usage_bonus(dict(deck_games=2,cast_games=0,used_games=1))>0 and not usage_bonus(dict(deck_games=2,ability_events=3))
assert first_player(test_log,['b','a'])=='a' and not first_player('', ['a','b'])
assert summarize_starts([dict(order=['b','a'],outcome='win',winner='a',first_player='a')],dict(a='U',b='R'))['wins']==1
test_actions=opening_actions(test_log.replace('Turn: Turn 2', 'Add To Stack: Ai(1)-a cast Opt'+chr(10)+'Turn: Turn 2'), ['a','b'])
assert test_actions['a']==dict(cast=True,attacked=False) and test_actions['b']==dict(cast=False,attacked=None)
assert summarize_actions([dict(order=['a','b'],outcome='win',opening_actions=test_actions)],{'a':'U','b':'R'})['total']['attacked_seats']==1
assert winner_life(test_log,['a','b'],'a',20)['largest_gap']==dict(turn=9,life=5,gap=15)
assert all(c.cards[n]['wipe'] for n in ['Living Death','Living End','Single Combat','Cataclysmic Gearhulk'])
assert not any(c.cards[n]['wipe'] for n in ['Fleshbag Marauder','Scrap Mastery','Global Ruin'])
assert all(c.cards[n]['wipe'] for n in ['Cyclonic Rift','Winds of Abandon','Oblivion Stone','Aetherize'])
assert not any(c.cards[n]['wipe'] for n in ['Rakdos Charm','Day of the Dragons','Fracturing Gust','Whirlwind'])
assert c.cards['Whirlwind']['wipe_scope']=='limited' and c.cards['Fracturing Gust']['wipe_scope']=='other'
from cube_ai.mana import snow_cost,snow_sources
assert snow_cost(c.cards["Arcum's Astrolabe"])==1 and snow_sources(c.cards,['Island'])==0
assert snow_sources(c.cards,['Boreal Shelf'])==1
from cube_ai.variety import options, routes
from cube_ai.config import BuildSpec
assert options(c.cards['Abrade']) and not options(c.cards['Victimize'])
assert len(routes(c.cards['Inspiring Overseer'],BuildSpec(varied_play=True)))==2
from cube_ai.design import package_report
assert not package_report([c.cards[n] for n in ['Spiteful Banditry','Communal Brewing','Skullclamp']])['sacrifice']['missing']
assert 'outlet' in package_report([c.cards['Blood Artist']])['sacrifice']['missing']
assert all(not c.cards[n]['tribal'] for n in ['Wood Elves','Misty Rainforest','Everflowing Chalice','Restoration Angel'])
assert 'knight' in c.cards['Haakon, Stromgald Scourge']['tribal']
assert 'equipment' in c.cards["Sigarda's Aid"]['narrow_subtypes']
assert c.cards['Benevolent River Spirit']['mv']==2
assert c.cards['Benevolent River Spirit']['cast_mv']==7
from cube_ai.mana import affordable,MODEL_VERSION
assert MODEL_VERSION=='printed-cost-2'
from cube_ai.draft import OPENING_SAMPLER,READINESS_STREAM,_readiness_rng
from cube_ai.draft import spell_fits_deck
from cube_ai.draft_strength import draft_score,vintage_prior,bundle_asset as bundle_prior
from cube_ai.forge_classic import classic_pairings,classic_min_games
assert classic_min_games(8)==8 and len(classic_pairings([str(i) for i in range(8)],8))==8
vintage=BuildSpec.from_dict(dict(mode='classic',legality_format='vintage'))
assert len(vintage_prior()['elos'])==522 and bundle_prior()
assert draft_score(c.cards['Black Lotus'],vintage)>draft_score(c.cards['Solemn Simulacrum'],vintage)
assert spell_fits_deck(c.cards['Kenrith, the Returned King'],'UW','classic')
assert not spell_fits_deck(c.cards['Kenrith, the Returned King'],'UW','commander')
assert set('WUBRG')<=land_fixing_colors(c.cards['Prismatic Vista'])
import random
assert OPENING_SAMPLER=='ordered-prefix-11-v1' and READINESS_STREAM=='readiness-fork-1'
parent_rng=random.Random(37);before_state=parent_rng.getstate()
assert _readiness_rng(parent_rng,0).getstate()!=_readiness_rng(parent_rng,1).getstate()
assert parent_rng.getstate()==before_state
from cube_ai.brackets import DeckRules,_extra_turn_text,extra_turn
blocked_spec=BuildSpec();blocked_rules=DeckRules(c,blocked_spec)
assert blocked_rules.allowed('Mind Stone') and not blocked_rules.allowed('Warping Wail')
assert tuple(blocked_rules.reasons('Warping Wail'))
allowed_spec=BuildSpec(allow_colorless_costs=True)
from cube_ai.draft import PickScores
batch=PickScores(c,blocked_spec)
batch.for_table(c,blocked_spec)
assert not batch.rules.allowed('Warping Wail') and batch.rules.reasons('Warping Wail')
batch.for_table(c,BuildSpec())
assert not batch.rules.checks
assert DeckRules(c,allowed_spec).allowed('Warping Wail')
try:blocked_rules.ensure_scope(c,allowed_spec)
except ValueError:pass
else:raise AssertionError('Rule scopes must not cross request parameters')
assert extra_turn(c.cards['Time Warp']) and not extra_turn(c.cards['Eater of Days'])
assert _extra_turn_text.cache_info().maxsize==8192
assert not affordable('',[]) and affordable('{0}',[])
assert not affordable('{1}',[set()])
assert affordable('{2/W}',[{'U'},{'U'}])
assert not affordable('{X}{X}',[{'U'}])
assert not affordable('{S}',[{'U'}]) and affordable('{S}',[{'S','U'}])
assert not affordable('{W/P}',[],life_budget=1) and affordable('{W/P}',[],life_budget=2)
assert c.cards['Phyrexian Dreadnought']['entry_risks']==['sacrifice_large_power']
assert c.cards['Phyrexian Dreadnought']['quality']<2 and 'blink' not in c.cards['Phyrexian Dreadnought']['payoffs']
assert not c.cards['Sun Titan'].get('entry_risks')
assert CATALOG_CACHE_FORMAT==2
with tempfile.TemporaryDirectory() as control_temp:
    control_folder=Path(control_temp)/'new-job'/'control'
    TaskControl(control_folder).record(dict(marker='portable recorder check'),Path(control_temp)/'logs')
    assert (control_folder/'completed-games.jsonl').is_file()
cached=json.loads((ROOT/'data/catalog.json').read_text(encoding='utf8'))
assert cached['_catalog_cache_format']==CATALOG_CACHE_FORMAT
assert all(type(card['legalities']) is int and 0<=card['legalities']<len(cached['_legalities_pool']) for card in cached['cards'])
assert len(cached['cards'])==len(c.cards) and all(isinstance(card['legalities'],ReadOnlyLegalities) for card in c.cards.values())
del cached
spec=BuildSpec.from_dict(dict(bracket=3));power=profile(spec)
for name in ['Mind Stone','Warping Wail','Time Warp','Chrome Mox']:
    card=c.cards[name]
    assert exclusion_reasons(card,spec,power=power)==exclusion_reasons(card,spec)
    assert score_adjustment(card,spec,power=power)==score_adjustment(card,spec)
    assert design_bonus(card,spec,available=applicable_themes(card['identity'],spec))==design_bonus(card,spec)
assert not any(n=='scipy' or n.startswith('scipy.') for n in sys.modules)
assert ACTIVITY_VERSION=='activity-8'
from cube_ai.optimize import feedback_model
sample_evidence=dict(summary=dict(mean_early_no_spell_rate=.4,no_finisher_cast_rate=.2),
    guilds={'BR':dict(appearances=3,wins=3)},preferred_guilds={'BR':dict(appearances=3,wins=0)},
    preferred_pods={'BR':dict(pods=1,score_sum=0)})
sample_feedback=feedback_model(c,sample_evidence,dict(observations=[]))
assert sample_feedback['guild_attribution']=='draft_preference'
assert sample_feedback['guilds']['BR']['pressure']>1
assert paper_witness(c.cards['Mind Stone'])['released_at']=='1997-06-09'
assert not card_reasons(c.cards['Mind Stone'],BuildSpec.from_dict(dict(bracket=3)))
unknown=dict(c.cards['Mind Stone'],name='Unknown future card',oracle_id='11111111-1111-1111-1111-111111111111',released='2099-01-01')
assert any('纸质印张' in r for r in card_reasons(unknown,BuildSpec()))
bundle_asset(PAPER_ASSET)
from cube_ai.commander_rules import automatic as automatic_commander
assert c.cards['Grist, the Hunger Tide']['commander']
assert c.cards['The Belligerent']['commander'] and c.cards['Hearthhull, the Worldseed']['commander']
assert not c.cards['The Eternity Elevator']['commander']
assert not BuildSpec().allow_setup_commanders
assert not automatic_commander(c.cards['Phage the Untouchable'],BuildSpec())
assert automatic_commander(c.cards['Phage the Untouchable'],BuildSpec(allow_setup_commanders=True))
assert not BuildSpec().allow_colorless_costs
assert requires_colorless_mana(c.cards['Warping Wail'])
assert requires_colorless_mana(c.cards['Eldrazi Displacer'])
assert not requires_colorless_mana(c.cards['Mind Stone'])
assert commander_basic_sources(c,[],[],dict(B=23),'Grist, Voracious Larva // Grist, the Plague Swarm')==dict(B=22,G=1)
pool=pool_counts([dict(name='Plains',role='Land')])
families,_=group_cubes(dict(a=pool,b=pool))
assert families['a']==families['b']
labels,method=split_groups(['ga','gb'],['a','b'],['one','one'])
assert method=='insufficient_cube_families' and set(labels)=={'train'}
attack='Combat: Ai(1)-a assigned Goblin (1) and Elf (2) to attack Ai(2)-b.'
swapped='Combat: Ai(1)-a assigned Elf (2) and Goblin (1) to attack Ai(2)-b.'
assert canonical_attackers(attack)==canonical_attackers(swapped)
assert canonical_attackers(attack)!=canonical_attackers(swapped.replace('(2)','(3)',1))
block="Ai(1)-a assigned Elf (1) to block Bear (2)."
unblocked="Ai(1)-a didn't block Goblin (3)."
assert canonical_blockers('Combat: '+block+unblocked)==canonical_blockers('Combat: '+unblocked+block)
assert canonical_blockers('Combat: '+block+unblocked)!=canonical_blockers('Combat: '+block.replace('(1)','(4)')+unblocked)
control=dict(workers=1,jvm_profile='default',same_native_backend=True,runs=[
    [dict(outcome='win',winner='a',events_sha256='first')],
    [dict(outcome='win',winner='a',events_sha256='changed')]])
assert baseline_check(control)['status']=='unstable'
winner='Game Result: Game 1 ended in 10 ms. Ai(1)-a has won!'
for header in ('java.util.concurrent.TimeoutException','java.lang.OutOfMemoryError'):
    assert parse_log(header+'\\r\\n'+winner)['outcome']=='engine_error'
    assert verified_game_result(header+'\\n'+winner,dict(outcome='win',winner='a'),['a']) is None
assert len(pairs)==182 and len(trace_name_pairs())==189
assert all(engine_name(requested,index)==requested for requested,native in pairs)
assert c.resolve('Chief Jim Hopper')=='Sophina, Spearsage Deserter'
assert c.resolve('Dustin, Gadget Genius')=='Hargilde, Kindly Runechanter'
bundle_alias_asset(ASSET)
print(json.dumps(dict(front_aliases=len(pairs),trace_names=len(trace_name_pairs()),native_index_verified=True,catalog_aliases_verified=True)))
'''
        names=json.loads(subprocess.check_output([str(python),'-X','utf8','-c',names_code],cwd=root,text=True,encoding='utf8',timeout=90))
        build_job=request(url+'api/tasks',dict(operation='build',cards=[],spec=dict(bracket=3,seed=654,name='便携版构筑验收')))['job_id']
        built=wait_until(lambda:(j if (j:=request(url+'api/job?id='+build_job))['state'] in {'done','failed'} else None))
        assert built['state']=='done',built.get('error')
        assert len(built['result']['cards'])==600 and built['result']['audit']['hard_errors']==0
        assert built['result']['spec']['allow_colorless_costs'] is False
        card_check="import json,sys;from cube_ai.catalog import Catalog;from cube_ai.mana import requires_colorless_mana;c=Catalog();rows=json.loads(sys.stdin.read());assert not any(requires_colorless_mana(c.cards[r['name']]) for r in rows);assert not any(r['role']=='Commander' and c.cards[r['name']]['identity']=='C' for r in rows)"
        subprocess.run([str(python),'-X','utf8','-c',card_check],input=json.dumps(built['result']['cards']),cwd=root,text=True,encoding='utf8',check=True,capture_output=True,timeout=90)
        code="from pathlib import Path;import json,sys;from cube_ai.catalog import Catalog;from cube_ai.config import BuildSpec;c=Catalog();rows,unknown=c.parse(Path(sys.argv[1]).read_text(encoding='utf-8-sig'));assert not unknown;assert BuildSpec().deck_policy=='quality';print(json.dumps(dict(operation='stress',cards=rows,spec=BuildSpec(deck_policy='balanced',varied_play=True).to_dict(),trials=5)))"
        prepared=subprocess.check_output([str(python),'-X','utf8','-c',code,str(args.fixture.resolve())],cwd=root,text=True,encoding='utf8',timeout=90)
        job=request(url+'api/tasks',json.loads(prepared))['job_id']
        request(url+'api/task/control',dict(id=job,action='pause'))
        wait_until(lambda:(j if (j:=request(url+'api/job?id='+job))['state']=='paused' else None))
        try:request(url+'api/shutdown',{})
        except urllib.error.HTTPError as error:assert error.code==400
        else:raise AssertionError('Paused work must block shutdown')
        request(url+'api/task/control',dict(id=job,action='resume'))
        result=wait_until(lambda:(j if (j:=request(url+'api/job?id='+job))['state'] in {'done','failed'} else None))
        assert result['state']=='done',result.get('error')
        assert result['result']['trials']==5 and result['result']['drafted_pool_sizes']=={'60':15}
        assert result['result']['deck_policy']=='balanced'
        usage=result['result']['commander_usage']
        assert 0<usage['distinct']<=usage['decks']==15 and 0<len(usage['most_used'])<=5
        assert result['result']['role_gaps']['decks']==15
        support=result['result']['attachment_support']
        assert isinstance(support,list) and sum(x['decks'] for x in support)<=usage['decks']
        assert all(0<=x['low']<=x['decks'] and x['plan'] in ('equipment','both') for x in support)
        early=result['result']['early_curve']
        assert early['decks']==15 and 0<early['total']<=15*59 and early['excluded']>=0
        combat=result['result']['combat_mix']
        assert sum(d['decks'] for d in combat.values())==15
        assert all(0<=d['heavy']<=d['decks'] and d['gear']>=0 and d['pressure']>=0 for d in combat.values())
        fixing=result['result']['fixing_coverage']
        assert 0<fixing['both_colors']<=fixing['two_color']<=15
        assert result['result']['mana_model']['version']=='printed-cost-2'
        assert result['result']['mana_model']['starting_life']==40
        assert result['result']['mana_model']['sampling_version']=='ordered-prefix-11-v1'
        assert result['result']['mana_model']['stream_version']=='readiness-fork-1'
        assert result['result']['mana_model']['hands_per_deck']==40 and result['result']['mana_model']['cards_per_hand']==11
        assert all(d['deck_policy']=='balanced' for d in result['result']['examples'])
        vintage=request(url+'api/vintage')
        pair_job=request(url+'api/tasks',dict(operation='stress',cards=vintage['cards'],spec=vintage['spec'],trials=10))['job_id']
        check=wait_until(lambda:(j if (j:=request(url+'api/job?id='+pair_job))['state'] in {'done','failed'} else None))
        assert check['state']=='done',check.get('error')
        pair=check['result']['mill_pair']
        assert 0<pair['played_together']<=pair['drafted_together'] and pair['played_single']>=0,pair
        vintage['spec']['players']=2
        classic_job=request(url+'api/tasks',dict(operation='forge',cards=vintage['cards'],spec=vintage['spec'],
            pods=1,games_per_pod=2,clock_seconds=60,pod_seeds=[9000],workers=1))['job_id']
        classic=wait_until(lambda:(j if (j:=request(url+'api/job?id='+classic_job))['state'] in {'done','failed'} else None),timeout=210)
        assert classic['state']=='done',classic.get('error')
        classic_result=classic['result'];assert classic_result['rules']['starting_life']==20 and classic_result['rules']['deck_total_exported']==40
        assert len(classic_result['games'])==2 and classic_result['skipped_games']==0
        unexpected=[g for g in classic_result['games'] if g['outcome'] not in {'win','draw','engine_timeout'}]
        if not unexpected and all(g['outcome']=='engine_timeout' for g in classic_result['games']):
            unexpected=classic_result['games']
        if unexpected:
            for game in unexpected:
                print('Classic Forge unexpected outcome:',json.dumps({k:game.get(k) for k in ['game','outcome','error','diagnostics','returncode']},ensure_ascii=True),flush=True)
                try:
                    with urllib.request.urlopen(url+f"matches/{classic_result['match_id']}/{game['log']}",timeout=15) as response:
                        print('Classic Forge log tail:',response.read().decode('utf8',errors='replace')[-2500:],flush=True)
                except (OSError,ValueError):pass
            raise AssertionError('Classic Forge validation requires a completed game and no engine errors')
        learning=classic_result['learning']
        assert learning['format']=='classic:vintage' and not learning['active']
        assert learning['games']+learning['censored_games']==classic_result['summary']['completed'],learning
        assert learning['observed']['players']==learning['games']*2
        assert request(url+'api/performance?classic=vintage')['learning']['latest']['id']==learning['id']
        assert request(url+'api/performance?classic=legacy')['learning']['latest'] is None
        assert request(url+'api/performance')['learning']['latest'] is None
        request(url+'api/shutdown',{});time.sleep(1);url=start()
        restored=request(url+'api/job?id='+job)
        assert restored['state']=='done' and restored['result']==result['result']
        report=dict(passed=True,application_version=expected,cards=status['cards'],offline_ai=True,forge_available=True,
                    embedded_runtime=True,task_pause_resume=True,shutdown_blocks_live_tasks=True,restart_recovers_result=True,
                    native_name_compatibility=names,clean_preference_state=True,preference_scope_validation=True,
                    native_evidence_validation=True,cube_family_validation=True,native_event_comparison_validation=True,
                    lazy_solver_import=True,full_cube_generation=True,calibration_reference_validation=True,blocker_display_validation=True,
                    colorless_preference_validation=True,commander_mana_validation=True,paper_release_validation=True,
                    scoped_rules_validation=True,catalog_cache_format_validation=True,early_result_recording_validation=True,
                    deck_policy_validation=True,entry_cost_validation=True,commander_selection_validation=True,mana_payment_validation=True,readiness_stream_validation=True,rules_scope_validation=True,classic_forge_validation=True,classic_learning_validation=True,vintage_pair_validation=True,subtype_validation=True,sacrifice_validation=True,variety_validation=True,commander_usage_validation=True,fixing_validation=True,wipe_validation=True,life_review_validation=True,combat_mix_validation=True,attachment_validation=True,early_curve_validation=True,opening_actions_validation=True,batch_rules_validation=True,turn_order_validation=True,activation_validation=True,ai_cards_validation=True)
        args.out.write_text(json.dumps(report,indent=2),encoding='utf8');print(json.dumps(report),flush=True)
    finally:
        if url:
            try:request(url+'api/shutdown',{})
            except (OSError,ValueError):
                subprocess.run([str(root/'关闭Cube助手.exe'),'--no-browser'],cwd=root,capture_output=True,timeout=30)


if __name__=='__main__':main()
