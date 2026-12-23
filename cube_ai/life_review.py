"""Life snapshots from native Forge wins, kept separate from training labels."""
import re

# Ignore unrelated text in ability descriptions. Reject malformed or discontinuous
# life/turn records rather than filling the gap with an assumed life total.
_EVENT = re.compile(r'^(?:Life|Turn):[^\r\n]*', re.M)
_TURN = re.compile(r'Turn: Turn (\d+) \(Ai\(\d+\)-([^()\s]+)\)')
_LIFE = re.compile(r'Life: Life: Ai\(\d+\)-(\S+) (-?\d+) > (-?\d+)')
_LIMITS = {40: (15, 10), 20: (8, 5)}


def winner_life(log, order, winner, starting_life):
    """Sample the winner's turn starts after four table rounds of turns."""
    if starting_life not in _LIMITS or winner not in order:
        return None
    life = dict.fromkeys(order, starting_life)
    if len(life) != len(order) or len(order) != (3 if starting_life == 40 else 2):
        return None
    turn = samples = changes = 0
    low = peak = None
    for event in _EVENT.finditer(log):
        line = event[0].rstrip()
        if line.startswith('Life:'):
            m = _LIFE.fullmatch(line)
            if not m or life.get(m[1]) != int(m[2]):
                return None
            changes += 1
            life[m[1]] = int(m[3])
            continue
        m = _TURN.fullmatch(line)
        if not m or int(m[1]) != turn + 1 or m[2] not in life:
            return None
        turn += 1
        if turn <= len(order) * 4 or m[2] != winner or life[winner] <= 0:
            continue
        samples += 1
        current = life[winner]
        gap = max(life.values()) - current
        if low is None or current < low['life']:
            low = dict(turn=turn, life=current)
        if peak is None or gap > peak['gap']:
            peak = dict(turn=turn, life=current, gap=gap)
    if not changes or not samples:
        return None
    return dict(starting_life=starting_life, samples=samples, lowest=low, largest_gap=peak)


def annotate(record, log, order, game_format):
    # Always recompute on a cache hit. Never trust saved interpretation or
    # let a missing life trace invalidate Forge's independently verified win.
    record.pop('winner_life', None)
    if record.get('outcome') == 'win':
        start = {'Commander': 40, 'Draft': 20}.get(game_format)
        data = winner_life(log, order, record['winner'], start)
        if data:
            record['winner_life'] = data
    return record


def summarize_life(records):
    wins = [r for r in records if r['outcome'] == 'win']
    samples = [r for r in wins if r.get('winner_life')]
    if not samples:
        return None
    starts = {r['winner_life']['starting_life'] for r in samples}
    if len(starts) != 1:
        return None
    start = starts.pop()
    gap, low = _LIMITS[start]
    behind = [r for r in samples if r['winner_life']['largest_gap']['gap'] >= gap]
    close = [r for r in samples if r['winner_life']['lowest']['life'] <= low]
    best = None
    if behind:
        game = max(behind, key=lambda r: r['winner_life']['largest_gap']['gap'])
        best = dict(pod=game['pod'], game=game['game'], **game['winner_life']['largest_gap'])
    return dict(wins=len(wins), sampled=len(samples), after_turn=4*(3 if start == 40 else 2),
                gap_threshold=gap, low_threshold=low, behind=len(behind), low=len(close), highlight=best)


def report_lines(summary, english=True):
    data = summary.get('life_review')
    if not data:
        return []
    if english:
        lines = ['## Winner life totals', '',
                 'Usable wins {sampled}/{wins}. At the start of a winner’s turn after table turn {after_turn}, '
                 'the winner trailed by at least {gap_threshold} life in {behind} games and had {low_threshold} life '
                 'or less in {low} games. Counts may overlap. Life totals show only part of the board state.'.format(**data)]
    else:
        lines = ['## 胜者血量回顾', '',
                 '可追踪胜局 {sampled}/{wins}。从全桌第 {after_turn} 回合结束后开始，按胜者自己的回合开始时统计。'
                 '有 {behind} 局胜者曾落后至少 {gap_threshold} 点生命，有 {low} 局曾剩 {low_threshold} 点或更少。'
                 '两项可重叠，血量只能反映部分局势。'.format(**data)]
    if best := data.get('highlight'):
        label = ('Pod {}, game {}. On turn {turn} the winner had {life} life and trailed by {gap}.' if english else
                 '第 {} 桌第 {} 局。第 {turn} 回合胜者剩 {life} 点生命，落后 {gap} 点。')
        lines.extend(['', label.format(best['pod']+1, best['game']+1, **best)])
    return lines
