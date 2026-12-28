"""Early Forge activity is seat-level evidence and never changes game labels."""
from cube_ai import forge,sim_cache
from cube_ai.opening_actions import opening_actions,report_lines,summarize_actions
import pytest


def native(order,turns,extra):
    lines=[]
    for turn in range(1,turns+1):
        i=(turn-1)%len(order)
        lines.append(f'Turn: Turn {turn} (Ai({i+1})-{order[i]})')
        lines.extend(extra.get(turn,()))
    lines.append('Game Result: Game 1 ended in 777 ms. Ai(1)-a has won!')
    return '\r\n'.join(lines)


def test_combat_and_cast_use_own_turns_and_count_each_seat_once():
    order=['a','b','c']
    log=native(order,16,{
        1:['Add To Stack: Ai(1)-a activated Sol Ring', 'Add To Stack: Ai(2)-b cast Force of Will'],
        4:['Add To Stack: Ai(1)-a cast Opt', 'Add To Stack: Ai(1)-a cast Brainstorm'],
        8:['Add To Stack: Ai(2)-b cast Ancestral Recall'],
        14:['Combat: Ai(2)-b assigned Bear (22) to attack planeswalker (51).',
            'Combat: Ai(2)-b assigned Elf (23) to attack Ai(3)-c.',
            'Combat: Ai(3)-c blocked Bear (22).'],
        16:['Combat: Ai(1)-a assigned Giant (24) to attack Ai(3)-c.']})
    data=opening_actions(log,order)
    assert data==dict(a=dict(cast=True,attacked=False),b=dict(cast=False,attacked=True),
                      c=dict(cast=False,attacked=False))
    decks=[dict(id=n,identity='GU' if n!='c' else 'RU',buildable=True) for n in order]
    record=forge.annotate(dict(forge.parse_log(log),order=order,pod=0),log,order,'Commander')
    result=forge.summarize([record],[dict(pod=0,decks=decks)])
    assert result['opening_actions']['total']==dict(cast=1,cast_seats=3,attacked=1,attacked_seats=3)
    assert result['opening_actions']['groups']['GU']['attacked_seats']==2
    assert '| GU | 1/2 | 1/2 |' in report_lines(result)
    assert '| 全部 | 1/3 | 1/3 |' in report_lines(result,english=False)


def test_short_games_and_extra_turns_have_separate_denominators():
    order=['a','b']
    log=native(order,4,{3:['Add To Stack: Ai(1)-a cast Ponder']})
    log=log.replace('Turn 4 (Ai(2)-b)','Turn 4 (Ai(1)-a)')
    r=forge.annotate(dict(outcome='draw',order=order),log,order,'Draft')
    assert r['opening_actions']['b']==dict(cast=None,attacked=None)
    result=summarize_actions([r],dict(a='GU',b='RU'))
    assert result['total']==dict(cast=1,cast_seats=1,attacked=0,attacked_seats=0)
    assert '| All | 1/1 | — |' in report_lines(dict(opening_actions=result))
    assert 'RU' not in result['groups']
    assert report_lines({})==[]


@pytest.mark.parametrize('outcome',['engine_error','engine_timeout','process_timeout','unrecognized'])
def test_failed_games_do_not_count_even_with_stale_actions(outcome):
    order=['a','b']
    record=dict(outcome=outcome,opening_actions={'a':{},'b':{}},order=order)
    assert not summarize_actions([record],dict(a='GU',b='RU'))
    assert 'opening_actions' not in forge.annotate(record,native(order,10,{}),order,'Draft')


@pytest.mark.parametrize('bad',['Turn: Turn 5 (Ai(1)-unknown)','Turn: Turn 7 (Ai(1)-a)','Turn: malformed'])
def test_malformed_turns_cannot_change_verified_winner(bad):
    order=['a','b']
    log=native(order,10,{}).replace('Turn: Turn 5 (Ai(1)-a)',bad)
    record=forge.annotate(forge.parse_log(log),log,order,'Draft')
    assert record['winner']=='a' and 'opening_actions' not in record


def test_cached_result_recomputes_observations_without_editing_storage(tmp_path,monkeypatch):
    order=['a','b']
    log=native(order,10,{1:['Add To Stack: Ai(1)-a cast Opt']})
    stale=dict(forge.parse_log(log),opening_actions={'stale':1},first_player='b')
    for name in ['java','jar','a.dck','b.dck']:(tmp_path/name).write_bytes(b'test')
    monkeypatch.setattr(sim_cache,'get',lambda key:dict(record=stale,log=log))
    config=dict(java=str(tmp_path/'java'),jar=str(tmp_path/'jar'),game_format='Draft')
    r=forge._cached_battle(config,tmp_path,order,7,40,tmp_path,'out.log')
    assert r['cache_hit'] and r['opening_actions']['a']==dict(cast=True,attacked=False)
    assert stale['opening_actions']=={'stale':1}
    assert r['first_player']=='a' and stale['first_player']=='b'
    assert r['opening_cycles']==dict(a=['own','quiet','quiet','quiet'],b=['quiet']*4)
    assert 'opening_cycles' not in stale
