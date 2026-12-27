from pathlib import Path
import random

import pytest

from cube_ai import draft
from cube_ai.catalog import Catalog
from cube_ai.combat import combat_bonus, combat_values, needs_wearer, pressure
from cube_ai.config import BuildSpec


@pytest.fixture(scope='module')
def catalog():
    return Catalog()


@pytest.mark.parametrize('expected,names', [
    (True, ['Swiftfoot Boots', 'Skeleton Key', 'Sword of Fire and Ice', 'Dowsing Dagger // Lost Vale']),
    (False, ["Toralf, God of Fury // Toralf's Hammer", 'Goblin Morningstar', 'Glimmer Lens',
             "Citizen's Crowbar", "Bitterthorn, Nissa's Animus", 'Cori-Steel Cutter', "Black Mage's Rod", 'Opt']),
])
def test_equipment_providing_a_body(catalog, expected, names):
    for name in names:
        assert needs_wearer(catalog.cards[name]) is expected, name


@pytest.mark.parametrize('expected,names', [
    (True, ['Aurelia, the Warleader', "Otharri, Suns' Glory", 'Anim Pakal, Thousandth Moon',
            'Hero of Bladehold', 'Blade Historian', 'Adeline, Resplendent Cathar', 'Hellrider']),
    (False, ['Toph, Greatest Earthbender', "W'Kabi, Shield of the Nation", 'Battle Cry Goblin',
             'Hellkite Charger', 'Éomer, Marshal of Rohan']),
])
def test_repeatable_pressure_excludes_narrow_support(catalog, expected, names):
    for name in names:
        assert bool(pressure(catalog.cards[name])) is expected, name


def test_final_colors_and_theme_control_combat_bonus(catalog):
    spec = BuildSpec(varied_play=True)
    spec.pair_themes = {'RW': ['combat'], 'UW': ['blink']}
    cards = catalog.cards
    names = ['Hero of Bladehold', 'Blade Historian', 'Adeline, Resplendent Cathar', 'Hellrider']
    result = combat_values(names, cards, spec, 'RW')
    assert len(result) == 3 and all(0 < v <= .75 for v in result.values())
    assert not combat_values(names, cards, spec, 'UW')
    assert all(combat_bonus(cards[n], spec) > 0 for n in names)
    for mode, varied, themes in [('classic', True, ['combat']), ('commander', False, ['combat']),
                                 ('commander', True, ['equipment'])]:
        spec.mode, spec.varied_play, spec.pair_themes = mode, varied, {'RW': themes}
        assert not combat_values(names, cards, spec, 'RW')
        assert not any(combat_bonus(cards[n], spec) for n in names)


def test_equipment_priority_updates_between_picks(catalog, monkeypatch):
    spec = BuildSpec(players=2, rounds=1, pick_count=4, pack_size=5, varied_play=True)
    names = ['Skeleton Key', 'Swiftfoot Boots', 'Mask of Memory', 'Mithril Coat', 'Opt']
    pack = [dict(name=n, role='Main') for n in names]
    monkeypatch.setattr(draft, 'draft_score', lambda c, s: 3.3 if needs_wearer(c) else 3.)
    def counts():
        result = draft.draft_pod(catalog, [], spec, random.Random(2), ['UW', 'UW'],
                                 _packs=[list(pack), list(pack)])
        return [d['drafted'][:4].index('Opt') if 'Opt' in d['drafted'][:4] else 4 for d in result['decks']]
    spec.pair_themes = {}
    assert counts() == [2, 2]
    spec.pair_themes = {'UW': ['equipment']}
    assert counts() == [3, 3]
    spec.varied_play = False
    assert counts() == [4, 4]


def test_combat_mix_replays_final_decks(catalog):
    fixture = Path(__file__).parent / 'fixtures' / 'forge_cube.csv'
    rows, _ = catalog.parse(fixture.read_text('utf-8-sig'))
    spec = BuildSpec(varied_play=True, deck_policy='balanced')
    stats = draft.stress_test(catalog, rows, spec, 5)
    rng = random.Random(spec.seed)
    groups = {}
    for _ in range(5):
        for deck in draft.draft_pod(catalog, rows, spec, rng)['decks']:
            cards = [catalog.cards[n] for n in deck['spells']]
            groups.setdefault(deck['identity'], []).append(dict(
                gear=sum(map(needs_wearer, cards)), creatures=sum(c['creature'] for c in cards),
                pressure=sum(bool(pressure(c)) for c in cards)))
    assert sum(map(len, groups.values())) == 15
    assert not stats['bracket_check']['violations']
    assert stats['combat_mix'] == {
        g: dict(decks=len(ds), heavy=sum(d['gear'] >= 5 for d in ds),
                **{k: round(sum(d[k] for d in ds) / len(ds), 2) for k in ds[0]})
        for g, ds in groups.items()}
