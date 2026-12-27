"""The submitted deck order is independent of Forge's actual first turn."""
import random

import pytest

from cube_ai import forge
from cube_ai.optimize import cross_uncertainty, paired_behavior, start_check
from cube_ai.turn_order import first_player, summarize_starts, report_lines, comparison_lines


def test_first_turn_counts_final_colors_and_ignores_submission_order():
    order=['a','b','c']
    log='Warning: Turn: Turn 1 (Ai(1)-a)\r\nTurn: Turn 1 (Ai(3)-c)\r\n'
    win=forge.annotate(dict(order=order,outcome='win',winner='c',first_player='a'),log,order,'Commander')
    assert win['first_player']=='c'
    draw=forge.annotate(dict(order=order,outcome='draw',winner=None),log,order,'Commander')
    unknown=forge.annotate(dict(order=order,outcome='win',winner='b',first_player='b'),'',order,'Commander')
    failed=forge.annotate(dict(order=order,outcome='engine_error',first_player='a'),log,order,'Commander')
    assert unknown['first_player'] is None and 'first_player' not in failed
    review=summarize_starts([win,unknown,draw,failed],dict(a='RU',b='GU',c='GU'))
    assert review==dict(games=2,wins=1,missing=1,groups=dict(GU=dict(starts=2,seats=4),RU=dict(starts=0,seats=2)))
    assert '| GU | 2 | 4 |' in report_lines(dict(turn_order=review))
    assert '## 实际先手' in report_lines(dict(turn_order=review),False)
    assert report_lines({})==[] and not summarize_starts([unknown],{})


@pytest.mark.parametrize('log',[
    '', 'Turn: Turn 2 (Ai(2)-b)', 'Turn: Turn 1 (Ai(1)-other)',
    'Turn: invalid\nTurn: Turn 1 (Ai(2)-b)', 'Action: Turn: Turn 1 (Ai(1)-a)',
])
def test_missing_turn_one_is_not_inferred(log):
    assert first_player(log,['a','b']) is None


def test_first_turn_in_two_player_game():
    assert first_player('Turn: Turn 1 (Ai(2)-b)\n',['a','b'])=='b'
    assert not first_player('Turn: Turn 1 (Ai(2)-b)\n',['b','b'])


def schedule(roles, pods=10):
    fixtures=[]
    games=[]
    for i in range(pods):
        fixtures.append(dict(fixture=i,pod=i))
        order=[f'f{i}_{role}' for role in ('old','new','anchor')]
        for first,winner in roles:
            games.append(dict(fixture=i,outcome='win',order=order,winner=f'f{i}_{winner}',
                              first_player=f'f{i}_{first}' if first else None))
    return dict(fixtures=fixtures,games=games)


def test_more_starts_alone_do_not_establish_a_better_deck():
    result=schedule([('new','new')]*4+[('old','old'),('anchor','anchor')])
    result['games'].append(dict(fixture=1,outcome='engine_timeout',first_player='f1_new',winner='f1_new'))
    stats=cross_uncertainty(result)
    assert stats['pod_bootstrap95']==[.5,.5]
    assert stats['starts']==dict(new=40,old=10,anchor=10,missing=0)
    assert stats['equal_start_interval']==[0,0]
    assert not start_check(stats)
    assert any('equal-weight' in line for line in comparison_lines(dict(cross=stats)))
    assert any('等权' in line for line in comparison_lines(dict(cross=stats),False))


def test_pod_has_one_vote_per_role_even_with_repeated_fixtures():
    result=schedule([('new','new'),('old','new'),('anchor','new')])
    extra=dict(result['games'][0],winner='f0_old')
    result['games']+=[extra]*9
    state=random.getstate()
    stats=cross_uncertainty(result)
    assert stats['equal_start_difference']==pytest.approx((.82+1+1)/3)
    assert stats['start_pods']==dict(old=10,new=10,anchor=10)
    assert start_check(stats)
    assert stats==cross_uncertainty(result) and random.getstate()==state


def test_uncertain_starts_block_only_the_new_acceptance_check():
    for roles,pods in [([('new','new')],10),([('new','new'),('old','new'),('anchor','new')],5),
                       ([('new','new'),('old','new'),('anchor','new'),(None,'new')],10)]:
        stats=cross_uncertainty(schedule(roles,pods))
        assert stats['pod_bootstrap95']==[1,1] and not start_check(stats)
    assert not start_check({}) and not comparison_lines(None)
    assert not start_check(cross_uncertainty(dict(fixtures=[],games=[])))


def test_start_threshold_and_gate_labels():
    from cube_ai.localization import gate_lines
    roles=[('old','new'),('new','new'),('anchor','new')]*3+[(None,'old')]
    stats=cross_uncertainty(schedule(roles,pods=6))
    assert start_check(stats)
    assert 'at least 6' in comparison_lines(dict(cross=stats))[-2]
    assert '90%' in comparison_lines(dict(cross=stats),False)[-2]
    gates=dict(observed_cross_regression=True,cross_advantage=True,equal_start_advantage=False)
    assert gate_lines(gates)[0]==gate_lines(gates)[1]
    assert 'balancing first turns' in gate_lines(gates)[2]
    assert '先手' in gate_lines(gates,False)[2]


def test_same_seat_can_pivot_colors_without_changing_actual_starter():
    def traces(colors,starts):
        player=dict(no_spell_first4_rate=.5,finisher_casts=1,interaction_casts=2,spellcasts=3)
        return dict(traces=[dict(pod=3,game=i,players={f'p003_s0_{colors}':player},
                                 first_player=f'p003_s{seat}_{colors}' if seat is not None else None)
                            for i,seat in enumerate(starts)])
    comparison=paired_behavior(traces('GU',[0,0,None]),traces('GR',[0,2,None]))
    assert comparison['different_starts_excluded']==1
    assert comparison['unverified_starts']==1 and comparison['paired_games']==2
