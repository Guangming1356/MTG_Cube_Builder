"""Draft/deck construction and opening-hand readiness, never a game-win proxy."""
import math
import random
import re
from collections import Counter
from datetime import date
from functools import lru_cache
from .attachment_support import MIN_ATTACHMENTS, attachment_plan, support_count
from .combat import needs_wearer,pressure,combat_values
from .config import GUILDS
from .brackets import DeckRules, card_reasons, deck_report
from .commander_rules import automatic as automatic_commander,messages as commander_messages
from .mana import affordable,_affordable_masks,land_fixing_colors,land_source_mask,readiness_assumptions,MODEL_VERSION,snow_cost,snow_sources
from .casting_costs import curve_value,early_play,mana_cost as casting_mana_cost,VERSION as CASTING_VERSION
from .draft_strength import draft_score,report as draft_strength_report,mill_pair_enabled,mill_pair_bonus,MILL_PAIR

READINESS_STREAM='readiness-fork-1'
OPENING_SAMPLER='ordered-prefix-11-v1'


@lru_cache(maxsize=16384)
def _classic_cost_colors_fit(cost,colors):
    """Check only colored casting requirements, allowing hybrid and life payments.

    Generic, snow and colorless sources are checked separately by readiness;
    this predicate does not claim the draft actually supplies those sources.
    """
    from .mana import MANA_BITS,_payment_plans
    # Snow and explicitly colorless mana are not additional *color* choices.
    normalized=cost.replace('{C}','{1}').replace('{S}','{1}')
    plans=_payment_plans(normalized)
    if not plans:return None
    mask=sum(MANA_BITS[c] for c in colors if c in 'WUBRG')
    # One flexible source per possible payment is enough to test which colors
    # the symbols require; actual mana-source availability is tested later.
    return _affordable_masks(normalized,tuple([mask or MANA_BITS['C']]*256),life_budget=19)


@lru_cache(maxsize=2048)
def _identity_fits(color,identity):
    return color=='C' or set(color)<=set(identity)


def spell_fits_deck(card,identity,mode):
    """Commander uses color identity; traditional decks use casting colors."""
    if mode=='commander':return _identity_fits(card['identity'],identity)
    cost=casting_mana_cost(card)
    fits=_classic_cost_colors_fit(cost,identity) if cost else None
    # Cards without a conventional cost or with unknown symbols keep the
    # previous conservative identity behavior rather than being guessed.
    return fits if fits is not None else card['identity']=='C' or set(card['identity'])<=set(identity)


def _readiness_rng(rng,seat):
    """Derive a per-seat generator without advancing the caller's draft RNG."""
    child=random.Random(0);child.setstate(rng.getstate())
    child.seed(f'{READINESS_STREAM}:{seat}:{child.getrandbits(128)}')
    return child

def opening_test(catalog,spells,land_names,identity,deck_size,rng,hands=40,*,commander=None,starting_life=40):
    if type(hands) is not int or hands<0:raise ValueError('起手抽样次数必须为非负整数')
    pips=Counter()
    for n in spells:
        for p in re.findall(r"\{([WUBRG])\}",casting_mana_cost(catalog.cards[n])):pips[p]+=1
    colors=list(identity) if identity!="C" else ["C"]
    missing=deck_size-len(spells)-len(land_names)
    basics=[];allocated=Counter()
    for _ in range(max(0,missing)):
        color=max(colors,key=lambda c:(pips[c]+1)/(allocated[c]+1))
        allocated[color]+=1;basics.append({"kind":"land","fixing":[color],"name":"基本地 "+color})
    if commander:
        from .mana import commander_basic_sources
        repaired=commander_basic_sources(catalog,spells,land_names,allocated,commander)
        if repaired!=dict(allocated):
            allocated=repaired
            basics=[{'kind':'land','fixing':[color],'name':'基本地 '+color} for color,n in allocated.items() for _ in range(n)]
    deck=[catalog.cards[n] for n in spells+land_names]+basics
    # Payment-only copies keep the catalog's printed cost and mana value intact.
    deck=[dict(c,mana_cost=casting_mana_cost(c)) if c.get('casting_requirements') else c for c in deck]
    if hands and len(deck)<11:raise ValueError('起手与前四回合抽牌测试至少需要 11 张牌')
    land_masks={card['name']:land_source_mask(card) for card in deck if card['kind']=='land'}
    ready=Counter();landcounts=[];life_budget=max(0,starting_life-1)
    for _ in range(hands):
        # An ordered sample of eleven has the same distribution as the first
        # eleven cards of a full shuffle; the unseen tail is never inspected.
        sample=rng.sample(deck,11);hand=sample[:7];landcounts.append(sum(c["kind"]=="land" for c in hand))
        sources=[land_masks[c['name']] for c in hand if c['kind']=='land' and land_masks[c['name']]]
        costs=[c['mana_cost'] for c in hand if c['kind']!='land']
        for turn in range(1,5):
            drawn=sample[6+turn]
            if drawn['kind']=='land':
                if land_masks[drawn['name']]:sources.append(land_masks[drawn['name']])
            else:costs.append(drawn['mana_cost'])
            # Test feasible choices among every land seen, while respecting one
            # land drop per turn. The first lands in a shuffled hand need not be
            # the lands a player would actually choose to play.
            if any(_affordable_masks(cost,sources,max_sources=turn,life_budget=life_budget) for cost in costs):
                # The cards and usable sources seen only grow, and the land-drop
                # limit increases, so affordability persists in this model.
                for later in range(turn,5):ready[later]+=1
                break
    return dict(ready_by_turn={str(t):round(ready[t]/hands,3) for t in range(1,5)} if hands else {},
                opening_2_to_4_lands=round(sum(2<=x<=4 for x in landcounts)/hands,3) if hands else None,
                basics=dict(allocated),model_version=MODEL_VERSION,starting_life=starting_life,assumptions=readiness_assumptions(starting_life),
                sampling_version=OPENING_SAMPLER,hands=hands,cards_per_hand=11,casting_version=CASTING_VERSION)

def deal(catalog,rows,spec,rng):
    count=spec.players*spec.rounds
    if count*spec.pack_size>len(rows):raise ValueError("Cube 张数不足以按当前规则开包")
    if not spec.discard_after_pass or spec.pack_collation=='random':
        cards=list(rows);rng.shuffle(cards)
        return [cards[i*spec.pack_size:(i+1)*spec.pack_size] for i in range(count)]
    commanders=[r for r in rows if r["role"]=="Commander"]
    lands=[r for r in rows if r["role"]=="Land"]
    mains=[r for r in rows if r["role"]=="Main"]
    rng.shuffle(commanders);rng.shuffle(lands);rng.shuffle(mains)
    cslot=3 if spec.mode=="commander" else 0
    if len(commanders)<count*cslot or len(lands)<count:raise ValueError("当前牌表的指挥官/地槽位不足以生成均匀包")
    big=[r for r in mains if catalog.cards[r["name"]]["mv"]>=6]
    if len(big)<count:raise ValueError("6费以上咒语不足，不能保证每包一张")
    big=big[:count];big_names={r["name"] for r in big};mains=[r for r in mains if r["name"] not in big_names]
    rest=spec.pack_size-cslot-2
    if rest<0 or len(mains)<count*rest:raise ValueError("主牌槽位不足")
    packs=[]
    for i in range(count):
        pack=commanders[i*cslot:(i+1)*cslot]+[lands[i],big[i]]+mains[i*rest:(i+1)*rest]
        rng.shuffle(pack);packs.append(pack)
    return packs

class PickScores:
    """Share card facts across tables in one batch, never picks or RNG state."""
    # Leave room in the 2 MiB workspace reserve for check results and roles.
    MAX_SCORES=7168
    def __init__(self,catalog,spec):
        self.catalog=catalog
        self.settings=spec.to_dict()
        self.by_guild={g:{} for g in GUILDS}
        self.rules=DeckRules(catalog,spec)

    def for_table(self,catalog,spec):
        if catalog is not self.catalog or self.settings!=spec.to_dict():
            raise ValueError('增量轮抓工作区不能跨卡池或构筑参数复用')
        # Equal settings may arrive in a new request object. Never hand
        # that request rules bound to the old object or yesterday's releases.
        if self.rules.spec is not spec or self.rules.day!=date.today():
            self.rules=DeckRules(catalog,spec)
        return self.by_guild


def draft_pod(catalog,rows,spec,rng,preferred_guilds=None,readiness_hands=40,_packs=None,_scores=None):
    """A single table: decks, pools and packs are never mixed across tables."""
    packs=deal(catalog,rows,spec,rng) if _packs is None else _packs
    opened=[[r["name"] for r in p] for p in packs]
    pools=[[] for _ in range(spec.players)]
    preferred=list(preferred_guilds) if preferred_guilds is not None else [rng.choice(GUILDS) for _ in pools]
    if len(preferred)!=spec.players or any(g not in GUILDS for g in preferred):raise ValueError('轮抓偏好色组必须与玩家数相同且均为有效双色')
    bucket_counts=[Counter() for _ in pools];land_counts=[0 for _ in pools];have_commanders=[False for _ in pools]
    # Spend a small premium on the first playable mass answer in variety
    # drafts. After three, leave some for other seats. This stays a soft
    # preference because many answers are also creatures or modal spells.
    variety=spec.mode=='commander' and spec.varied_play
    wipe_counts=[0 for _ in pools]
    gear_counts=[0 for _ in pools]
    themes_by_seat=[set(spec.pair_themes.get(g,[])) for g in preferred]
    gear_limits=[3 if 'equipment' in themes else 2 for themes in themes_by_seat]
    pair_picks=[set() for _ in pools] if mill_pair_enabled(spec) else None
    # A player can evaluate the same card several times in a pack. Cache only
    # the part independent of earlier picks. Commander, pair, land and curve
    # bonuses must still be recalculated after each individual pick.
    static=_scores.for_table(catalog,spec) if _scores is not None else {g:{} for g in preferred}
    rules=_scores.rules if _scores is not None else DeckRules(catalog,spec)
    for rd in range(spec.rounds):
        current=packs[rd*spec.players:(rd+1)*spec.players]
        steps=spec.players if spec.discard_after_pass else math.ceil(spec.pack_size/spec.pick_count)
        for step in range(steps):
            for seat in range(spec.players):
                index=(seat+step*(1 if rd%2==0 else -1))%spec.players;pack=current[index]
                for _ in range(spec.pick_count):
                    if not pack:break
                    g=preferred[seat];pool=pools[seat]
                    have_cmd=have_commanders[seat]
                    wipe_bias=0.
                    if variety:
                        if not wipe_counts[seat]:wipe_bias=.40
                        elif wipe_counts[seat]>=3:wipe_bias=-.35
                    gear_limit=gear_limits[seat]
                    memo=static[g]
                    def grade(r):
                        name=r['name']
                        base=memo.get(name)
                        if base is None:
                            c=catalog.cards[name]
                            if c['kind']=='land':
                                fixing=land_fixing_colors(c)
                                if spec.mode=='classic' and spec.legality_format=='vintage' and 'C' in fixing and not fixing.intersection(g):
                                    score=2.0+.45*draft_score(c,spec)
                                else:score=3.0+.4*len(fixing & set(g))
                                if spec.mode=='commander':
                                    if not _identity_fits(c['identity'],g):score=-4.
                                    elif fixing.issuperset(g):score=4.9
                                base=(score,None,0,0,False)
                            else:
                                fits=spell_fits_deck(c,g,spec.mode)
                                signal=.18*len(themes_by_seat[seat] & set(c['enablers']+c['payoffs']))
                                cmd=1.8 if spec.mode=='commander' and automatic_commander(c,spec) and c['identity']==g else 0
                                # Ordinary free basics do not pay snow costs.
                                penalty=2.0 if snow_cost(c) else 0.
                                gear=variety and fits and needs_wearer(c)
                                if variety and fits and 'combat' in themes_by_seat[seat]:
                                    signal+=pressure(c)*.85
                                base=(draft_score(c,spec)+signal-penalty,c['bucket'],cmd,1.4 if fits else -2.5,gear)
                            memo[name]=base
                        score,bucket,cmd,fit,gear=base
                        if gear and gear_counts[seat]>=gear_limit:
                            score-=.55
                        if bucket is None:return score-.4*land_counts[seat]
                        pair=mill_pair_bonus(name,pair_picks[seat],drafting=True) if pair_picks is not None else 0.
                        if wipe_bias and fit>0 and catalog.cards[name].get('wipe'):
                            score+=wipe_bias
                        return score+(0 if have_cmd else cmd)+pair+fit-.1*bucket_counts[seat][bucket]
                    card=max(pack,key=grade);pack.remove(card);pool.append(card)
                    if pair_picks is not None and card['name'] in MILL_PAIR:pair_picks[seat].add(card['name'])
                    selected=catalog.cards[card['name']];bucket_counts[seat][selected['bucket']]+=1
                    # A piece that provides its own body does not compete for
                    # another creature. Recheck the premium after each pick.
                    if memo[card['name']][4]:
                        gear_counts[seat]+=1
                    if variety and selected.get('wipe') and selected['kind']!='land' and spell_fits_deck(selected,g,spec.mode):
                        wipe_counts[seat]+=1
                    land_counts[seat]+=card['role']=='Land'
                    have_commanders[seat]|=bool(automatic_commander(selected,spec) and selected['identity']==g)
        if _scores is None or sum(map(len,static.values()))>PickScores.MAX_SCORES:
            for memo in static.values():memo.clear()
    decks=[build_deck(catalog,[r['name'] for r in pool],spec,rng,preferred[seat],seat,
                      readiness_hands=readiness_hands,_rules=rules) for seat,pool in enumerate(pools)]
    return dict(decks=decks,packs=opened,deck_policy=spec.deck_policy)

def _varied_commander(cards,choices,best):
    """Choose among comparable builds in the same colors, in draft order."""
    score,_,identity,spells=best
    nearby=[row for row in choices if row[2]==identity and len(row[3])==len(spells)
            and row[0][0]>=score[0]-.60 and row[0][1]>=score[1]-.55]
    if len(nearby)<2:return best
    # In a pool with equipment specialists, widening the quality window
    # can displace a proven generalist even if the specialist is later
    # filtered out. Compare the whole pool at the tighter thresholds.
    specialist=any(attachment_plan(row[1]) for row in nearby)
    if specialist:
        best_plan=attachment_plan(best[1])
        if not best_plan or support_count(cards,spells,best_plan)>=MIN_ATTACHMENTS:
            nearby=[row for row in nearby
                    if row[0][1]>=score[1]-.35 and row[0][0]>=score[0]-.25]
        # A tutor or another payoff does not supply equipment. If the best
        # build is unsupported, consider other similarly rated, supported
        # leaders before falling back to that legal deck.
        supported=[row for row in nearby if not (plan:=attachment_plan(row[1]))
                   or support_count(cards,row[3],plan)>=MIN_ATTACHMENTS]
        if not supported:return best
        nearby=supported
    def fit(row):
        total,commander,_,selected=row
        # Only credit complementary roles on other spells making the actual cut.
        wants=set(commander.get('payoffs',()))-{'draw','control'}
        supplies=set(commander.get('enablers',()))-{'draw','control'}
        matches=0
        for n in selected:
            other=cards[n]
            if (not wants.isdisjoint(other.get('enablers',())) or
                    not supplies.isdisjoint(other.get('payoffs',()))):
                matches+=1
                if matches==8:break
        early=row is nearby[0]
        bonus=(.34 if matches>=3 and not specialist else .20) if early else 0.
        return total[0]+.045*matches+.06*(curve_value(commander)<=3)+.2*total[1]+bonus
    # The first picked eligible commander gets a modest preference. No extra RNG
    # consumption: a replay depends on the picked pool and pick order alone.
    return max(nearby,key=fit)


def build_deck(catalog,names,spec,rng,guild,seat=0,*,readiness_hands=40,_rules=None):
    """Build from the actual picked pool; basics are free and commander counts in 60."""
    if guild not in GUILDS:raise ValueError('无效的轮抓偏好色组')
    if not isinstance(names,(list,tuple)):names=list(names)
    unknown=[name for name in names if name not in catalog.cards]
    if unknown:raise ValueError('抓牌池含未知牌名：'+', '.join(unknown))
    g=guild;rules=(_rules or DeckRules(catalog,spec)).ensure_scope(catalog,spec)
    legal_commands=[catalog.cards[n] for n in names if catalog.cards[n]['commander'] and catalog.cards[n]['identity']!='C'] if spec.mode=='commander' else []
    commands=[c for c in legal_commands if automatic_commander(c,spec)] if spec.mode=='commander' else [None]
    if spec.mode=='commander':commands=[c for c in commands if rules.allowed(c['name'])]
    power=rules.power
    if power:commands=[c for c in commands if c['quality']<=power['commander_ceiling']]
    target=60 if spec.mode=="commander" else 40
    # Sort each possible spell only once. Filtering a sorted sequence by
    # identity preserves order. GC budgets still depend on the commander.
    cards=catalog.cards
    playable=[name for name in names if cards[name]['kind']!='land']
    if spec.mode=='classic':
        playable=[n for n in playable if spell_fits_deck(cards[n],g,spec.mode)]
    values={n:draft_score(cards[n],spec) for n in playable}
    costs={n:curve_value(cards[n]) for n in playable}
    if mill_pair_enabled(spec):
        owned=set(playable)
        playable.sort(key=lambda n:(-values[n]-mill_pair_bonus(n,owned,drafting=False),costs[n],n))
    else:
        playable.sort(key=lambda n:(-values[n],costs[n],n))
    snow={n:cost for n in playable if (cost:=snow_cost(cards[n]))}
    supply={}
    if snow:
        for identity in {cmd['identity'] if cmd else g for cmd in commands}:
            # Select spells conservatively. An actual land check below handles
            # caps and color restrictions on lands in the finished deck.
            pool_lands=[n for n in names if cards[n]['kind']=='land' and rules.allowed(n)
                        and (spec.mode=='classic' or _identity_fits(cards[n]['identity'],identity))
                        and land_fixing_colors(cards[n]).intersection(identity)]
            supply[identity]=snow_sources(cards,pool_lands)
    by_identity={}
    bonuses={}
    best=None
    choices=[] if spec.mode=='commander' and spec.varied_play else None
    for commander in commands:
        identity=commander['identity'] if commander else g
        if commander and commander['name'] in snow and snow[commander['name']]>supply[identity]:
            continue
        if commander:
            if identity not in by_identity:
                by_identity[identity]=[n for n in playable if _identity_fits(cards[n]['identity'],identity)
                                       and (not snow or snow.get(n,0)<=supply[identity])]
                pool=by_identity[identity]
                bonus=bonuses[identity]=combat_values(pool,cards,spec,identity)
                if bonus:
                    pool.sort(key=lambda n:(-values[n]-bonus.get(n,0),costs[n],n))
            spells=rules.select([commander['name']],(n for n in by_identity[identity] if n!=commander['name']))
        else:
            spells=rules.select([],playable if not snow else
                                (n for n in playable if snow.get(n,0)<=supply[identity]))
        # Free basic lands are unlimited. Land count is a deck-building decision,
        # not a requirement that 37 drafted spells must be available.
        sample=spells[:38 if target==60 else 23]
        avg=sum(costs[n] for n in sample)/max(1,len(sample))
        cheap_ramp=sum(cards[n]["ramp"] and costs[n]<=3 for n in sample)
        land_target=max(22,min(28,round(23+(avg-2.5)*2-min(cheap_ramp,6)*.25))) if target==60 else 17
        needed=min(len(spells),target-land_target-int(bool(commander)))
        commander_quality=commander['quality'] if commander else 0
        # Compare the same utility that selected the spells. A lower raw
        # score for a supported combat card must not silently force a pivot.
        score_total=sum(values[n] for n in spells[:needed])+commander_quality
        if bonus:=bonuses.get(identity):
            score_total+=sum(bonus.get(n,0) for n in spells[:needed])
        score=(round(score_total,6),commander_quality)
        if choices is None and best and score<=best[0]:continue
        candidate=(score,commander,identity,spells[:needed])
        if not best or score>best[0]:best=candidate
        if choices is not None:choices.append(candidate)
    if choices:
        best=_varied_commander(cards,choices,best)
    if best is None:
        return dict(seat=seat,guild=g,buildable=False,deck_policy=spec.deck_policy,deck_policy_changes=[],
            construction_warning='抓到的指挥官需要专门施放配合，当前未允许自动选择' if legal_commands and not any(automatic_commander(c,spec) for c in legal_commands) else '抓牌池没有可按当前设置使用的指挥官',
            drafted=list(names))
    _,commander,identity,spells=best
    land_target=target-len(spells)-int(bool(commander))
    lands=[n for n in names if catalog.cards[n]["kind"]=="land"
           and (spec.mode!='commander' or catalog.cards[n]["identity"]=="C" or set(catalog.cards[n]["identity"])<=set(identity))
           and land_fixing_colors(catalog.cards[n]) & set(identity)]
    if snow:
        lands.sort(key=lambda name:not snow_sources(cards,[name]))
    lands=rules.select(([commander['name']] if commander else [])+spells,lands)[:land_target]
    if spec.mode=='classic':
        # Utility lands that only produce colorless mana are legal in a normal
        # draft, but reserve most of the mana base for colored sources. Restricted
        # mana (e.g. artifact-only) is not treated as generally available.
        utility=[n for n in names if catalog.cards[n]['kind']=='land'
            and n not in lands and catalog.cards[n]['identity']=='C'
            and 'C' in land_fixing_colors(catalog.cards[n])
            and 'spend this mana only' not in catalog.cards[n].get('text','').lower()
            and draft_score(catalog.cards[n],spec)>=2.7]
        utility.sort(key=lambda n:(-draft_score(catalog.cards[n],spec),n))
        lands+=rules.select(spells+lands,utility)[:min(2,max(0,land_target-len(lands)))]
    if snow:
        available=snow_sources(cards,lands)
        if commander and snow.get(commander['name'],0)>available:
            return dict(seat=seat,guild=g,buildable=False,deck_policy=spec.deck_policy,deck_policy_changes=[],
                        construction_warning='选入的地无法支付指挥官的雪境费用',drafted=list(names))
        spells=[n for n in spells if snow.get(n,0)<=available]
        land_target=target-len(spells)-int(bool(commander))
    deck=dict(seat=seat,guild=g,identity=identity,buildable=True,
        commander=commander and commander["name"],spells=spells,lands=lands,
        land_count=land_target,spell_count=len(spells),deck_policy=spec.deck_policy,deck_policy_changes=[],
        construction_warning="可用非地牌偏少，补地后合法但可能很弱" if land_target/target>.48 else None,
        drafted=list(names))
    if spec.deck_policy=='balanced':
        from .deck_building import revise
        deck=revise(catalog,deck,spec,'balanced',evaluate=False,_rules=rules)
        deck.pop('research_changes',None)
    # Evaluate only the final spells. Commander stays outside opening hands.
    # Readiness is an observation, not part of dealing the next table. Its
    # sample count and the selected policy must never consume the draft RNG.
    ready_rng=_readiness_rng(rng,seat) if readiness_hands else rng
    ready=opening_test(catalog,deck['spells'],lands,identity,target-int(bool(commander)),ready_rng,hands=readiness_hands,commander=deck['commander'],starting_life=40 if spec.mode=='commander' else 20)
    ready['stream_version']=READINESS_STREAM
    deck.update(ready=ready,basics=ready['basics'])
    if commander and commander.get('commander_setup'):deck['commander_setup_notes']=commander_messages(commander)
    from .design import deck_design_report
    deck['design']=deck_design_report(catalog,deck)
    deck['bracket']=deck_report(catalog,deck,spec,_rules=rules)
    return deck

def stress_test(catalog,rows,spec,trials=100,progress=lambda x:None):
    if not 5<=trials<=500:raise ValueError("压力测试次数需在 5–500 之间")
    from .engine import audit
    report=audit(catalog,rows,spec)
    if report['hard_errors']:raise ValueError('牌表存在合法性、槽位或数量错误；请先审计并修复，再测试轮抓')
    rng=random.Random(spec.seed);examples=[];sizes=Counter();first_packs=None
    groups={g:dict(decks=0,buildable=0,ready=Counter()) for g in GUILDS}
    total_decks=valid_count=bracket_violations=max_deck_gc=incomplete_packages=0
    external_count=external_removal=external_classified=external_interactions=0
    commander_counts=Counter()
    attachments={}
    checked_roles=no_wipe=no_finisher=early_total=early_excluded=0
    early_tags={}
    two_color=fixed=0
    combat_counts={}
    combat_tags={}
    mill_pair=None
    if mill_pair_enabled(spec) and MILL_PAIR.keys() <= {r['name'] for r in rows}:
        mill_pair=dict(drafted_together=0,played_together=0,played_single=0)
    scores=PickScores(catalog,spec)
    for trial in range(trials):
        pod=draft_pod(catalog,rows,spec,rng,_scores=scores)
        if first_packs is None:first_packs=pod["packs"]
        for deck in pod["decks"]:
            sizes[len(deck['drafted'])]+=1;total_decks+=1
            group=groups[deck['guild']];group['decks']+=1
            if not deck['buildable']:continue
            valid_count+=1;group['buildable']+=1
            if deck.get('commander'):
                commander_counts[deck['commander']]+=1
            # Summary-only records have no spell list. Do not count missing
            # evidence as a deck with zero wipes or finishers.
            if 'spells' in deck:
                checked_roles+=1
                if spec.mode=='commander' and len(deck.get('identity',''))==2 and 'lands' in deck:
                    two_color+=1
                    fixed+=any(land_fixing_colors(catalog.cards[n]).issuperset(deck['identity'])
                               for n in deck['lands'])
                selected=[catalog.cards[n] for n in deck['spells']]
                for name,card in zip(deck['spells'],selected):
                    if name not in early_tags:
                        playable=early_play(card)
                        early_tags[name]=(playable,not playable and curve_value(card)<=2)
                    playable,excluded=early_tags[name]
                    early_total+=playable
                    early_excluded+=excluded
                if spec.mode=='commander' and deck.get('identity'):
                    # Group by the actual build, not the bot's initial preference.
                    # Count spells only, as the commander is always available.
                    lane=combat_counts.setdefault(deck['identity'],Counter())
                    gear=bodies=threats=0
                    for card in selected:
                        name=card['name']
                        if name not in combat_tags:
                            combat_tags[name]=(needs_wearer(card),bool(card.get('creature')),bool(pressure(card)))
                        equipment,creature,threat=combat_tags[name]
                        gear+=equipment
                        bodies+=creature
                        threats+=threat
                    lane.update(decks=1,gear=gear,creatures=bodies,pressure=threats,heavy=gear>=5)
                if deck.get('commander'):
                    commander=catalog.cards[deck['commander']]
                    if plan:=attachment_plan(commander):
                        count=support_count(catalog.cards,deck['spells'],plan)
                        entry=attachments.setdefault(deck['commander'],dict(plan=plan,decks=0,low=0,total=0))
                        entry['decks']+=1
                        entry['low']+=count<MIN_ATTACHMENTS
                        entry['total']+=count
                    selected.append(commander)
                no_wipe+=not any(card.get('wipe') for card in selected)
                no_finisher+=not any(card.get('finisher') for card in selected)
            if mill_pair is not None:
                included=sum(n in deck['spells'] for n in MILL_PAIR)
                mill_pair['drafted_together']+=all(n in deck['drafted'] for n in MILL_PAIR)
                mill_pair['played_together']+=included==2
                mill_pair['played_single']+=included==1
            for turn in range(1,5):group['ready'][str(turn)]+=deck['ready']['ready_by_turn'][str(turn)]
            bracket=deck['bracket'];bracket_violations+=bool(bracket and bracket['violations'])
            if bracket:max_deck_gc=max(max_deck_gc,len(bracket['game_changers']))
            incomplete_packages+=bool(deck['design']['incomplete_packages'])
            ext=deck['design'].get('external_evaluation')
            if ext:
                external_count+=1;external_removal+=ext['removal_power']
                external_classified+=ext['classified'];external_interactions+=ext['interactions']
            if len(examples)<spec.players:examples.append({k:v for k,v in deck.items() if k not in {'ready','buildable'}})
        if trial%20==0:progress(f"完成 {trial+1}/{trials} 桌轮抓")
    group_summary={}
    for g in GUILDS:
        group=groups[g]
        group_summary[g]=dict(decks=group['decks'],buildable_rate=round(group['buildable']/max(1,group['decks']),3),
            ready_by_turn={str(t):round(group['ready'][str(t)]/max(1,group['buildable']),3) for t in range(1,5)})
    return dict(trials=trials,players=spec.players,deck_policy=spec.deck_policy,drafted_pool_sizes=dict(sizes),
                bracket_check=dict(target=spec.bracket,decks_checked=valid_count if spec.bracket else 0,
                    violations=bracket_violations,max_deck_game_changers=max_deck_gc,
                    certified=False),
                cards_opened=spec.players*spec.rounds*spec.pack_size,
                cards_discarded_per_pack=max(0,spec.pack_size-spec.players*spec.pick_count) if spec.discard_after_pass else 0,
                buildable_rate=round(valid_count/max(1,total_decks),3),guilds=group_summary,
                examples=examples,packs=first_packs,seed=spec.seed,draft_strength=draft_strength_report(rows,spec),
                mana_model=dict(version=MODEL_VERSION,starting_life=40 if spec.mode=='commander' else 20,assumptions=readiness_assumptions(40 if spec.mode=='commander' else 20),
                    stream_version=READINESS_STREAM,sampling_version=OPENING_SAMPLER,hands_per_deck=40,cards_per_hand=11,casting_version=CASTING_VERSION),
                commander_usage=dict(distinct=len(commander_counts),decks=sum(commander_counts.values()),
                    most_used=[dict(name=name,decks=number) for name,number in commander_counts.most_common(5)]) if commander_counts else None,
                attachment_support=[dict(name=n,**data) for n,data in sorted(attachments.items())],
                combat_mix={g:dict(decks=d['decks'],heavy=d['heavy'],**{
                    k:round(d[k]/d['decks'],2) for k in ('gear','creatures','pressure')})
                    for g,d in sorted(combat_counts.items())} or None,
                fixing_coverage=dict(two_color=two_color,both_colors=fixed) if two_color else None,
                early_curve=dict(decks=checked_roles,total=early_total,excluded=early_excluded) if checked_roles else None,
                role_gaps=dict(decks=checked_roles,no_wipe=no_wipe,no_finisher=no_finisher),
                mill_pair=mill_pair,component_check=dict(decks=valid_count,decks_with_incomplete_packages=incomplete_packages,
                    note='实际入组牌的组件提示，不等于死牌率。'),
                external_evaluation=dict(source='mtg-draft',decks=external_count,
                    mean_removal_power=round(external_removal/external_count,3) if external_count else None,
                    classified=external_classified,interactions=external_interactions,
                    limitation='仅评估可识别的指向性去除；未识别互动不代表无效，不是胜率。'),
                limitation="只测试轮抓组牌和起手法术力准备度；没有结算牌效、战斗、胜负或政治互动，不能解释为实战胜率。")
