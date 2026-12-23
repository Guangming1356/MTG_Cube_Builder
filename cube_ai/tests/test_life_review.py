import pytest

from cube_ai import forge, sim_cache
from cube_ai.life_review import winner_life, annotate, summarize_life, report_lines
from cube_ai.wipes import wipe_scope


def log_for(order, turns, events):
    lines=[]
    for t in range(1,turns+1):
        i=(t-1)%len(order)
        lines.append(f'Turn: Turn {t} (Ai({i+1})-{order[i]})')
        lines.extend(events.get(t,[]))
    return '\r\n'.join(lines+['Game Result: Game 1 ended in 777 ms. Ai(1)-a has won!'])


def test_sample_only_winner_turn_starts_and_keep_both_thresholds():
    order=['a','b','c']
    log=log_for(order,17,{3:['Life: Life: Ai(1)-a 40 > 1'],
                          11:['Life: Life: Ai(1)-a 1 > 10','Life: Life: Ai(2)-b 40 > 25','Life: Life: Ai(3)-c 40 > 0'],
                          13:['Life: Life: Ai(1)-a 10 > 2'],14:['Life: Life: Ai(1)-a 2 > 17']})
    g=dict(pod=1,game=0,order=order,**forge.parse_log(log))
    annotate(g,log,order,'Commander')
    assert g['winner_life']==dict(starting_life=40,samples=2,lowest=dict(turn=13,life=10),largest_gap=dict(turn=13,life=10,gap=15))
    s=summarize_life([g,dict(outcome='draw'),dict(outcome='win'),dict(outcome='engine_error')])
    assert (s['wins'],s['sampled'],s['low'],s['behind'])==(2,1,1,1)
    assert 'Pod 2, game 1' in report_lines(dict(life_review=s))[-1]
    assert '第 2 桌第 1 局' in report_lines(dict(life_review=s),english=False)[-1]
    assert report_lines({})==[]


@pytest.mark.parametrize('change',[
    ('Life: Life: Ai(1)-a 20','Life: Life: Ai(1)-a 19'),
    ('Life: Life: Ai(1)-a 20','Life: Life: Ai(1)-x 20'),
    ('Life: Life: Ai(1)-a 20','Life: malformed'),
    ('Turn: Turn 5','Turn: Turn 6'),
    ('Turn: Turn 7 (Ai(1)-a)','Turn: Turn 7 (Ai(1)-z)')])
def test_incomplete_trace_does_not_change_official_outcome(change):
    order=['a','b']
    log=log_for(order,11,{8:['Life: Life: Ai(1)-a 20 > 5']}).replace(*change)
    record=dict(forge.parse_log(log),winner_life={'stale':1})
    annotate(record,log,order,'Draft')
    assert 'winner_life' not in record and record['outcome']=='win'
    assert summarize_life([record]) is None


def test_early_finish_and_draw_are_excluded():
    order=['a','b']
    log=log_for(order,8,{2:['Life: Life: Ai(1)-a 20 > 4']})
    assert winner_life(log,order,'a',20) is None
    assert winner_life(log,order,'a',40) is None
    assert 'winner_life' not in annotate(dict(outcome='draw'),log,order,'Draft')
    assert not summarize_life([])


def test_cache_rechecks_life_and_preserves_old_record(monkeypatch,tmp_path):
    order=['a','b']
    log=log_for(order,10,{8:['Life: Life: Ai(1)-a 20 > 5']})
    record=dict(forge.parse_log(log),winner_life={'stale':1})
    for name in ['java','jar','a.dck','b.dck']:
        (tmp_path/name).write_bytes(b'fixture')
    monkeypatch.setattr(sim_cache,'get',lambda key:dict(record=record,log=log))
    config=dict(java=str(tmp_path/'java'),jar=str(tmp_path/'jar'),game_format='Draft')
    g=forge._cached_battle(config,tmp_path,order,1,40,tmp_path,'out.log')
    assert g['cache_hit'] and g['winner_life']['lowest']==dict(turn=9,life=5)
    assert record['winner_life']=={'stale':1}
    s=summarize_life([dict(g,pod=0,game=1)])
    assert s['low_threshold']==5 and s['gap_threshold']==8 and s['after_turn']==8


def test_sacrifice_does_not_cross_sentences_or_count_land_only_effects():
    assert wipe_scope('Each player sacrifices a creature of their choice.') is None
    assert wipe_scope('Each player chooses a land, then sacrifices the rest.') is None
    assert wipe_scope('Each player draws a card. Target player sacrifices all creatures they control.') is None
    assert wipe_scope('Each player chooses a creature they control, then sacrifices the rest.')=='creatures'
    assert wipe_scope('Each player exiles all creature cards from their graveyard, then sacrifices all creatures they control.')=='creatures'
    assert wipe_scope('Each player sacrifices all artifacts they control.')=='other'


def test_timeout_diagnostic_needs_both_directions_and_keeps_failure():
    a='Resolve Stack: When Felidar Guardian enters, you may exile another target permanent you control. (Targeting: [[Wispweaver Angel (136)]])'
    b='Resolve Stack: When Wispweaver Angel enters, you may exile another target creature you control. (Targeting: [[Felidar Guardian (144)]])'
    timeout='Stopping slow match as draw'
    def check(lines):
        return forge.parse_log('\n'.join(lines+['Game Result: Game 1 ended in 99 ms. Ai(1)-a has won!']))
    def detected(r):
        return any(f['code']=='repeated_blink' for f in r['diagnostics'])
    assert not detected(check([a,b]*10))
    assert not detected(check([a]*20+[b,timeout]))
    r=check([a,b]*10+[timeout])
    assert detected(r) and r['outcome']=='engine_timeout' and r['winner'] is None
