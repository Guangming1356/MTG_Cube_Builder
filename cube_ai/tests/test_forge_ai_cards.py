"""Exercise the optional AI setting without requiring an installed engine."""
import copy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import zipfile

import pytest

from cube_ai import forge,forge_ai_cards as ai,forge_compat,forge_worker,tuning


@pytest.fixture
def fixture(tmp_path,monkeypatch):
    home=tmp_path/'runtime'/'forge'
    monkeypatch.setattr(ai,'RUNTIME',home.parent)
    monkeypatch.setattr(ai,'NAMES',frozenset(['Sample']))
    path=home/'res'/'cardsfolder'/'cardsfolder.zip'
    path.parent.mkdir(parents=True)
    (home/'res'/'hello.txt').write_text('fixture')
    (home/'res'/'editions').mkdir()
    (home/'res'/'editions'/'info.txt').write_text('fixture')
    with zipfile.ZipFile(path,'w') as z:
        for n,kind,flag in [('Sample','Creature','All'),('Other','Artifact','All'),('Land','Land','All'),
                            ('Random','Creature','Random'),('NonCommander','Creature','NonCommander')]:
            z.writestr(n+'.txt',f'Name:{n}\r\nTypes:{kind}\r\nAI:RemoveDeck:{flag}\r\nOracle:Example\r\n')
    monkeypatch.setattr(ai,'SOURCE_SHA',ai._digest(path))
    test=tmp_path/'expected.zip'
    ai._build(path,test)
    monkeypatch.setattr(ai,'RESULT_SHA',ai._digest(test))
    for n in ['java','jar']:(home/n).write_text(n)
    config=dict(home=str(home),java=str(home/'java'),jar=str(home/'jar'),version='fixture',backend='resident',
                compatibility=dict(mode='ai',active=True,sha256='formatter'))
    return config,path


def test_card_mode_is_opt_in_and_confined_to_the_copy(fixture,tmp_path):
    config,path=fixture
    previous=copy.deepcopy(config)
    value=ai.configure(config)
    assert value['ai_cards']['active'] and config==previous
    assert ai._digest(path)==ai.SOURCE_SHA and Path(value['ai_archive']).resolve()!=path.resolve()
    with zipfile.ZipFile(path) as original,zipfile.ZipFile(value['ai_archive']) as adapted:
        assert original.namelist()==adapted.namelist()
        for name in original.namelist():
            expected=original.read(name)
            if name=='Sample.txt':expected=expected.replace(b'AI:RemoveDeck:All\r\n',b'')
            assert adapted.read(name)==expected
    review=ai.review(value,['Sample // Back','Other','Random','NonCommander','Land'])
    assert review==dict(adapted=['Sample // Back'],restricted=['Other'])
    output=tmp_path/'out'
    home=forge.worker_home(value,output)
    assert forge.worker_home(value,output)==home
    assert (home/'res/editions/info.txt').read_text()=='fixture'
    assert (home/'res/hello.txt').read_text()=='fixture'
    assert ai._digest(home/'res/cardsfolder/cardsfolder.zip')==ai.RESULT_SHA
    normal=forge.worker_home(previous,output)
    assert normal!=home and ai._digest(normal/'res/cardsfolder/cardsfolder.zip')==ai.SOURCE_SHA
    assert not list(forge.evidence_files(output))
    for mode in ('off','auto'):
        disabled=ai.configure(dict(value,compatibility=dict(mode=mode,active=mode=='auto')))
        assert not disabled['ai_cards']['active'] and 'ai_archive' not in disabled
        assert ai.review(disabled,['Sample'])['restricted']==['Sample']


@pytest.mark.parametrize('problem',['external','modified','loose','missing','unverified','wrong_output','write'])
def test_unverified_installations_keep_the_original(fixture,problem,monkeypatch):
    config,path=fixture
    if problem=='external':config['version']='external'
    if problem=='modified':path.write_bytes(b'unrecognized')
    if problem=='loose':(path.parent/'extra.txt').write_text('overlay')
    if problem=='missing':path.unlink()
    if problem=='unverified':config['compatibility']['active']=False
    if problem=='wrong_output':monkeypatch.setattr(ai,'RESULT_SHA','0'*64)
    if problem=='write':
        def fail(*args):raise OSError('unavailable')
        monkeypatch.setattr(ai,'_build',fail)
    value=ai.configure(config)
    assert value['ai_cards']==dict(active=False,requested=True,count=0)
    assert 'ai_archive' not in value
    assert forge_compat.signature(value)==forge_compat.signature(config)
    assert not list(ai.RUNTIME.glob('cache/ai-cards/*/cardsfolder.zip'))


def test_parallel_cache_and_damage(fixture,monkeypatch):
    config,path=fixture
    real=ai._build
    built=[]
    def track(*args):
        built.append(True)
        real(*args)
    monkeypatch.setattr(ai,'_build',track)
    with ThreadPoolExecutor(max_workers=6) as pool:
        values=list(pool.map(ai.configure,[config]*10))
    assert len(built)==1 and len({v['ai_archive'] for v in values})==1
    target=Path(values[0]['ai_archive'])
    target.write_bytes(b'damaged')
    assert ai.configure(config)['ai_cards']['active'] and len(built)==2
    assert ai._digest(path)==ai.SOURCE_SHA and ai._digest(target)==ai.RESULT_SHA
    (target.parent/'unexpected.txt').write_text('foreign')
    assert not ai.configure(config)['ai_cards']['active']


def test_ai_mode_has_separate_engine_worker_and_game_keys(fixture,tmp_path,monkeypatch):
    from cube_ai import sim_cache
    base,_=fixture
    fixed=ai.configure(base)
    assert forge_worker.worker_key(base)!=forge_worker.worker_key(fixed)
    assert tuning.engine_key(base)!=tuning.engine_key(fixed)
    assert forge.engine_description(fixed)['ai_cards']['active']
    keys=[]
    monkeypatch.setattr(sim_cache,'get',lambda k:keys.append(k))
    monkeypatch.setattr(forge,'_run_battle',lambda *args:dict(outcome='engine_error'))
    (tmp_path/'a.dck').write_text('a')
    for config in [base,fixed,base]:
        forge._cached_battle(config,tmp_path,['a'],1,90,tmp_path,'test.log')
    assert keys[0]==keys[2] and keys[0]!=keys[1]


def test_reports_are_localized_and_legacy_reports_stay_readable():
    result=dict(engine=dict(ai_cards=dict(active=True,requested=True)),
                coverage=dict(ai_cards=dict(adapted=['Trading Post'],restricted=['Other'])))
    en=ai.report_lines(result)
    zh=ai.report_lines(result,False)
    assert '## Forge AI card use' in en and '## Forge 试打用牌' in zh
    assert all('- '+n in en and '- '+n in zh for n in ['Trading Post','Other'])
    assert not ai.report_lines({})
    result['engine']['ai_cards']['active']=False
    assert 'unavailable' in ai.report_lines(result)[2]
