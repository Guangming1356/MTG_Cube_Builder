"""Evidence for mass removal from printed Oracle text.

A broad answer may still need mana, timing or other conditions. The narrower
tags keep artifact hate and anti-flyer effects out of the creature-wipe floor.
"""
import re

# Oracle's plural forms use "all", singular forms use "each". A list of
# affected permanent types may name creatures after artifacts or enchantments.
_MASS = re.compile(
    r"\b(?:destroy|exile|return) (?:all|each) "
    r"(?P<scope>(?:(?:other|non[\w-]+|untapped|tapped|attacking|blocking|legendary|multicolored|colorless|white|blue|black|red|green|flying|artifact|enchantment),? ){0,5}?(?:creatures?|permanents?|artifacts?|enchantments?))\b"
    r"(?P<tail>[^.\n]*)")
_DAMAGE = re.compile(r"\bdamage to each creature\b(?P<tail>[^.\n]*)")
_NEGATIVE = re.compile(r"\b(?:each|all) creatures?(?: (?:your opponents control|an opponent controls|target player controls|with flying|without flying|you don't control))? gets? [+-][\dx]+/-(?:[1-9]\d*|x)\b")
_ONLY_OWN = re.compile(r"^ (?:you control|you own|in your graveyard|cards?\b|spells?\b)")
_EXCLUDE = re.compile(r"^ (?:that crewed|attached to|that blocked or were blocked by|that were blocked by|"
                      r"blocked by|blocking (?:it|or|this|enchanted|target)|created with)")
_LIMIT = re.compile(r"^ (?:named |of that type|with horsemanship|chosen this way|with (?:that name|a name originally)|that entered this turn|with flying|of (?:the|a|that) (?:chosen|creature) type|that share a creature type|"
                    r"with mana value [01] or less|with mana value [01]$|tokens?\b|with (?:an? |the )?[^.,]{0,16}counter on)")
_OVERLOAD = re.compile(r"\b(?:destroy|return|exile) target (?:nonland permanent|creature)\b(?! you (?:own|control))")
_SPECIAL = re.compile(
    r"each creature deals damage to itself equal to its power|"
    # Group sacrifice may follow a mass exile from graveyards (Living Death)
    # or a choice of survivors. Tie the subject to the same Oracle sentence.
    r"each (?:player|opponent) (?:[^.\n]{1,145}, then )?sacrifices all "
    r"(?:other )?(?:nonland )?(?:creatures|permanents) they control|"
    r"each (?:player|opponent) (?:chooses|puts) [^.\n]{0,100}?"
    r"\b(?:creatures?|permanents?)\b[^.\n]{0,100}?(?:, then| and) sacrifices the rest|"
    r"for each attacking creature, its owner puts it on|"
    r"for each creature your opponents control, create [^.]+\. each of those tokens fights")

def wipe_scope(text):
    """Return the strongest supported effect over all modes and faces."""
    t=text.lower()
    if not any(k in t for k in ('each ','all ','overload ')):
        return None
    if 'overload ' in t and _OVERLOAD.search(t):
        return 'creatures'
    if _SPECIAL.search(t):
        return 'creatures'
    limited=False
    other=bool(re.search(r"each (?:player|opponent) (?:[^.\n]{1,145}, then )?sacrifices all (?:artifacts|enchantments)\b",t))
    for match in _MASS.finditer(t):
        scope,tail=match.groups()
        if _ONLY_OWN.match(tail) or _EXCLUDE.match(tail):
            continue
        if match[0].startswith('return') and not re.search(r"to (?:their|its|that|those|the) [^.]{0,32}hands?\b",tail):
            continue
        if 'noncreature' in scope or not re.search(r'\b(?:creatures?|permanents?)\b',scope):
            if not re.search(r'^(?:,| and) (?:all )?(?:other )?creatures?\b',tail):
                other=True
                continue
            tail = re.sub(r'^(?:,| and) (?:all )?(?:other )?creatures?\b', '', tail)
        if _LIMIT.match(tail) or set(scope.split()) & {'white','blue','black','red','green','flying','multicolored','colorless'}:
            limited=True
            continue
        return 'creatures'
    # A single point clears small tokens. Repeated activations, scalable
    # damage and modes that can be chosen repeatedly can answer larger boards.
    repeatable = "same mode more than once" in t or "same mode multiple times" in t
    for match in _DAMAGE.finditer(t):
        tail=match['tail']
        if _ONLY_OWN.match(tail) or tail.startswith((' it blocked',' blocking it',' that blocked it')):
            continue
        prefix = t[t.rfind('\n', 0, match.start())+1:match.start()]
        small = re.search(r'\b1 $',prefix) and not repeatable and ': ' not in prefix and 'instead' not in tail
        if small or _LIMIT.match(tail) or tail.startswith(' for each aura'):
            limited=True
            continue
        return 'creatures'
    for match in _NEGATIVE.finditer(t):
        if 'with flying' in match[0] or match[0].endswith('/-1') and not repeatable:
            limited=True
        else:return 'creatures'
    if limited:return 'limited'
    if other:return 'other'
    return None


def report_line(counts, english=True):
    template = ('Mass creature removal in the main pool ({creatures}), narrow effects ({limited}), other permanent types ({other}). Only the first group counts toward the wipe minimum. Mana, timing and board state matter.'
                if english else '主牌有 {creatures} 张群体生物解牌，另有 {limited} 张范围有限、{other} 张只处理非生物。只有第一类计入扫场下限，实际效果取决于费用、时机和场面。')
    return template.format(**counts)
