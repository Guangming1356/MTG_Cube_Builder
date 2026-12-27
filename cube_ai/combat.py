"""Combat support for Commander variety drafts."""
import re
from functools import lru_cache
from .casting_costs import curve_value

_BODY = re.compile(r"\b(?:living weapon|for mirrodin|job select|reconfigure)\b|"
                   r"(?:when [^.\n]+ enters, (?:roll a d20\.\s+1—9 \| )?|whenever you cast your second spell each turn, )create [^.\n]+creature token",re.I)
_ATTACK = re.compile(r"\bwhenever (?:you attack|[^.\n]{1,65} attacks\b)[^.\n]{0,155}"
                     r"(?:\. then )?[^.\n]{0,24}create [^.\n]{0,92}creature tokens?\b",re.I)
_TEAM = re.compile(r"(?:^|[.,]\s+|\n)(?:other )?(?:attacking )?creatures you control (?:have|gain) [^.\n]{0,70}double strike|"
                   r"whenever a creature you control attacks, [^.\n]{0,44}(?:deals? [1-9]|defending player loses)",re.I)
_EXTRA = re.compile(r"\badditional combat phase\b",re.I)
_RACE = re.compile(r"(?:deals? double that damage|would deal damage[^.\n]{0,100}twice that much)",re.I)


def needs_wearer(card):
    typ=card.get('type','')
    if 'Equipment' not in typ or 'Creature' in typ:
        return False
    return not _BODY.search(card.get('text',''))


def pressure(card):
    """Reward repeatable attackers and effects that let a team end the game."""
    text=card.get('text','')
    if not card.get('creature') or not text:
        return 0.
    return _pressure(text,curve_value(card))


@lru_cache(maxsize=8192)
def _pressure(text,cost):
    if 'attack' not in text.lower() and 'double' not in text.lower() and 'twice' not in text.lower():
        return 0.
    if _ATTACK.search(text) and 'token with defender' not in text.lower():
        if 'if you attacked with creatures with total power' in text.lower() or 'if you control an artifact' in text.lower():
            return 0.
        if cost>5:
            return .12
        if 'for each opponent' in text.lower() or 'haste' in text.lower():
            return .54
        return .42
    if _TEAM.search(text):
        return .44
    if _EXTRA.search(text) and 'haste' in text.lower() and 'attacks for the first time' in text.lower() and 'you may pay' not in text.lower():
        return .46
    if _RACE.search(text) and 'opponent' in text.lower():
        return .34
    return 0.


def combat_bonus(card,spec):
    """Scope the bonus to the requested combat and equipment lanes."""
    if spec.mode!='commander' or not spec.varied_play or not card.get('creature'):
        return 0.
    identity=card['identity']
    if len(identity)==2:
        return 1.35*pressure(card) if 'combat' in spec.pair_themes.get(identity,()) else 0.
    if identity in ('W','R','G','U','B') and curve_value(card)<=4:
        if any(identity in g and 'combat' in themes for g,themes in spec.pair_themes.items()):
            return pressure(card)*.75
    return 0.


def combat_values(names,cards,spec,identity):
    """Use the final colors, even when the drafter pivoted. Limit the premium
    to a few independently useful threats, preserving the normal quality cut.
    """
    if spec.mode!='commander' or not spec.varied_play or 'combat' not in spec.pair_themes.get(identity,()):
        return {}
    choices=[]
    for n in names:
        card=cards[n]
        bonus=pressure(card)
        if bonus:
            choices.append((card['quality']+bonus, n, min(.75,bonus*1.5)))
    choices.sort(reverse=True)
    return {n:bonus for _,n,bonus in choices[:3]}
