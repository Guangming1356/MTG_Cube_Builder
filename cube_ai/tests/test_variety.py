import json
import re

import pytest

from cube_ai.catalog import Catalog
from cube_ai.config import BuildSpec
from cube_ai.variety import options, routes, variety_bonus, variety_report, report_lines


def test_variety_opt_in_and_reproducibility():
    assert not BuildSpec.from_dict({}).varied_play
    spec=BuildSpec.from_dict({'varied_play':True})
    with pytest.raises(ValueError):
        BuildSpec.from_dict({'varied_play':'yes'})
    clone=BuildSpec.from_dict(json.loads(json.dumps(spec.to_dict())))
    card=Catalog().cards['Inspiring Overseer']
    assert variety_bonus(card,spec)==variety_bonus(card,clone)
    clone.seed+=1
    assert variety_bonus(card,spec)!=variety_bonus(card,clone)


def test_distinguish_choices_from_target_counts():
    cards=Catalog().cards
    for name in ['Abrade','Prismari Command','Cloud of Faeries','Vandalblast','Faithless Looting',
                 'Mosswood Dreadknight // Dread Whispers','Three Steps Ahead']:
        assert options(cards[name]),name
    for name in ['Victimize','Sylvan Library','Bloated Contaminator']:
        assert not options(cards[name]),name


def test_pivot_needs_different_pairs_and_different_themes():
    cards=Catalog().cards
    spec=BuildSpec()
    for name in ['Hunted Horror',"An Offer You Can't Refuse",'Slaughter Specialist','Third Path Iconoclast']:
        assert not routes(cards[name],spec),name
    card=cards['Inspiring Overseer']
    assert set(routes(card,spec))=={('BW','lifegain'),('UW','blink')}
    assert not routes(dict(card,cast_mv=4),spec)
    assert not routes(card,BuildSpec(pair_themes={'UW':['blink'],'RW':['blink']}))
    assert not routes(card,BuildSpec(pair_themes={'UW':['blink','lifegain']}))


def test_variety_reports_have_both_languages():
    cards=Catalog().cards
    summary=variety_report([cards['Inspiring Overseer'],cards['Abrade']],BuildSpec(varied_play=True))
    assert summary['pivots']==1 and summary['choices']==1
    english=' '.join(report_lines(summary,english=True))
    chinese=' '.join(report_lines(summary,english=False))
    assert 'BW Life gain' in english and not re.search('[\u4e00-\u9fff]',english)
    assert 'BW 回血' in chinese and 'Inspiring Overseer' in chinese
