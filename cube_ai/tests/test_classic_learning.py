"""Local Forge evidence fixtures. No network, API key or JVM required."""
import hashlib
import json
from types import SimpleNamespace

import numpy as np
import pytest

from cube_ai import classic_learning as learning, forge, forge_classic, server, surrogate
from cube_ai.catalog import Catalog
from cube_ai.config import BuildSpec

SCOPE = ['test-jar','test-java','isolated','test-bridge']


@pytest.fixture(scope='module')
def catalog():
    return Catalog()


@pytest.fixture
def match(catalog, tmp_path, monkeypatch):
    monkeypatch.setattr(forge,'MATCHES',tmp_path/'matches')
    monkeypatch.setattr(learning,'engine_scope',lambda:SCOPE)
    monkeypatch.setattr(forge,'configuration',lambda:{})
    folder=forge.MATCHES/'example'
    (folder/'decks').mkdir(parents=True)
    names=['Lightning Bolt','Swords to Plowshares','Counterspell','Dark Ritual']
    index={n.casefold():n for n in names+['Island']}
    monkeypatch.setattr(forge,'card_index',lambda _:index)
    decks=[]
    for i,name in enumerate(names):
        deck=dict(id=f'd{i}',guild='UW',identity='UW',buildable=True,engine_supported=True,
                  commander=None,spells=[name],lands=[],basics={'U':39},drafted=[name])
        deck['export']=forge_classic.write_classic_deck(deck,folder/'decks'/f'd{i}.dck',index,catalog)
        decks.append(deck)
    spec=dict(mode='classic',players=4,legality_format='vintage')
    rows=[dict(name=name,role='Main') for name in names]
    (folder/'cube.json').write_text(json.dumps(dict(cards=rows,spec=spec)),encoding='utf8')
    games=[]
    for number,(a,b) in enumerate([(0,3),(3,0),(1,2),(2,1)]):
        first,second=f'd{a}',f'd{b}'
        lines=[]
        for turn in range(5):
            lines.extend([f'Turn: Turn {2*turn+1} (Ai(1)-{first})',f'Turn: Turn {2*turn+2} (Ai(2)-{second})',
                          f'Add To Stack: Ai(1)-{first} cast {names[a]}'])
        lines.append(f'Game Result: Game 1 ended in 10 ms. Ai(1)-{first} has won!')
        log=f'pod000_game{number:03d}.log'
        (folder/log).write_text('\n'.join(lines),encoding='utf8')
        games.append(dict(pod=0,game=number,backend='isolated',seed=number,cache_hit=False,log=log,
                          outcome='win',winner=first,order=[first,second],
                          command=['java','sim','-D','decks','-d',first+'.dck',second+'.dck','-f','Draft','-n','1','-s',str(number),'-c','60']))
    report=dict(spec=spec,tables=[dict(pod=0,decks=decks)],games=games,
                cube_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
                engine={'fingerprint':SCOPE},clock_seconds=60,
                rules=dict(players=2,deck_total_exported=40,starting_life=20,commander_in_total=False))
    (folder/'report.json').write_text(json.dumps(report),encoding='utf8')
    return folder,report


def test_two_players_per_game_one_group_per_pod(match,catalog):
    data=learning.collect(catalog,'vintage')
    assert data['games']==4 and data['x'].shape==(8,60)
    assert data['y'][:,0].tolist()==[1,0]*4
    assert len(set(data['groups']))==1 and len(next(iter(data['deck_entities'].values())))==4
    assert data['observed']==dict(players=8,early_activity=.5)
    assert data['x'][0,19]>0
    assert learning.collect(catalog,'legacy')['games']==0


@pytest.mark.parametrize('damage,valid,field,excluded',[
    ('log',3,'excluded_evidence_games',1),('command',3,'excluded_evidence_games',1),
    ('deck',2,'excluded_evidence_games',2),('pool',0,'excluded_pool_games',4),
    ('seat',3,'excluded_evidence_games',1),('engine',0,'excluded_engine_games',4),
    ('path',3,'excluded_evidence_games',1),('short',3,'censored_games',1),
    ('duplicate',4,'excluded_evidence_games',0),('cached',3,'excluded_evidence_games',0),
    ('seat_log',3,'excluded_evidence_games',1),('winner',3,'excluded_evidence_games',1)])
def test_reject_invalid_evidence_without_losing_other_games(match,catalog,damage,valid,field,excluded):
    folder,r=match
    game=r['games'][0]
    if damage=='log':(folder/game['log']).write_text('no result')
    if damage=='command':game['command'][-7]='Commander'
    if damage=='deck':(folder/'decks'/'d0.dck').write_text('altered')
    if damage=='pool':(folder/'cube.json').write_text('{}')
    if damage=='seat':game['order'].reverse()
    if damage=='engine':r['engine']['fingerprint']=['different']
    if damage=='path':game['log']='../outside.log'
    if damage=='short':(folder/game['log']).write_text('Game Result: Game 1 ended in 10 ms. Ai(1)-d0 has won!')
    if damage=='duplicate':r['games'].append(game)
    if damage=='cached':game['cache_hit']=True
    if damage=='seat_log':
        log=folder/game['log']
        log.write_text(log.read_text().replace('Ai(1)-d0 has won','Ai(2)-d0 has won'))
    if damage=='winner':game['winner']='d3'
    (folder/'report.json').write_text(json.dumps(r),encoding='utf8')
    data=learning.collect(catalog,'vintage')
    assert data['games']==valid and data[field]==excluded


def test_training_dispatch_and_isolation(match,catalog):
    spec=BuildSpec.from_dict({'mode':'classic','legality_format':'vintage'})
    result=server.execute_operation(SimpleNamespace(catalog=catalog),'learn-games',spec,[],{},lambda _:None)
    assert result['format']=='classic:vintage' and result['games']==4 and not result['active']
    assert learning.status(catalog,'vintage')['latest']==result
    assert learning.status(catalog,'legacy')['latest'] is None
    assert surrogate.status(catalog)['latest'] is None
    with pytest.raises(ValueError):learning.namespace('../models')


def test_training_validates_a_separate_candidate(catalog,monkeypatch):
    rng=np.random.default_rng(5)
    cubes=[f'pool{i//12}' for i in range(120)]
    data=dict(x=rng.random((120,60),dtype=np.float32),y=rng.random((120,3),dtype=np.float32),
              groups=[f'pod{i//4}' for i in range(120)],cubes=cubes,families=cubes,deck_entities={},
              games=60,family_scope_complete=True,sources=['fixture'],engine=SCOPE,format='classic:vintage')
    monkeypatch.setattr(learning,'collect',lambda *_:data)
    report=learning.train(catalog,'vintage')
    folder,version=learning.namespace('vintage')
    assert (folder/report['id']/'model.json').is_file()
    assert report['version']==version and report['status']=='diagnostic' and not report['active']
    assert report['split']=='cube_family_and_deck_group'
    assert not (surrogate.MODELS/'active.json').exists() and not (folder/'active.json').exists()


def test_alternative_requires_an_activity_margin(monkeypatch):
    scores=iter([.60,.61,.60,.62])
    monkeypatch.setattr(learning,'score_pool',lambda *_:next(scores))
    args=(None,SimpleNamespace(legality_format='vintage'),[],[],dict(id='fixture'))
    assert learning.select_pool(*args)['selected']=='baseline'
    assert learning.select_pool(*args)['selected']=='alternative'


def test_scoring_drafts_pairs_without_commander(catalog):
    from cube_ai.vintage_data import reference
    cube=reference(catalog)
    spec=BuildSpec.from_dict(cube['spec'])
    weights=np.zeros((61,3))
    weights[-1,0]=.5
    model=dict(kind='ridge',mean=[0]*60,scale=[1]*60,weights=weights)
    assert learning.score_pool(catalog,cube['cards'],spec,model,trials=2)==.5

def test_build_uses_model_only_after_validation_and_keeps_ties(catalog,monkeypatch):
    from cube_ai.engine import build
    store=SimpleNamespace(scorer=lambda spec:(lambda card:0,None))
    spec=BuildSpec.from_dict(dict(mode='classic',legality_format='vintage',seed=222))
    monkeypatch.setattr(learning,'active_model',lambda *_:None)
    standard=build(catalog,spec,store=store)
    assert 'draft_activity' not in standard['provenance']
    model=dict(kind='ridge',id='fixture',mean=[0]*60,scale=[1]*60,weights=np.zeros((61,3)))
    monkeypatch.setattr(learning,'active_model',lambda *_:model)
    comparison=build(catalog,spec,store=store)
    assert comparison['audit']['hard_errors']==0 and comparison['cards']==standard['cards']
    trial=comparison['provenance']['draft_activity']
    assert trial['selected']=='baseline' and trial['trials']==8
    scores=iter([.50,.55])
    monkeypatch.setattr(learning,'score_pool',lambda *_:next(scores))
    alternative=build(catalog,spec,store=store)
    assert alternative['provenance']['draft_activity']['selected']=='alternative'
    assert alternative['cards']!=standard['cards'] and alternative['audit']['hard_errors']==0


def test_learning_in_english_match_report(match,catalog):
    from cube_ai.localization import match_report_english
    report=learning.train(catalog,'vintage')
    _,r=match
    r.update(learning=report,summary=dict(completed=4,outcomes={'win':4}),coverage=dict(supported=4,total=4),
             skipped_pods=0,pods=1,games_per_pod=4)
    r['engine']['version']='fixture'
    text=match_report_english(r)
    assert 'Eligible games 4' in text and 'Early action rate 50.0%' in text and 'No new model was activated' in text
    assert '两人' not in text


def test_worker_snapshot_loads_compatible_history_once(match,catalog,monkeypatch):
    folder,r=match
    thin=Catalog.from_records([catalog.cards['Lightning Bolt']],catalog.snapshot,catalog.signature)
    calls=[]
    def load(self):
        calls.append(True)
        self.__dict__.update(catalog.__dict__)
    monkeypatch.setattr(Catalog,'__init__',load)
    full=learning.collect(catalog,'vintage')
    assert not calls
    result=learning.collect(thin,'vintage')
    assert calls==[True] and len(thin.cards)==1
    assert result['games']==4 and result['excluded_evidence_games']==0
    assert result['families']==full['families'] and np.array_equal(result['x'],full['x'])
    thin.signature='older'
    mismatch=learning.collect(thin,'vintage')
    assert mismatch['games']==0 and mismatch['excluded_pool_games']==4
