"""Support for commanders that reward attaching cards to creatures."""
from functools import lru_cache
import re

from .card_roles import resource_roles

MIN_ATTACHMENTS = 3

_EQUIPMENT = re.compile(
    r'\bequipped creatures?\b|\bis equipped\b|\bEquipment (?:are )?attached\b|'
    r'\bEquipment you control\b|\bEquipment spells?\b|\bequip abilit', re.I)
_BOTH = re.compile(r'\bAuras? (?:and|or) Equipment\b|\benchanted or equipped\b', re.I)
_GIFT = re.compile(
    r'\benchanted creature (?:gets? \+|has (?!base )|gains? )|'
    r'\bput (?:a|one|two) \+1/\+1 counters? on enchanted creature|\bumbra armor\b', re.I)
_HARM = re.compile(
    r"\b(?:loses all abilities|can.t attack|can.t block|doesn.t untap|"
    r"you control enchanted creature|gets? -\d|defender|goaded|sacrifice (?:this|enchanted) creature|its controller loses)\b", re.I)


def attachment_plan(card):
    """Only unambiguous payoffs. Ignore modification reminder text, back
    faces with equip abilities, and leaders with an independent Vehicle path.
    """
    if not card or ' // ' in card.get('type', ''):
        return None
    return _plan(card.get('text', ''))


@lru_cache(maxsize=2048)
def _plan(text):
    text = re.sub(r'\([^()]*\)', '', text)
    if 'Vehicle' in text or re.search(r'\bcreate [^.\n]*Equipment (?:artifact )?tokens?\b', text, re.I):
        return None
    if _BOTH.search(text):
        return 'both'
    if _EQUIPMENT.search(text):
        return 'equipment'
    return None


def attachment_piece(card, plan):
    if not plan:
        return False
    return _piece(card.get('type', ''), card.get('text', ''), plan)


@lru_cache(maxsize=4096)
def _piece(typ, text, plan):
    if 'Equipment' in typ:
        return True
    if 'Equipment' in text and 'token' in text:
        if resource_roles(dict(type_line=typ, oracle_text=text))['equipment_piece']:
            return True
    if plan == 'both' and re.search(
            r'\bcreate [^.\n]{0,70}Role token attached to target creature you control\b', text, re.I):
        return True
    if plan != 'both' or 'Aura' not in typ or _HARM.search(text):
        return False
    if not re.search(r'^Enchant creature(?: you control)?\s*$', text, re.I | re.M):
        return False
    return bool(_GIFT.search(text) or 'enchant creature you control' in text.lower())


def support_count(cards, names, plan):
    return sum(attachment_piece(cards[n], plan) for n in names)
