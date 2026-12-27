"""Read the actual first turn independently of submitted deck order."""
from collections import Counter, defaultdict
import re

_TURN = re.compile(r'^Turn:[^\r\n]*', re.M)
_FIRST = re.compile(r'Turn: Turn 1 \(Ai\(\d+\)-([^()\s]+)\)')


def first_player(log, order):
    """Missing or ambiguous turn one stays unknown, including on cache hits."""
    if len(order) not in (2, 3) or len(set(order)) != len(order):
        return None
    event = _TURN.search(log)
    first = event and _FIRST.fullmatch(event[0].rstrip())
    if not first or first[1] not in order:
        return None
    return first[1]


def summarize_starts(records, identities):
    games = wins = missing = 0
    groups = defaultdict(Counter)
    for game in records:
        if game['outcome'] not in ('win', 'draw'):
            continue
        first = game.get('first_player')
        if not first or first not in game['order']:
            missing += 1
            continue
        games += 1
        wins += game.get('winner') == first
        for seat in game['order']:
            group = groups[identities[seat]]
            group['seats'] += 1
            group['starts'] += seat == first
    if not games:
        return None
    return dict(games=games, wins=wins, missing=missing,
                groups={g: dict(v) for g,v in sorted(groups.items())})


def report_lines(summary, english=True):
    data = summary.get('turn_order')
    if not data:
        return []
    if english:
        lines = ['## Who went first?', '',
                 'The first player won {wins} of {games} games with a known start. '
                 'Games with an unknown start are excluded ({missing}). '
                 'Seating rotates, but Forge decides who takes the first turn.'.format(**data), '',
                 '| Final colors | Starts | Player appearances |']
    else:
        lines = ['## 实际先手', '',
                 '可确认先手的 {games} 局中，先手赢了 {wins} 局。另有 {missing} 局无法确认先手，已排除。'
                 '轮换的是座次，实际先手由 Forge 决定。'.format(**data), '',
                 '| 最终色组 | 先手次数 | 出场人次 |']
    lines.append('|---|---:|---:|')
    for group,row in data['groups'].items():
        lines.append(f"| {group} | {row['starts']} | {row['seats']} |")
    return lines+['']


def cross_starts(result):
    """Count starts by role. Old and new can have the same final colors."""
    counts=Counter()
    for game in result['games']:
        if game['outcome'] not in ('win','draw'):
            continue
        first=game.get('first_player')
        role=first.rsplit('_',1)[-1] if first and first in game.get('order',()) else None
        counts[role if role in ('old','new','anchor') else 'missing']+=1
    return {key:counts[key] for key in ('old','new','anchor','missing')}


def comparison_lines(sampling, english=True):
    cross=(sampling or {}).get('cross',{})
    starts=cross.get('starts')
    if not starts:
        return []
    interval=cross.get('equal_start_interval')
    if english:
        lines=['## First turns in cross-play','',
               'The old deck went first {old} times, the new deck {new} times and the reference deck {anchor} times. '
               'Games with an unknown start are excluded from the equal-weight check ({missing}).'.format(**starts)]
        lines.append('The equal-weight check gives each of the three starting roles one third of the weight. '
                     'The estimate is the new deck’s win share minus the old deck’s. The interval resamples draft pods.')
        lines.append('Equal-weight estimate {:+.1%}, 95% interval {:+.1%} to {:+.1%}.'.format(cross['equal_start_difference'],*interval)
                     if interval else 'Too few starting roles were observed for a reliable interval.')
    else:
        lines=['## 交叉对局的实际先手','',
               '旧版先手 {old} 次，新版先手 {new} 次，固定对手先手 {anchor} 次。另有 {missing} 局无法确认先手，未计入等权比较。'.format(**starts)]
        lines.append('三种先手情况各占三分之一，比较新版与旧版获胜比例之差。按原轮抓桌重采样估算区间。')
        lines.append('等权差值为 {:+.1%}，95% 区间为 {:+.1%} 至 {:+.1%}。'.format(cross['equal_start_difference'],*interval)
                     if interval else '先手样本不足，无法可靠估算区间。')
    lines.append('To pass, each role must start in at least 6 distinct draft pods, at least 90% of completed games must have a known start, and the lower end of the equal-weight 95% interval must exceed zero.' if english else
                 '每种先手至少覆盖 6 桌，至少 90% 的已完成对局可确认先手，且等权差值的 95% 区间下限高于零，才通过此项检查。')
    return lines+['']
