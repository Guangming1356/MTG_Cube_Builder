"""Opening actions observed in native Forge logs. Never used as a win label."""
from collections import Counter, defaultdict
import re

_EVENT = re.compile(r'^(?:Turn:|Combat: Ai\(|Add To Stack: Ai\()[^\r\n]*', re.M)
_TURN = re.compile(r'Turn: Turn ([0-9]{1,6}) \(Ai\(\d+\)-([^()\s]+)\)')
_STACK = re.compile(r'Add To Stack: Ai\(\d+\)-(\S+) (cast|activated) .+')
_ATTACK = re.compile(r'Combat: Ai\(\d+\)-(\S+) assigned .+ to attack .+')


CATEGORIES = ('own', 'off', 'ability', 'attack', 'quiet')


def opening_actions(log, order):
    result = opening_review(log, order)
    return result[0] if result else None


def opening_review(log, order):
    """Scan once. Each cycle starts on an own turn and ends at the next.

    Use the first four complete cycles per seat, as in extended game traces.
    The category with the lowest index wins, regardless of event order.
    A trigger, a land drop and a spell before the player's first turn do
    not put an action into a cycle.
    """
    if len(order) not in (2,3) or len(set(order))!=len(order):
        return None
    turns=dict.fromkeys(order,0)
    cast=set()
    attacked=set()
    own,off,ability,attack,quiet=range(len(CATEGORIES))
    cycles={seat:[quiet]*4 for seat in order}

    def note(seat, category):
        i=turns[seat]-1
        if 0<=i<4 and category<cycles[seat][i]:
            cycles[seat][i]=category

    active=None
    number=0
    for match in _EVENT.finditer(log):
        line=match[0].rstrip()
        if line.startswith('Turn:'):
            turn=_TURN.fullmatch(line)
            if not turn or int(turn[1])!=number+1 or turn[2] not in turns:
                return None
            if min(turns.values())>=5:
                break
            number+=1
            active=turn[2]
            turns[active]+=1
        elif action:=_STACK.fullmatch(line):
            seat=action[1]
            if seat not in turns:
                return None
            if action[2]=='activated':
                note(seat,ability)
            elif seat==active:
                note(seat,own)
                if turns[seat]<=2:
                    cast.add(seat)
            else:
                note(seat,off)
        elif action:=_ATTACK.fullmatch(line):
            if action[1] not in turns:
                return None
            if action[1]==active and turns[active]<=5:
                attacked.add(active)
                note(active,attack)
    if max(turns.values())<2:
        return None
    actions={seat:dict(cast=seat in cast if n>=2 else None,
                       attacked=seat in attacked if n>=5 else None)
             for seat,n in turns.items()}
    complete={seat:[CATEGORIES[i] for i in cycles[seat]]
              for seat,n in turns.items() if n>=5}
    return actions,complete


def summarize_cycles(records, identities):
    groups=defaultdict(Counter)
    total=Counter()
    for record in records:
        if record['outcome'] not in ('win','draw'):
            continue
        observed=record.get('opening_cycles')
        if not isinstance(observed,dict):
            continue
        for seat,cycles in observed.items():
            if (seat not in record['order'] or seat not in identities
                    or not isinstance(cycles,list) or len(cycles)!=4 or any(k not in CATEGORIES for k in cycles)):
                continue
            groups[identities[seat]].update(cycles)
            total.update(cycles)
    if not total:
        return None

    def row(counter):
        return dict(cycles=sum(counter.values()), **{k:counter[k] for k in CATEGORIES})
    return dict(total=row(total),groups={g:row(v) for g,v in sorted(groups.items())})


def summarize_actions(records, identities):
    totals=Counter()
    groups=defaultdict(Counter)
    for record in records:
        if record['outcome'] not in ('win','draw'):
            continue
        actions=record.get('opening_actions')
        if not actions or set(actions)!=set(record['order']):
            continue
        for seat,observed in actions.items():
            for key in ('cast','attacked'):
                if observed[key] is None:
                    continue
                for counts in (totals, groups[identities[seat]]):
                    counts[key]+=int(observed[key])
                    counts[key+'_seats']+=1
    if not totals:
        return None
    def row(counts):
        return {key:counts[key] for key in ('cast','cast_seats','attacked','attacked_seats')}
    return dict(total=row(totals),groups={g:row(v) for g,v in sorted(groups.items())})


def report_lines(summary,english=True):
    data=summary.get('opening_actions')
    if not data:
        return cycle_lines(summary,english)
    if english:
        lines=['## Opening actions','',
               'Each seat counts once per game if it reached the indicated personal turn. '
               'Only spells cast on the player’s own turns count. Declaring an attack counts even if blocked.','',
               '| Final colors | Cast by turn two | Attacked by turn five |']
    else:
        lines=['## 前期行动','',
               '每局每个座位只统计一次，须打到相应的己方回合。只计己方回合施放的咒语。宣告进攻即计入，即使被阻挡。','',
               '| 最终色组 | 前两回合施法 | 前五回合进攻 |']
    lines.append('|---|---:|---:|')
    for group,counts in [('All' if english else '全部',data['total']),*data['groups'].items()]:
        def ratio(key):
            n=counts[key+'_seats']
            return f"{counts[key]}/{n}" if n else '—'
        lines.append(f"| {group} | {ratio('cast')} | {ratio('attacked')} |")
    return lines+['']+cycle_lines(summary,english)


def cycle_lines(summary,english=True):
    data=summary.get('opening_cycles')
    if not data:
        return []
    if english:
        lines=['## First four complete turn cycles','',
               'A cycle runs from the start of your turn to the start of your next turn. Only seats that reached their fifth turn count. Each cycle goes in the first matching action column from left to right. Land drops and automatic triggers are excluded. A quiet cycle can mean holding mana open.','',
               '| Final colors | Cycles | Cast on own turn | Cast on another turn | Activated an ability | Attacked | Quiet |']
    else:
        lines=['## 前四个完整行动周期','',
               '每个周期从自己的回合开始，到下个己方回合前结束。只统计打到第五个己方回合的座位。每个周期按表中从左到右第一个符合的行动计一次。下地和自动触发不计入，未记录行动也可能是留费等待。','',
               '| 最终色组 | 完整周期 | 己方回合施法 | 其他回合施法 | 启动异能 | 宣告进攻 | 未记录行动 |']
    lines.append('|---|'+'---:|'*6)
    for group,counts in [('All' if english else '全部',data['total']),*data['groups'].items()]:
        values=' | '.join(str(counts[k]) for k in ('cycles',*CATEGORIES))
        lines.append(f'| {group} | {values} |')
    return lines+['']
