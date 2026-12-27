"""Optional draft variety within the normal construction constraints."""
import hashlib
import re
from .combat import combat_bonus
from .casting_costs import curve_value
from .design import package_roles

# Require an actual menu. "Choose two target cards" and the reminder
# text for proliferate are not modal spells.
_CHOICES = re.compile(
    r"\bchoose (?:one|two|three|any number|one or more|up to two)(?: that hasn't been chosen)? [—-]\s*•"
    r"|(?:^|\n)(?:kicker|multikicker|cycling|overload|escalate|entwine|spree|flashback)\b",re.I)
_GIFT = re.compile(r"\b(?:opponents?|its controller|that player|each player) creates?\b",re.I)
_RECUR = re.compile(r"\b(?:mill|discard|surveil|flashback|escape|delve|unearth)\b|from (?:your|a) graveyard",re.I)
_ARTIFACT = re.compile(r"\b(?:treasure|clue|food|blood token|investigate|artifact (?:creature )?tokens?|artifacts you control|artifact spells)\b",re.I)
_GENERIC = {'control','draw'}

def options(card):
    text=card.get('text','')
    return bool(_CHOICES.search(text) or 'Adventure' in card.get('type',''))

def routes(card,spec):
    # Switching the second color is only possible for a mono-colored pick.
    color=card['identity']
    if color not in ('W','U','B','R','G') or curve_value(card)>3:
        return []
    tags=set(card.get('enablers',())) | set(card.get('payoffs',()))
    tags.difference_update(_GENERIC)
    text=card.get('text','')
    if len(tags)<2 or _GIFT.search(text):
        return []
    if 'graveyard' in tags and not _RECUR.search(text):
        tags.discard('graveyard')
    if 'artifacts' in tags and 'Artifact' not in card.get('type','') and not _ARTIFACT.search(text):
        tags.discard('artifacts')
    if 'spells' in tags and card.get('creature') and 'spells' not in card.get('payoffs',()):
        tags.discard('spells')
    if 'sacrifice' in tags and not any(package_roles(card)['sacrifice'].values()):
        tags.discard('sacrifice')
    possible=[(g,t) for g,themes in sorted(spec.pair_themes.items()) if color in g
              for t in themes if t in tags]
    for i,(guild,theme) in enumerate(possible):
        for other,alt in possible[i+1:]:
            if guild!=other and theme!=alt:
                return [(guild,theme),(other,alt)]
    return []

def variety_bonus(card,spec):
    # Stable across process restarts and independent of candidate traversal order.
    key=f"{spec.seed}|{card['name']}".encode()
    tie=int.from_bytes(hashlib.blake2s(key,digest_size=4).digest(),'big') / 2**32
    return (combat_bonus(card,spec) + .20*(tie-.5) + .20*bool(routes(card,spec)) + .17*options(card)
            - .15*bool(_GIFT.search(card.get('text',''))))

def variety_report(main,spec):
    pivots=[]
    for card in main:
        paths=routes(card,spec)
        if paths:
            pivots.append(dict(name=card['name'],color=card['identity'],paths=paths))
    examples=[]
    pivots.sort(key=lambda item:item['name'])
    for color in 'WUBRG':
        match=next((r for r in pivots if r['color']==color),None)
        if match:examples.append(match)
    return dict(enabled=spec.varied_play,pivots=len(pivots),choices=sum(map(options,main)),examples=examples)

def report_lines(report, *, english):
    from .config import THEME_NAMES
    from .localization import translate_text
    def label(key):
        text=THEME_NAMES[key]
        return translate_text(text) if english else text
    choices,pivots=report['choices'],report['pivots']
    if english:
        style='Variety' if report['enabled'] else 'Classic'
        lines=['','## Draft options','',f'{style} · {choices} main cards with multiple uses and {pivots} early picks that keep two color pairs open.',
               'Counts can overlap. Examples use monocolored cards costing three or less. Actual synergy depends on the draft.','']
    else:
        style='娱乐' if report['enabled'] else '经典'
        lines=['','## 轮抽选择','',f'{style}风格 · 有多种用法的主牌 {choices} 张，可转向不同色组的低费主牌 {pivots} 张。',
               '两项可重叠。示例为三费以内的单色牌，实际配合取决于抓到的牌。','']
    for example in report['examples']:
        lines.append('- '+example['name']+' → '+' / '.join(g+' '+label(t) for g,t in example['paths']))
    return lines
