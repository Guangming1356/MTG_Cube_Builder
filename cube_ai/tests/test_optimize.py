import json
from pathlib import Path
from unittest.mock import patch
import pytest
from cube_ai.catalog import Catalog
from cube_ai.config import ROOT,GUILDS,BuildSpec
from cube_ai.engine import audit
from cube_ai.optimize import schedule,game_trace,evidence_from_match,feedback_model,paired_structural,paired_behavior,opponent_gift,unsupported_cost,CORE_GUARD

@pytest.fixture(scope='module')
def cards():return Catalog()

def test_balanced_and_disjoint_grouped_schedules():
    seeds,guilds=schedule(10,1042)
    assert all(sum(g in p for p in guilds)==3 for g in GUILDS)
    assert set(seeds).isdisjoint(schedule(4,100042)[0])
    assert set(schedule(100,2042)[0]).isdisjoint(schedule(100,200042)[0])

def test_midword_wrapping_and_own_turn_instant(cards):
    decks=[dict(id='a',spells=['Swords to Plowshares'],commander='Sun Titan'),dict(id='b',spells=['Counterspell'],commander='Talrand, Sky Summoner')]
    log='Turn: Turn 1 (Ai(1)-a)\n\nAdd To Stack: Ai(1)-a cast Swords to Plow\nshares targeting Sun Titan (19)\n\nAdd To Stack: Ai(2)-b cast Counterspell targeting Swords to Plowshares\n\nTurn: Turn 2 (Ai(2)-b)\n\n'
    p=game_trace(cards,log,decks)['players']
    assert p['a']['casts']=={'Swords to Plowshares':1}
    assert p['a']['early_spell_turns']==1
    assert p['b']['casts']=={'Counterspell':1}
    assert p['b']['early_spell_turns']==0 # Off-turn interaction is not a missed own-turn spell.

def test_failed_game_not_used_as_positive_card_training(cards,tmp_path):
    (tmp_path/'bad.log').write_text('Game Result: fake winner')
    result=dict(path=str(tmp_path),match_id='test',tables=[],games=[dict(outcome='engine_error',log='bad.log')],
        summary=dict(completed=0,games=1,guilds={}),skipped_pods=0)
    e=evidence_from_match(cards,result)
    assert not e['cards'] and not e['traces']
    assert e['summary']['failure_rate']==1

def test_sparse_win_pressure_shrunk_and_no_labels(cards):
    e=dict(summary=dict(mean_early_no_spell_rate=.4,no_finisher_cast_rate=.2),preferred_guilds={'BR':dict(appearances=3,wins=3)},
        preferred_pods={'BR':dict(pods=1,score_sum=1)},guilds={})
    d=dict(observations=[])
    m=feedback_model(cards,e,d)
    assert .85<=m['guilds']['BR']['pressure']<1
    assert m['guilds']['BU']['pressure']==1
    assert m['low_weight']==pytest.approx(.29)
    assert m['guilds']['BR']['observed_games']==3 and m['guilds']['BR']['observed_pods']==1


def test_legacy_actual_identity_stats_do_not_drive_preference_pressure(cards):
    evidence=dict(summary=dict(mean_early_no_spell_rate=.4,no_finisher_cast_rate=.2),
        guilds={'BR':dict(appearances=3,wins=3)})
    result=feedback_model(cards,evidence,dict(observations=[]))
    assert result['guild_attribution']=='draft_preference'
    assert result['guilds']['BR']['pressure']==1


def test_evidence_attributes_games_to_draft_preference_and_keeps_actual_identity(cards,tmp_path):
    decks=[dict(id='a',guild='BR',identity='B',spells=[],commander='Sun Titan'),
           dict(id='b',guild='UW',identity='UW',spells=[],commander='Sun Titan'),
           dict(id='c',guild='GR',identity='G',spells=[],commander='Sun Titan')]
    (tmp_path/'game.log').write_text('Turn: Turn 1 (Ai(1)-a)\n',encoding='utf8')
    result=dict(path=str(tmp_path),match_id='test',tables=[dict(pod=0,decks=decks)],
        games=[dict(pod=0,game=0,winner='a',turns=1,outcome='win',order=['a','b','c'],log='game.log')],
        summary=dict(completed=1,games=1,guilds={'B':dict(appearances=1,wins=1)}),skipped_pods=0)
    evidence=evidence_from_match(cards,result)
    assert evidence['guilds']['B']['wins']==1
    assert evidence['preferred_guilds']['BR']==dict(appearances=1,wins=1,draws=0)
    assert evidence['preferred_pods']['BR']==dict(pods=1,score_sum=1)
    assert evidence['preferred_attribution']==dict(basis='draft_preference',unattributed_appearances=0)
    pressure=feedback_model(cards,evidence,dict(observations=[]))
    assert pressure['guilds']['BR']['observed_games']==1
    assert pressure['guilds']['BR']['pressure']<1
    del result['games'][0]['order']
    incomplete=evidence_from_match(cards,result)
    assert not incomplete['preferred_guilds']
    assert incomplete['preferred_attribution']['unattributed_appearances']==3


def test_repeated_games_in_one_pod_do_not_inflate_pressure(cards,tmp_path):
    decks=[dict(id='a',guild='BR',identity='B',spells=[],commander='Sun Titan'),
           dict(id='b',guild='UW',identity='UW',spells=[],commander='Sun Titan'),
           dict(id='c',guild='GR',identity='G',spells=[],commander='Sun Titan')]
    (tmp_path/'game.log').write_text('Turn: Turn 1 (Ai(1)-a)\n',encoding='utf8')
    game=dict(pod=0,game=0,winner='a',turns=1,outcome='win',order=['a','b','c'],log='game.log')
    result=dict(path=str(tmp_path),match_id='test',tables=[dict(pod=0,decks=decks)],games=[game],
        summary=dict(completed=1,games=1,guilds={}),skipped_pods=0)
    single=evidence_from_match(cards,result)
    result['games']=[dict(game,game=i) for i in range(3)];result['summary'].update(completed=3,games=3)
    repeated=evidence_from_match(cards,result)
    assert repeated['preferred_guilds']['BR']['appearances']==3
    assert repeated['preferred_pods']['BR']==single['preferred_pods']['BR']
    one=feedback_model(cards,single,dict(observations=[]))['guilds']['BR']
    three=feedback_model(cards,repeated,dict(observations=[]))['guilds']['BR']
    assert one['pressure']==three['pressure'] and three['observed_pods']==1


def test_legacy_preference_counts_without_pod_boundaries_are_neutral(cards):
    evidence=dict(summary=dict(mean_early_no_spell_rate=.4,no_finisher_cast_rate=.2),
        preferred_guilds={'BR':dict(appearances=30,wins=30)},guilds={})
    result=feedback_model(cards,evidence,dict(observations=[]))['guilds']['BR']
    assert result['observed_games']==30 and result['observed_pods']==0 and result['pressure']==1


def test_same_guild_seats_and_draws_share_a_single_pod_weight(cards,tmp_path):
    decks=[dict(id='a',guild='BR',identity='B',spells=[],commander='Sun Titan'),
           dict(id='b',guild='BR',identity='R',spells=[],commander='Sun Titan'),
           dict(id='c',guild='GR',identity='G',spells=[],commander='Sun Titan')]
    (tmp_path/'game.log').write_text('Turn: Turn 1 (Ai(1)-a)\n',encoding='utf8')
    games=[dict(pod=0,game=0,winner='a',turns=1,outcome='win',order=['a','b','c'],log='game.log'),
           dict(pod=0,game=1,winner=None,turns=2,outcome='draw',order=['b','c','a'],log='game.log')]
    result=dict(path=str(tmp_path),match_id='test',tables=[dict(pod=0,decks=decks)],games=games,
        summary=dict(completed=2,games=2,guilds={}),skipped_pods=0)
    evidence=evidence_from_match(cards,result)
    assert evidence['preferred_guilds']['BR']==dict(appearances=4,wins=1,draws=2)
    assert evidence['preferred_pods']['BR']['pods']==1
    assert evidence['preferred_pods']['BR']['score_sum']==pytest.approx(5/12)


def test_all_draws_are_neutral_not_losses(cards,tmp_path):
    decks=[dict(id='a',guild='BR',identity='B',spells=[],commander='Sun Titan'),
           dict(id='b',guild='UW',identity='UW',spells=[],commander='Sun Titan'),
           dict(id='c',guild='GR',identity='G',spells=[],commander='Sun Titan')]
    (tmp_path/'game.log').write_text('Turn: Turn 1 (Ai(1)-a)\n',encoding='utf8')
    game=dict(pod=0,game=0,winner=None,turns=1,outcome='draw',order=['a','b','c'],log='game.log')
    result=dict(path=str(tmp_path),match_id='test',tables=[dict(pod=0,decks=decks)],games=[game],
        summary=dict(completed=1,games=1,guilds={}),skipped_pods=0)
    evidence=evidence_from_match(cards,result)
    assert feedback_model(cards,evidence,dict(observations=[]))['guilds']['BR']['pressure']==1

def test_bootstrap_resamples_pods_not_players():
    groups={g:dict(mean_strength=.5) for g in GUILDS}
    a=dict(observations=[dict(pod=p,seat=s,strength=.5) for p in range(2) for s in range(3)],mean_strength=.5,p10_strength=.5,guild_gap=0,guilds=groups)
    b=dict(a,observations=[dict(x,strength=x['strength']+(.1 if x['pod']==0 else -.1)) for x in a['observations']])
    r=paired_structural(a,b)
    assert abs(r['mean_difference'])<1e-8
    assert r['better']==r['worse']==3
    assert r['pod_bootstrap95']==pytest.approx([-.1,.1])

def test_behavior_uses_jointly_valid_games_only():
    p=dict(no_spell_first4_rate=.5,finisher_casts=1,interaction_casts=2,spellcasts=3)
    a=dict(traces=[dict(pod=0,game=0,players={'p000_s1_BU':p})])
    b=dict(traces=[dict(pod=0,game=0,players={'p000_s1_UB':dict(p,no_spell_first4_rate=.25)}),
        dict(pod=0,game=1,players={'p000_s1_BU':dict(p,no_spell_first4_rate=1)})])
    r=paired_behavior(a,b)
    assert r['paired_games']==r['paired_player_observations']==1
    assert r['metrics']['no_spell_first4_rate']==dict(before=.5,after=.25)

@pytest.mark.parametrize('name',['Hunted Lammasu','Argothian Wurm','Boldwyr Heavyweights'])
def test_opponent_gift_not_mistaken_for_free_standalone_body(cards,name):
    assert opponent_gift(cards.cards[name])

def test_semantic_guards(cards):
    assert unsupported_cost(cards.cards['Pale Rider of Trostad'])
    assert unsupported_cost(cards.cards['Squad Commander'])
    assert 'Brainstorm' in CORE_GUARD and 'Deadly Rollick' in CORE_GUARD

def test_current_frozen_candidate_conserves_hard_constraints(cards):
    folder=ROOT/'optimizations/forge_feedback_v1'
    if not (folder/'candidate.json').exists():pytest.skip('local evidence not shipped')
    b=json.loads((folder/'base_cube.json').read_text(encoding='utf-8'))
    n=json.loads((folder/'candidate.json').read_text(encoding='utf-8'))
    assert len(n['cards'])==len({r['name'] for r in n['cards']})==600
    # This immutable pre-0.2.7 experiment predates the optional C-cost filter.
    # Audit its original constraints; new default-generation tests cover the
    # new preference. Do not rewrite saved user evidence to retrofit defaults.
    historical=dict(n['spec']);historical.setdefault('allow_colorless_costs',True)
    # Preserve the experiment and audit its original printed-MV curve separately;
    # the current estimator intentionally reclassifies additional mana costs.
    import copy
    old_catalog=copy.copy(cards);old_catalog.cards=dict(cards.cards)
    for name,card in cards.cards.items():
        if card.get('casting_requirements'):
            old=dict(card);old.pop('cast_mv',None)
            old['bucket']=str(max(1,int(old['mv']))) if old['mv']<5 else '5+'
            old_catalog.cards[name]=old
    # Both frozen lists contain the same loop first recognized in 0.2.38.
    # Require the current audit to find that exact pair. Check the original
    # experiment separately under its historical list of known combos.
    from cube_ai.features import COMBOS
    pair=['Felidar Guardian','Wispweaver Angel']
    for rows in (b['cards'],n['cards']):
        findings=audit(old_catalog,rows,BuildSpec.from_dict(historical),strict=True)['issues']
        assert [i['cards'] for i in findings if i['code']=='combo']==[pair]
    with patch('cube_ai.engine.COMBOS',[combo for combo in COMBOS if combo!=pair]):
        assert audit(old_catalog,n['cards'],BuildSpec.from_dict(historical),strict=True)['hard_errors']==0
    current=audit(cards,n['cards'],BuildSpec.from_dict(historical),strict=True)
    assert all(i['code']=='curve_quota' or (i['code']=='combo' and i['cards']==pair)
               for i in current['issues'] if i['severity']=='error')
    for a,z in zip(b['cards'],n['cards']):
        old,new=old_catalog.cards[a['name']],old_catalog.cards[z['name']]
        assert old['identity']==new['identity'] and old['bucket']==new['bucket']
        assert old['creature']==new['creature']
        assert (old['mv']>=6)==(new['mv']>=6)
