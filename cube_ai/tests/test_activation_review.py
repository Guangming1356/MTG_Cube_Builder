"""Training credits and complete cycles have separate, explicit denominators."""
from types import SimpleNamespace
from collections import Counter
import pytest

from cube_ai import forge, optimize
from cube_ai.localization import activation_lines
from cube_ai.opening_actions import opening_review, cycle_lines, summarize_cycles


def test_cycle_priority_and_off_turn_timing():
    log="""Turn: Turn 1 (Ai(1)-a)
Add To Stack: Ai(2)-b cast Opt
Add To Stack: Ai(1)-a triggered Trigger
Turn: Turn 2 (Ai(2)-b)
Add To Stack: Ai(1)-a activated Clue Token
Add To Stack: Ai(1)-a cast Opt
Turn: Turn 3 (Ai(1)-a)
Combat: Ai(1)-a assigned Cat (2) to attack Ai(2)-b.
Add To Stack: Ai(1)-a activated Clue Token
Add To Stack: Ai(1)-a cast Opt
Turn: Turn 4 (Ai(2)-b)
Land: Ai(2)-b played Forest (22)
Turn: Turn 5 (Ai(1)-a)
Combat: Ai(1)-a assigned Cat (2) to attack Ai(2)-b.
Turn: Turn 6 (Ai(2)-b)
Add To Stack: Ai(1)-a activated Clue Token
Turn: Turn 7 (Ai(1)-a)
Combat: Ai(1)-a assigned Cat (2) to attack Ai(2)-b.
Turn: Turn 8 (Ai(2)-b)
Add To Stack: Ai(2)-b triggered Trigger
Turn: Turn 9 (Ai(1)-a)
Add To Stack: Ai(1)-a cast Ponder
Turn: Turn 10 (Ai(2)-b)
Add To Stack: Ai(2)-b cast Ponder"""
    order=['a','b']
    actions,cycles=opening_review(log,order)
    assert cycles==dict(a=['off','own','ability','attack'],b=['quiet']*4)
    assert actions['a']==dict(cast=True,attacked=True)
    assert actions['b']==dict(cast=False,attacked=False)
    decks=[dict(id=k,commander=None,spells=[]) for k in order]
    players=optimize.game_trace(SimpleNamespace(cards={}),log,decks,extended=True)['players']
    assert all(cycles[k].count('quiet')==players[k]['no_action_cycle_rate']*4 for k in order)
    short=opening_review(log.split('Turn: Turn 10')[0],order)[1]
    assert short==dict(a=cycles['a'])
    assert not opening_review(log.replace('Ai(1)-a activated','Ai(3)-c activated'),order)


def test_summary_rejects_stale_and_partial_records():
    valid=dict(order=['a','b'],outcome='draw',opening_cycles=dict(a=['ability','attack','off','own']))
    short=dict(valid,opening_cycles=dict(a=['own'],b=['other']*4))
    bad=dict(valid,outcome='process_timeout')
    identities=dict(a='GU',b='RU')
    result=summarize_cycles([valid,short,bad],identities)
    assert result['total']==dict(cycles=4,own=1,off=1,ability=1,attack=1,quiet=0)
    assert result['groups']=={'GU':result['total']}
    assert '| All | 4 | 1 | 1 | 1 | 1 | 0 |' in cycle_lines(dict(opening_cycles=result))
    assert '| 全部 | 4 | 1 | 1 | 1 | 1 | 0 |' in cycle_lines(dict(opening_cycles=result),False)
    assert not cycle_lines({}) and not summarize_cycles([bad,short],identities)
    for record in [valid,bad]:
        assert 'opening_cycles' not in forge.annotate(dict(record),'',record['order'],'Draft')


@pytest.mark.parametrize('text,cast,activated,triggered,used',[
    ('activated Shark Typhoon',0,1,0,1),
    ('triggered Shark Typhoon',0,0,1,0),
    ('cast Shark Typhoon',1,0,0,1),
    ('activated Shark Typhoon Token',0,0,0,0),
    ('activated Shark Typhoon targeting b',0,1,0,1),
    ('activated Shark Typhoon (52)',0,1,0,1),
    ('activated Shark Typhoon targetingXYZ',0,0,0,0),
    ('activated Shark Typhoon\nAdd To Stack: Ai(1)-a cast Shark Typhoon',1,1,0,1),
    ('activated Shark Typhoon\nAdd To Stack: Ai(1)-a activated Shark Typhoon',0,2,0,1),
])
def test_positive_training_once_per_card_per_game(tmp_path,text,cast,activated,triggered,used):
    name='Shark Typhoon'
    decks=[dict(id='a',commander=None,spells=[name]),dict(id='b',commander=None,spells=[])]
    catalog=SimpleNamespace(cards={name:dict(finisher=True,interaction=False)})
    log='Turn: Turn 1 (Ai(1)-a)\nAdd To Stack: Ai(1)-a '+text+'\nAdd To Stack: Ai(2)-b activated Shark Typhoon'
    (tmp_path/'game.log').write_text(log,encoding='utf8')
    result=dict(path=str(tmp_path),match_id='example',tables=[dict(pod=0,decks=decks)],
        games=[dict(pod=0,game=0,outcome='draw',winner=None,turns=1,order=['a','b'],log='game.log')],
        summary=dict(completed=1,games=1,guilds={}),skipped_pods=0)
    evidence=optimize.evidence_from_match(catalog,result)
    stats=evidence['cards'][name]
    assert stats==dict(casts=cast,activated=activated,triggered=triggered,ability_events=activated+triggered,
                       deck_games=1,cast_games=cast,used_games=used)
    assert optimize.usage_bonus(stats)==pytest.approx(.06*used/9)
    review=evidence['summary']['activation_review']
    assert review['extra_uses']==review['distinct_cards']==used-cast
    if used and not cast:
        assert review['examples'][0]['name']==name
        assert f'| {name} | 1 | 0 | 1 | {activated} | 0 |' in activation_lines(evidence['summary'])
        assert '## 未施放也能发挥作用的牌' in activation_lines(evidence['summary'],False)
    else:
        assert not review['examples']
    p=evidence['traces'][0]['players']['a']
    assert Counter(p['activated'])+Counter(p['triggered'])==p['activations']


def test_legacy_evidence_uses_casts_only_and_never_infers_activations():
    assert optimize.usage_bonus(dict(deck_games=4,cast_games=2,ability_events=500))==pytest.approx(.01)
    assert optimize.usage_bonus(dict(deck_games=4,cast_games=0,ability_events=500))==0
    assert optimize.usage_bonus({})==0
    assert activation_lines({})==[]


def test_batch_and_scalar_scoring_credit_the_same_observed_use():
    from cube_ai.candidate_scoring import batch_utility
    from cube_ai.catalog import Catalog
    from cube_ai.config import BuildSpec
    catalog=Catalog()
    spec=BuildSpec()
    card=catalog.cards['Shark Typhoon']
    evidence=dict(trace_version=optimize.TRACE_VERSION,summary=dict(
        mean_early_no_spell_rate=.25,no_finisher_cast_rate=.2))
    model=optimize.feedback_model(catalog,evidence,dict(observations=[]))
    assert model['usage_metric']=='cast_or_activated'
    scores,_=batch_utility([card],model,spec,optimize.opponent_gift,'cpu')
    observation=dict(deck_games=10,used_games=7,cast_games=3)
    scalar=optimize.utility(card,model,observation,spec)
    assert scalar==pytest.approx(scores[card['name']]+optimize.usage_bonus(observation),abs=2e-6)
    assert scalar>optimize.utility(card,model,dict(deck_games=10,cast_games=3),spec)
    del evidence['trace_version']
    assert optimize.feedback_model(catalog,evidence,dict(observations=[]))['usage_metric']=='cast_only'
