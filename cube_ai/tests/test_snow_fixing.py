from pathlib import Path
import random

import pytest

from cube_ai.catalog import Catalog
from cube_ai.config import BuildSpec
from cube_ai.draft import build_deck, draft_pod, stress_test
from cube_ai.engine import audit
from cube_ai.mana import land_fixing_colors, snow_cost, snow_sources
from cube_ai.localization import audit_report_english


@pytest.fixture(scope='module')
def catalog():
    return Catalog()


def test_snow_symbol_is_not_an_activated_ability_or_generic(catalog):
    assert snow_cost(catalog.cards["Arcum's Astrolabe"])==1
    assert snow_cost(dict(mana_cost='{2}',text='{S}: Draw a card.'))==0
    assert snow_cost(dict(mana_cost='{S}{S}'))==2
    assert snow_sources(catalog.cards,['Island','Fabled Passage','Boreal Shelf'])==1
    assert snow_sources({'x':dict(kind='land',type='Snow Land',fixing=[])},['x'])==0


@pytest.mark.parametrize('policy',['quality','balanced'])
def test_snow_requires_an_actual_on_color_source(catalog,policy):
    spec=BuildSpec(deck_policy=policy,varied_play=True)
    for land,expected in [('Boreal Shelf',True),('Arctic Treeline',False),('Command Tower',False)]:
        names=['Elder Owyn Lyons',"Arcum's Astrolabe",'Mind Stone',land]
        result=build_deck(catalog,names,spec,random.Random(9),'UW',readiness_hands=0)
        assert ("Arcum's Astrolabe" in result['spells'])==expected
        assert result['land_count']+len(result['spells'])+1==60
        assert (land in result['lands'])==(land!='Arctic Treeline')


def test_no_mandatory_snow_without_support_in_traditional_decks(catalog):
    spec=BuildSpec.from_dict(dict(mode='classic',deck_policy='balanced'))
    names=["Arcum's Astrolabe",'Icehide Golem','Mind Stone']
    deck=build_deck(catalog,names,spec,random.Random(4),'UW')
    assert deck['spells']==['Mind Stone']
    assert deck['land_count']==39


def test_audit_reports_snow_without_blocking_an_import(catalog):
    rows,_=catalog.parse((Path(__file__).parent/'fixtures/forge_cube.csv').read_text('utf-8-sig'))
    row=next(r for r in rows if r['role']=='Main')
    row['name']="Arcum's Astrolabe"
    spec=BuildSpec()
    a=audit(catalog,rows,spec)
    warnings=[i for i in a['issues'] if i['code']=='snow_source']
    assert warnings and warnings[0]['severity']=='warning'
    assert 'too few snow lands' in audit_report_english(dict(spec=spec.to_dict(),audit=a))
    next(r for r in rows if r['role']=='Land')['name']='Boreal Shelf'
    assert not any(i['code']=='snow_source' for i in audit(catalog,rows,spec)['issues'])


def test_lands_are_graded_for_legal_color_identity(catalog):
    # The triome can produce both preferred colors but cannot go in UW.
    spec=BuildSpec(players=2,rounds=1,pick_count=1,pack_size=5)
    pack=[dict(name=n,role='Land') for n in ['Raffine\'s Tower','Hallowed Fountain','Boreal Shelf','Temple Garden','Godless Shrine']]
    result=draft_pod(catalog,[],spec,random.Random(2),['UW','UW'],_packs=[list(pack),list(pack)])
    assert all(d['drafted']==['Hallowed Fountain','Boreal Shelf'] for d in result['decks'])


def test_fixing_stats_count_decks_once_and_ignore_mono_color(catalog):
    rows,_=catalog.parse((Path(__file__).parent/'fixtures/forge_cube.csv').read_text('utf-8-sig'))
    spec=BuildSpec(varied_play=True,deck_policy='balanced')
    report=stress_test(catalog,rows,spec,5)
    rng=random.Random(spec.seed)
    two=[d for _ in range(5) for d in draft_pod(catalog,rows,spec,rng)['decks']
         if d['buildable'] and len(d['identity'])==2]
    both=sum(any(set(d['identity'])<=land_fixing_colors(catalog.cards[n]) for n in d['lands']) for d in two)
    assert report['fixing_coverage']==dict(two_color=len(two),both_colors=both)
    assert 0<both<=len(two)
