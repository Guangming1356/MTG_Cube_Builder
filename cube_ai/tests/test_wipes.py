import random

import pytest

from cube_ai import draft
from cube_ai.catalog import Catalog
from cube_ai.config import BuildSpec
from cube_ai.engine import audit
from cube_ai.localization import audit_report_english
from cube_ai.wipes import report_line, wipe_scope


@pytest.fixture(scope='module')
def catalog():
    return Catalog()


@pytest.mark.parametrize('scope,names',[
    ('creatures', ['Living Death', 'Living End', 'Bringer of the Last Gift', 'Single Combat',
                   'Cataclysmic Gearhulk', 'Promise of Loyalty', 'Damn', 'Cyclonic Rift', 'Winds of Abandon', 'Evacuation',
                   'Aetherize', 'Aetherspouts', 'Kederekt Leviathan', 'All Is Dust',
                   'Oblivion Stone', 'Ugin, the Spirit Dragon', 'Gaze of Granite',
                   'Toxic Deluge', 'Blasphemous Act', 'Austere Command', 'Fiery Confluence',
                   'Ezuri\'s Predation', 'Phyrexian Scriptures', 'Earthquake']),
    ('limited', ['Hurricane','Whirlwind','Pest Control','Golgari Charm','Blazing Volley',
                 'Wirefly Hive','Borrowing the East Wind',"Tsabo's Decree"]),
    ('other', ['Fracturing Gust','Dismantling Wave','Meltdown','Scrap Mastery','Wave of Vitriol']),
    (None, ['Fleshbag Marauder','Global Ruin','Epicenter','Rakdos Charm','Day of the Dragons',"Lae'zel's Acrobatics",'Turn to Slag',
            'Corrosive Ooze','Golden Argosy','Mass Polymorph','Cathedral Membrane'])
])
def test_catalog_wipe_matches_oracle_and_feature_vector(catalog,scope,names):
    for name in names:
        card=catalog.cards[name]
        assert wipe_scope(card['text'])==card.get('wipe_scope')==scope, name
        assert card['wipe']==card['vector'][4]==(scope=='creatures'), name


def test_scope_prefers_the_broadest_mode():
    assert wipe_scope('Destroy all artifacts. Destroy all creatures with flying.')=='limited'
    assert wipe_scope('Destroy all enchantments. Destroy all creatures.')=='creatures'
    assert wipe_scope('Return all creature cards from your graveyard to your hand.') is None
    assert wipe_scope('All creatures get -2/-0 until end of turn.') is None
    assert wipe_scope('For each creature you control, target creature gets -2/-2.') is None


def test_breakdown_is_disjoint_and_reports_are_backward_compatible(catalog):
    rows=[dict(name=n,role='Main') for n in ['Damnation','Whirlwind','Meltdown','Rakdos Charm']]
    rows.append(dict(name='Nevinyrral, Urborg Tyrant',role='Commander'))
    spec=BuildSpec()
    a=audit(catalog,rows,spec)
    assert a['role_counts']['wipe']==1
    assert a['wipe_breakdown']==dict(creatures=1,limited=1,other=1)
    assert '扫场下限' in report_line(a['wipe_breakdown'],english=False)
    result=dict(audit=a,spec=spec.to_dict())
    assert 'Mass creature removal in the main pool (1)' in audit_report_english(result)
    a.pop('wipe_breakdown')
    assert 'Mass creature removal in the main pool' not in audit_report_english(result)


def test_first_answer_bonus_expires_between_picks(catalog,monkeypatch):
    spec=BuildSpec(players=2,rounds=1,pick_count=2,pack_size=4,varied_play=True)
    names=['Evacuation','Aetherize','Opt','Brainstorm']
    pack=[dict(name=n,role='Main') for n in names]
    monkeypatch.setattr(draft,'draft_score',lambda c,s: 3 if c['wipe'] else 3.2)
    spec.pair_themes={}
    def picks():
        result=draft.draft_pod(catalog,[],spec,random.Random(2),['GU','GU'],_packs=[list(pack),list(pack)])
        return [d['drafted'][:2] for d in result['decks']]
    assert picks()==[['Evacuation','Opt']]*2
    spec.varied_play=False
    assert picks()==[['Opt','Brainstorm']]*2


def test_late_wipes_are_a_preference_not_a_cap(catalog,monkeypatch):
    spec=BuildSpec(players=2,rounds=1,pick_count=4,pack_size=5,varied_play=True)
    spec.pair_themes={}
    names=['Time of Ice','Aetherize','Wash Out','Whelming Wave','Opt']
    pack=[dict(name=n,role='Main') for n in names]
    def picks(value):
        monkeypatch.setattr(draft,'draft_score',lambda c,s: value if c['wipe'] else 3)
        result=draft.draft_pod(catalog,[],spec,random.Random(2),['GU','GU'],_packs=[list(pack),list(pack)])
        return [d['drafted'][:4] for d in result['decks']]
    assert picks(3.25)==[names[:3]+['Opt']]*2
    assert picks(3.75)==[names[:4]]*2


@pytest.mark.parametrize('partner',['Wispweaver Angel','Restoration Angel','Saheeli Rai'])
def test_automatic_cube_rejects_felidar_loops_unless_opted_in(catalog,partner):
    rows=[dict(name=n,role='Main') for n in ['Felidar Guardian',partner]]
    checked=audit(catalog,rows,BuildSpec())
    assert any(i['code']=='combo' and partner in i['cards'] for i in checked['issues'])
    assert not any(i['code']=='combo' for i in audit(catalog,rows,BuildSpec(allow_infinite_combos=True))['issues'])
    # Restoration Angel cannot blink the other Angel.
    rows=[dict(name=n,role='Main') for n in ['Wispweaver Angel','Restoration Angel']]
    assert not any(i['code']=='combo' for i in audit(catalog,rows,BuildSpec())['issues'])
