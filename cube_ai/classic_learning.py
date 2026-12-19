"""Forge Draft activity learning. One example per actual participant, grouped by pod."""
from collections import Counter
import hashlib
import json
import time

import numpy as np

from . import forge, surrogate
from .cube_family import group_cubes, pool_counts
from .external_deck_evaluator import evaluate
from .forge_classic import deck_text
from .optimize import game_trace

FORMATS = {'legacy', 'modern', 'pauper', 'vintage', 'commander'}


def namespace(fmt):
    if fmt not in FORMATS:
        raise ValueError('不支持的合法性赛制')
    return surrogate.MODELS / 'classic' / fmt, 'draft-activity-1-' + fmt


def engine_scope():
    from .tuning import engine_key
    try:
        return engine_key(dict(forge.configuration(), backend='isolated'))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def deck_vector(catalog, deck):
    cards = [catalog.cards[n] for n in deck['spells']]
    removal = evaluate(cards)
    # Preserve the feature positions used by the shared fixed baselines.
    return np.array([
        len(cards)/40, (40-len(cards))/40,
        sum(c['mv'] for c in cards)/max(1,len(cards))/6,
        sum(c['quality'] for c in cards)/max(1,len(cards))/5,
        sum(c['mv'] <= 2 for c in cards)/40,
        *[sum(c[k] for c in cards)/40 for k in ('creature','interaction','wipe','ramp','draw','finisher')],
        sum(c['mv'] <= 1 for c in cards)/40, len(deck['lands'])/40,
        *[float(c in deck['identity']) for c in 'WUBRG'],
        removal['removal_power']/10, removal['classified']/10
    ], dtype=np.float32)


def verified_deck(catalog, folder, deck, index):
    name = deck['id']
    if not deck['buildable'] or not deck['engine_supported'] or not name.replace('_','').isalnum():
        raise ValueError
    path = folder / 'decks' / (name + '.dck')
    if not path.resolve().is_relative_to(folder.resolve()) or forge.sha256(path) != deck['export']['sha256']:
        raise ValueError
    if path.read_text(encoding='utf8') != deck_text(deck, name, index):
        raise ValueError
    if any(catalog.cards[n]['kind'] == 'land' for n in deck['spells']):
        raise ValueError
    if any(catalog.cards[n]['kind'] != 'land' for n in deck['lands']):
        raise ValueError
    return deck_vector(catalog, deck)


def collect(catalog, fmt, progress=lambda _: None):
    namespace(fmt)
    # Forge task workers hold only their current pool. Keep that fast path for
    # one-Cube histories and lazily expand once when another pool needs it.
    scope = engine_scope()
    expanded = False
    x, y, groups, cubes, sources = [], [], [], [], []
    entities, pools, seen, counts = {}, {}, set(), Counter()
    index = None
    invalid = (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError)
    for pos,path in enumerate(sorted(forge.MATCHES.glob('*/report.json'))):
        if pos and pos % 20 == 0:
            progress('学习历史实战：排除异常、重复比赛，按整桌与 Cube 分组')
        try:
            r = json.loads(path.read_text(encoding='utf8'))
            spec = r['spec']
            if spec['mode'] != 'classic' or spec['legality_format'] != fmt:
                continue
            games = r['games']
            if not isinstance(games, list):
                continue
            rules = r['rules']
            if (scope is None or r['engine']['fingerprint'] != scope or
                    (rules['players'], rules['deck_total_exported'], rules['starting_life'],
                     rules['commander_in_total']) != (2, 40, 20, False)):
                counts['engine'] += len(games)
                continue
            tables = {t['pod']: t['decks'] for t in r['tables']}
        except invalid:
            continue
        folder = path.parent
        try:
            original = json.loads((folder / 'cube.json').read_text(encoding='utf8'))
            rows = original['cards']
            cube = hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
            if cube != r['cube_sha256'] or original['spec'] != spec:
                raise ValueError
            if not expanded and any(row['name'] not in catalog.cards for row in rows):
                expanded = True
                from .catalog import Catalog
                if isinstance(catalog,Catalog) and catalog.source is None:
                    full = Catalog()
                    if full.signature != catalog.signature:
                        raise ValueError('牌库版本不匹配，请重新学习')
                    catalog = full
            if any(row['name'] not in catalog.cards for row in rows):
                raise ValueError
            # Role-only edits do not create a new source for generalization.
            pools[cube] = pool_counts([dict(row,role='card') for row in rows],catalog)
            pool = Counter(row['name'] for row in rows)
        except invalid:
            counts['pool'] += len(games)
            continue
        vectors, pods = {}, {}
        before = len(seen)
        for game in games:
            try:
                if game['outcome'] not in ('win','draw') or game.get('cache_hit') is not False:
                    continue
                if game['backend'] != 'isolated':
                    counts['engine'] += 1
                    continue
                pod, number = game['pod'], game['game']
                if type(pod) is not int or type(number) is not int or type(game['seed']) is not int:
                    raise ValueError
                if pod not in pods:
                    decks = tables[pod]
                    by_id = {d['id']: d for d in decks}
                    drafted = Counter(n for d in decks for n in d['drafted'])
                    if len(by_id) != len(decks) or len(decks) != spec['players'] or drafted - pool:
                        raise ValueError
                    ids = {n: surrogate.fingerprint(d) for n,d in by_id.items() if d.get('buildable')}
                    members = sorted(ids.values())
                    group = hashlib.sha256(json.dumps(members).encode()).hexdigest()
                    pods[pod] = by_id, ids, group, members
                by_id, ids, group, members = pods[pod]
                order = game['order']
                if len(order) != 2 or len(set(order)) != 2:
                    raise ValueError
                key = (tuple(ids[n] for n in order), game['seed'])
                if key in seen:
                    continue
                expected = ['-d', *(n+'.dck' for n in order), '-f','Draft','-n','1',
                            '-s',str(game['seed']),'-c',str(r['clock_seconds'])]
                if game['command'][-len(expected):] != expected:
                    raise ValueError
                log_path = folder / f'pod{pod:03d}_game{number:03d}.log'
                if game['log'] != log_path.name or not log_path.resolve().is_relative_to(folder.resolve()):
                    raise ValueError
                log = log_path.read_text(encoding='utf8')
                parsed = forge.verified_game_result(log,game,order)
                if parsed is None or (parsed['outcome']=='win' and
                        parsed['engine_seat'] != order.index(parsed['winner'])):
                    raise ValueError
                if index is None:
                    index = forge.card_index(forge.configuration())
                for n in order:
                    if (pod,n) not in vectors:
                        vectors[pod,n] = verified_deck(catalog,folder,by_id[n],index)
                players = game_trace(catalog, log, [by_id[n] for n in order], extended=True)['players']
                if any(p['complete_early_cycles'] < 4 for p in players.values()):
                    counts['short'] += 1
                    continue
                features = surrogate.contexts([vectors[pod,n] for n in order])
                labels = [[1-p['no_action_cycle_rate'], min(1,p['spellcasts']/(1.5*p['own_turns'])),
                           float(p['finisher_casts']>0)] for p in (players[n] for n in order)]
            except invalid:
                counts['evidence'] += 1
                continue
            seen.add(key)
            x.extend(features)
            y.extend(labels)
            groups.extend([group]*2)
            cubes.extend([cube]*2)
            entities[group] = members
        if len(seen) > before:
            sources.append(folder.name)
    families, report = group_cubes({c:pools[c] for c in sorted(set(cubes))})
    observed = dict(players=len(y), early_activity=float(np.mean([v[0] for v in y])) if y else None)
    return dict(format='classic:'+fmt,engine=scope,x=np.asarray(x,dtype=np.float32).reshape(-1,60),
                y=np.asarray(y,dtype=np.float32).reshape(-1,3),groups=groups,cubes=cubes,
                families=[families[c] for c in cubes],family_report=report,family_scope_complete=True,
                deck_entities=entities,sources=sources,games=len(seen),censored_games=counts['short'],
                excluded_engine_games=counts['engine'],excluded_evidence_games=counts['evidence'],
                excluded_pool_games=counts['pool'],observed=observed)


def train(catalog, fmt, progress=lambda _: None):
    from .ai_settings import ProcessLock
    folder, version = namespace(fmt)
    with ProcessLock(folder/'training'):
        started = time.perf_counter()
        progress('学习历史实战：排除异常、重复比赛，按整桌与 Cube 分组')
        data = collect(catalog,fmt,progress)
        return surrogate.fit_activity(catalog,data,folder,version,started)


def status(catalog, fmt):
    return surrogate.model_status(catalog,*namespace(fmt),engine_scope)


def active_model(catalog, fmt):
    model = surrogate.load_active(catalog,*namespace(fmt),engine_scope)
    return model if model and model.get('id') else None


def score_pool(catalog, rows, spec, model, trials=8):
    """Estimate early activity for actual pairs drafted from one candidate Cube."""
    import random
    from .draft import draft_pod
    from .forge_classic import classic_pairings, classic_min_games
    rng = random.Random(spec.seed)
    features = []
    for _ in range(trials):
        pod = draft_pod(catalog,rows,spec,rng,readiness_hands=0)
        decks = pod['decks']
        if not all(d.get('buildable') for d in decks):
            return None
        vectors = [deck_vector(catalog,d) for d in decks]
        pairs = classic_pairings(list(range(len(decks))),classic_min_games(len(decks)))
        # Features do not include seat order. Count each pair only once.
        for a,b in pairs[::2]:
            features.extend(surrogate.contexts([vectors[a],vectors[b]]))
    return float(surrogate.predict(model,features,'cpu')[:,0].mean())


def select_pool(catalog, spec, fixed, alternative, model):
    """Compare audited solutions on the same draft seeds. Keep ties with the fixed solver."""
    baseline = score_pool(catalog,fixed,spec,model)
    challenger = score_pool(catalog,alternative,spec,model)
    passed = baseline is not None and challenger is not None and challenger > baseline + .01
    return dict(model_id=model['id'],format=spec.legality_format,trials=8,baseline=baseline,
                alternative=challenger,selected='alternative' if passed else 'baseline')
