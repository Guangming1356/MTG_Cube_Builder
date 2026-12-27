"""Spell selection with fixed drafted pool, commander and nonbasic lands."""
from collections import Counter
import random

from .brackets import DeckRules,deck_report,is_gc
from .design import deck_design_report,package_roles
from .draft import opening_test,spell_fits_deck
from .casting_costs import curve_value,early_play
from .attachment_support import MIN_ATTACHMENTS, attachment_plan, attachment_piece
from .combat import combat_values
from .mana import snow_cost,snow_sources
from .draft_strength import draft_score,mill_pair_enabled,MILL_PAIR

VARIANTS={
    'conservative':dict(low=10,high=8,swaps=4),
    'balanced':dict(low=12,high=6,swaps=6),
    'protected':dict(low=12,high=6,swaps=6,preserve_finishers=True),
    'tempo':dict(low=14,high=4,swaps=8),
}


def roles(card):
    result={key:int(bool(card[key])) for key in ['creature','interaction','draw','finisher']}
    result.update(wipe=int(bool(card.get('wipe'))),low=int(curve_value(card)<=2),high=int(curve_value(card)>=6))
    packages=package_roles(card)
    for package,values in packages.items():
        for key,value in values.items():
            if value:result[package+':'+key]=1
    return result


def revise(catalog,deck,spec,variant='balanced',*,evaluate=True,_rules=None):
    rules=(_rules or DeckRules(catalog,spec)).ensure_scope(catalog,spec)
    if not deck['buildable']:return dict(deck)
    options=VARIANTS[variant];cards=catalog.cards
    if spec.mode=='commander' and spec.varied_play and variant=='balanced':
        options=dict(options,low=14,finisher_floor=5,wipe_floor=1)
    selected=list(deck['spells']);commander=deck.get('commander');power=rules.power
    prefix=([commander] if commander else [])+deck['lands']
    candidates=[name for name in deck['drafted'] if name not in prefix and cards[name]['kind']!='land'
                and spell_fits_deck(cards[name],deck['identity'],spec.mode)
                and rules.allowed(name)]
    if any(snow_cost(cards[n]) for n in candidates):
        available=snow_sources(cards,deck['lands'])
        candidates=[n for n in candidates if snow_cost(cards[n])<=available or n in selected]
    combat=combat_values(candidates,cards,spec,deck['identity'])
    def priority(name):
        return draft_score(cards[name],spec)+combat.get(name,0)
    # Keep both curve flags immutable during swaps. A commander-specific
    # attachment plan adds its flag to a private copy below.
    cache=rules.role_cache
    vectors={}
    for name in candidates:
        vector=cache.get(name)
        if vector is None:
            if len(cache)>=rules.MAX_ROLES:cache.clear()
            vector=roles(cards[name])
            vector['early']=int(early_play(cards[name]))
            cache[name]=vector
        vectors[name]=vector
    plan=attachment_plan(cards[commander]) if commander and spec.mode=='commander' and spec.varied_play else None
    if plan:
        vectors={n:dict(v,attachment=int(attachment_piece(cards[n],plan))) for n,v in vectors.items()}
    counts=Counter()
    for name in selected:counts.update(vectors[name])
    # Never trade away baseline supply below these floors. Package components
    # also count the always-available commander, as the existing design audit does.
    targets=dict(creature=12,interaction=6,draw=4,finisher=options.get('finisher_floor',2),
                 wipe=options.get('wipe_floor',0))
    if plan:targets["attachment"]=MIN_ATTACHMENTS
    floors={key:min(counts[key],target) for key,target in targets.items()}
    package_counts=Counter(counts)
    commander_roles=roles(cards[commander]) if commander else {}
    if commander:package_counts.update(commander_roles)
    for package,keys in [('sacrifice',['fodder','outlet','reward']),('reanimator',['entry','return_','target'])]:
        if all(package_counts[package+':'+key]>0 for key in keys):
            for key in keys:floors[package+':'+key]=max(0,1-commander_roles.get(package+':'+key,0))
    gc=sum(is_gc(cards[name]) for name in prefix+selected)
    check_pair=mill_pair_enabled(spec)
    changes=[]
    def exchange(incoming,outgoing):
        nonlocal gc
        if check_pair and ((outgoing in MILL_PAIR and MILL_PAIR[outgoing] in selected) or
                           (incoming in MILL_PAIR and MILL_PAIR[incoming] not in selected)):
            return False
        if options.get('preserve_finishers') and cards[outgoing]['finisher']:return False
        add=vectors[incoming];remove=vectors[outgoing]
        if draft_score(cards[incoming],spec)<draft_score(cards[outgoing],spec)-.75:return False
        if any(counts[key]-remove.get(key,0)+add.get(key,0)<floor for key,floor in floors.items()):return False
        delta=int(is_gc(cards[incoming]))-int(is_gc(cards[outgoing]))
        if power and power['deck_gc'] is not None and gc+delta>power['deck_gc']:return False
        selected[selected.index(outgoing)]=incoming;counts.subtract(remove);counts.update(add);gc+=delta
        changes.append(dict(remove=outgoing,add=incoming));return True
    def adjust(early_only=False):
        low_key='early' if early_only else 'low'
        for _ in range(options['swaps']-len(changes)):
            low_need=counts[low_key]<min(options['low'],len(selected))
            high_need=not early_only and counts['high']>options['high']
            if not (low_need or high_need):break
            swapped=False
            for goal in (['low'] if low_need else [])+(['high'] if high_need else []):
                incoming=sorted((name for name in candidates if name not in selected and (vectors[name][low_key] if goal=='low' else not vectors[name]['high'])),
                                key=lambda name:(-priority(name),curve_value(cards[name]),name))
                outgoing=sorted((name for name in selected if not vectors[name][low_key] and (True if goal=='low' else vectors[name]['high'])),
                                key=lambda name:(not vectors[name]['high'],priority(name),-curve_value(cards[name]),name))
                for add in incoming:
                    if any(exchange(add,remove) for remove in outgoing):swapped=True;break
                if swapped:break
            if not swapped:break
    adjust()
    # Keep the original high-end trimming and share one swap budget. A
    # second pass fills false early slots without losing answers or closers.
    if variant=='balanced' and len(changes)<options['swaps']:
        slots=min(options['low'],len(selected))
        if counts['early']<min(slots,counts['low']):
            for key in ('finisher','interaction','wipe'):
                floors[key]=counts[key]
            adjust(early_only=True)
    selected.sort(key=lambda name:(-draft_score(cards[name],spec),curve_value(cards[name]),name))
    result=dict(deck,spells=selected)
    result['deck_policy']=variant;result['deck_policy_changes']=changes
    result['research_changes']=changes
    assert len(selected)==len(deck['spells']) and set(selected)<=set(deck['drafted'])
    if evaluate:
        target=60 if spec.mode=='commander' else 40
        result['ready']=opening_test(catalog,selected,deck['lands'],deck['identity'],target-int(bool(commander)),random.Random(0),hands=0,commander=commander,starting_life=40 if spec.mode=='commander' else 20)
        result['basics']=result['ready']['basics'];result['design']=deck_design_report(catalog,result)
        result['bracket']=deck_report(catalog,result,spec,_rules=rules)
        assert len(selected)+len(result['lands'])+sum(result['basics'].values())+int(bool(commander))==target
        assert not result['bracket'] or not result['bracket']['violations']
    return result
