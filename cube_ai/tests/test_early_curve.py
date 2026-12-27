"""Early plays must fit a two-mana budget without double-counting X."""
from pathlib import Path
import random

import pytest

from cube_ai import deck_building, draft, engine
from cube_ai.casting_costs import early_play, extract
from cube_ai.catalog import Catalog
from cube_ai.config import BuildSpec
from cube_ai.localization import audit_report_english
from cube_ai.optimize import deck_metrics


@pytest.fixture(scope='module')
def catalog():
    return Catalog()


@pytest.mark.parametrize('cost,mv,expected', [
    ('{X}{G}{U}', 2, False), ('{X}{U}', 1, True),
    ('{X}{X}', 0, True), ('{X}{X}{X}', 0, False),
    ('{1}{G} // {X}{U}', 2, True), ('{X}{G}{U} // {0}', 2, False),
    ('', 0, False), ('{0}', 0, True), ('{2}{G}', 3, False),
])
def test_early_budget(cost, mv, expected):
    assert early_play(dict(mv=mv, mana_cost=cost)) is expected


def test_additional_x_is_charged_once():
    assert early_play(dict(mv=2))
    extra=extract('As an additional cost to cast this spell, waterbend {X}.', '{U}', 1)
    assert extra['cast_mv']==2
    assert early_play(dict(mv=1, mana_cost='{U}', **extra))
    assert not early_play(dict(mv=1, mana_cost='{X}{U}', **extra))


def test_audit_in_both_languages(catalog, tmp_path, monkeypatch):
    rows=[dict(name=n, role='Main') for n in ['Hydroid Krasis','Walking Ballista','Benevolent River Spirit']]
    audit=engine.audit(catalog, rows, BuildSpec())
    assert audit['early_curve']==dict(total=1, excluded=1, examples=['Hydroid Krasis'])
    result=dict(spec=dict(name='Test'), audit=audit, cards=rows)
    monkeypatch.setattr(engine,'RUNS',tmp_path)
    target=tmp_path/engine.export_run(catalog,result)['run_id']
    zh=(target/'report.md').read_text('utf8')
    assert '每个 X 按 1' in zh and '排除示例包括 Hydroid Krasis' in zh
    en=audit_report_english(result)
    assert 'each X as 1' in en and 'Excluded examples include Hydroid Krasis' in en
    del audit['early_curve']
    assert '## Early plays' not in audit_report_english(result)


@pytest.mark.parametrize('role', ['finisher','wipe','interaction'])
def test_second_pass_keeps_answers_and_closers(catalog, monkeypatch, role):
    spells=['Hydroid Krasis','Opt','Consider','Brainstorm','Preordain','Ponder',
            'Counterspell','Impulse','Swan Song','Llanowar Elves','Rampant Growth','Explore']
    deck=dict(commander=None, identity='GU', drafted=spells+['Farseek'], spells=spells,
              lands=[], buildable=True)
    spec=BuildSpec(varied_play=False)
    monkeypatch.setattr(deck_building,'draft_score',lambda *args: 3)
    def roles(card):
        return dict(low=1, high=0, **{role:int(card['name']=='Hydroid Krasis')})
    monkeypatch.setattr(deck_building,'roles',roles)
    def revise():
        return deck_building.revise(catalog,deck,spec,evaluate=False)['deck_policy_changes']
    assert not revise()
    monkeypatch.setattr(deck_building,'roles',lambda card:dict(low=1, high=0))
    assert revise()==[dict(remove='Hydroid Krasis',add='Farseek')]


def test_stress_and_training_count_final_spells_only(catalog,monkeypatch):
    rows,_=catalog.parse((Path(__file__).parent/'fixtures/forge_cube.csv').read_text('utf-8-sig'))
    spec=BuildSpec(deck_policy='balanced')
    pod=draft.draft_pod(catalog,rows,spec,random.Random(spec.seed))
    for d in pod['decks']:
        d['spells']=['Hydroid Krasis','Walking Ballista','Benevolent River Spirit']
        assert deck_metrics(catalog,d)['low']==1
    monkeypatch.setattr(draft,'draft_pod',lambda *args,**kwargs:pod)
    assert draft.stress_test(catalog,rows,spec,5)['early_curve']==dict(decks=15,total=15,excluded=15)
