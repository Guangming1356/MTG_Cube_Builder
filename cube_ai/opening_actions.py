"""Opening actions observed in native Forge logs. Never used as a win label."""
from collections import Counter, defaultdict
import re

_EVENT = re.compile(r'^(?:Turn:|Combat: Ai\(|Add To Stack: Ai\()[^\r\n]*', re.M)
_TURN = re.compile(r'Turn: Turn ([0-9]{1,6}) \(Ai\(\d+\)-([^()\s]+)\)')
_CAST = re.compile(r'Add To Stack: Ai\(\d+\)-(\S+) cast .+')
_ATTACK = re.compile(r'Combat: Ai\(\d+\)-(\S+) assigned .+ to attack .+')


def opening_actions(log, order):
    """Count each seat once per window, even with extra combats or turns."""
    if len(order) not in (2,3) or len(set(order))!=len(order):
        return None
    turns=dict.fromkeys(order,0)
    cast=set()
    attacked=set()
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
        elif action:=_CAST.fullmatch(line):
            if action[1] not in turns:
                return None
            if action[1]==active and turns[active]<=2:
                cast.add(active)
        elif action:=_ATTACK.fullmatch(line):
            if action[1] not in turns:
                return None
            if action[1]==active and turns[active]<=5:
                attacked.add(active)
    if max(turns.values())<2:
        return None
    return {seat:dict(cast=seat in cast if n>=2 else None,
                      attacked=seat in attacked if n>=5 else None)
            for seat,n in turns.items()}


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
        return []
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
    return lines+['']
