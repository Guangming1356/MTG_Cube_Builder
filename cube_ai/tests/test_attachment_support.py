import random
from pathlib import Path

import pytest

from cube_ai import deck_building, draft
from cube_ai.attachment_support import attachment_piece, attachment_plan, support_count
from cube_ai.catalog import Catalog
from cube_ai.config import BuildSpec


@pytest.fixture(scope='module')
def catalog():
    return Catalog()


@pytest.mark.parametrize('plan,names', [
    ('both', ['Wyleth, Soul of Steel', 'Galea, Kindler of Hope', 'Valduk, Keeper of the Flame']),
    ('equipment', ['Jor Kadeen, First Goldwarden', 'Bruenor Battlehammer', 'Akiri, Fearless Voyager']),
    (None, ['Kodama of the West Tree', 'U.S.Agent, John Walker', 'Icingdeath, Frost Tyrant',
            "Toralf, God of Fury // Toralf's Hammer", 'Sram, Senior Edificer', 'The Locust God']),
])
def test_leader_plan_ignores_reminders_self_supplied_and_mixed_paths(catalog, plan, names):
    for name in names:
        assert attachment_plan(catalog.cards[name]) == plan, name


@pytest.mark.parametrize('allowed,names', [
    (['equipment', 'both'], ['Bonesplitter', 'Glimmer Lens', 'Icingdeath, Frost Tyrant']),
    (['both'], ['Sticky Fingers', 'Feather of Flight', 'Sheltered by Ghosts', 'Rancor',
                'Stark\'s Ingenuity', 'Besotted Knight // Betroth the Beast']),
    ([], ['Steelshaper\'s Gift', 'Stoneforge Mystic', 'Wyleth, Soul of Steel', 'Open the Armory',
          'Pendrell Flux', 'Pacifism', 'Parasitic Impetus', 'Darksteel Mutation', 'Frogify',
          'Control Magic', 'Animate Dead', 'On Thin Ice', 'Kenrith\'s Transformation']),
])
def test_counts_real_pieces_and_beneficial_auras(catalog, allowed, names):
    for name in names:
        assert [p for p in ['equipment', 'both'] if attachment_piece(catalog.cards[name], p)] == allowed, name


def test_prefer_supported_commanders_without_forcing_a_color_or_size_change(catalog):
    cards = catalog.cards
    wyleth = cards['Wyleth, Soul of Steel']
    jor = cards['Jor Kadeen, First Goldwarden']
    other = cards['Aurelia, the Warleader']
    picks = ['Bonesplitter', 'Sticky Fingers', 'Feather of Flight']
    assert support_count(cards, picks, attachment_plan(wyleth)) == 3
    assert support_count(cards, picks, attachment_plan(jor)) == 1
    best = ((30, 3.5), jor, 'RW', picks)
    backup = ((29.7, 3.4), wyleth, 'RW', picks)
    assert draft._varied_commander(cards, [best, backup], best) == backup
    for alternative in [((29.39, 3.4), other, 'RW', picks), ((29.9, 2.94), other, 'RW', picks),
                        ((30, 3.5), other, 'GW', picks), ((30, 3.5), other, 'RW', picks[:2]),
                        ((30, 3.5), wyleth, 'RW', ['Bonesplitter', 'Sticky Fingers', 'Pacifism'])]:
        assert draft._varied_commander(cards, [best, alternative], best) == best


def test_stronger_draft_order_preference_needs_three_complements():
    cards = {i: dict(enablers=['tokens']) for i in range(3)}
    a = ((29.74, 3.4), dict(mv=4, payoffs=['tokens']), 'BR', list(cards))
    b = ((30, 3.4), dict(mv=4, payoffs=['tokens']), 'BR', list(cards))
    assert draft._varied_commander(cards, [a, b], b) == a
    cards[2]['enablers'] = []
    assert draft._varied_commander(cards, [a, b], b) == b


def test_curve_adjustment_keeps_last_support_pieces(catalog, monkeypatch):
    spec = BuildSpec(varied_play=True, deck_policy='balanced')
    cmd = 'Jor Kadeen, First Goldwarden'
    spells = ['Bonesplitter', 'Swiftfoot Boots', 'Sword of Fire and Ice']
    deck = dict(commander=cmd, identity='RW', drafted=[cmd, *spells, 'Lightning Bolt'],
                spells=spells, lands=[], buildable=True)
    monkeypatch.setattr(deck_building, 'draft_score', lambda card, spec: 3)
    monkeypatch.setattr(deck_building, 'roles', lambda card: dict(low=int(card['mv']<=2), high=0))
    result = deck_building.revise(catalog, deck, spec, evaluate=False)
    assert set(result['spells']) == set(spells)
    spec.varied_play = False
    assert 'Lightning Bolt' in deck_building.revise(catalog, deck, spec, evaluate=False)['spells']


def test_stress_support_only_includes_final_spells(catalog, monkeypatch):
    rows, _ = catalog.parse((Path(__file__).parent/'fixtures/forge_cube.csv').read_text('utf-8-sig'))
    spec = BuildSpec(varied_play=True, deck_policy='balanced')
    pod = draft.draft_pod(catalog, rows, spec, random.Random(spec.seed))
    for i, deck in enumerate(pod['decks']):
        deck.update(commander='Wyleth, Soul of Steel', identity='RW', spells=[
            'Bonesplitter', 'Sticky Fingers', 'Pacifism' if i == 0 else 'Feather of Flight'])
        deck['drafted'].append('Swiftfoot Boots')
    monkeypatch.setattr(draft, 'draft_pod', lambda *a, **kw: pod)
    stats = draft.stress_test(catalog, rows, spec, 5)
    assert stats['attachment_support'] == [
        dict(name='Wyleth, Soul of Steel', plan='both', decks=15, low=5, total=40)]


def test_equipment_count_alone_does_not_replace_a_stronger_generic_leader(catalog):
    cards = catalog.cards
    names = ['Bonesplitter', 'Sticky Fingers', 'Feather of Flight', 'Glimmer Lens']
    generic = ((30., 3.8), cards['Aurelia, the Warleader'], 'RW', names)
    tempting = ((29.98, 3.4), cards['Wyleth, Soul of Steel'], 'RW', names)
    close = ((29.98, 3.5), cards['Wyleth, Soul of Steel'], 'RW', names)
    assert draft._varied_commander(cards, [tempting, generic], generic) == generic
    assert draft._varied_commander(cards, [close, generic], generic) == close


def test_rejecting_an_equipment_swap_does_not_promote_a_distant_third_option(catalog):
    cards = catalog.cards
    names = ['Bonesplitter', 'Sticky Fingers', 'Feather of Flight', 'Glimmer Lens']
    best = ((30., 3.8), cards['Aurelia, the Warleader'], 'RW', names)
    specialist = ((29.99, 3.4), cards['Wyleth, Soul of Steel'], 'RW', names)
    other = ((29.98, 3.38), cards['Sophina, Spearsage Deserter'], 'RW', names)
    assert draft._varied_commander(cards, [specialist, other, best], best) == best
