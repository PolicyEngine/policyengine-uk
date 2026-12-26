from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    round_to_penny,
    valued_capital,
    valued_person_capital,
)


class housing_benefit_assessable_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit assessable capital"
    documentation = (
        "Housing Benefit capital counted from the configured capital sources. "
        "The formula values each household source, less the ISA balances it "
        "counts in their holders' own benunits, at market value less 10% where a sale would incur "
        "expenses and less any debt secured on it (reg. 47 of SI 2006/213, "
        "reg. 45 of SI 2006/214), and values each "
        "such ISA balance as it values that household source. "
        "The "
        "formula counts person-level sources, such as a Lifetime ISA and the cash and "
        "stocks and shares ISAs, only in the holder's own benunit and only for its "
        "claimant or partner (is_claimant_or_partner), and excludes dependants' "
        "capital. It subtracts the ISA balances from the household capital before "
        "allocating the remainder. The formula allocates the unidentified household "
        "remainder by claimant and partner counts; children and young persons add no "
        "weight. For savings credit alone, it uses the Pension Credit capital "
        "assessment. For a family on Universal Credit, Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support Allowance "
        "(housing_benefit_on_passporting_benefit), and for a pension-age family "
        "receiving a guarantee credit (the guarantee credit passport), it returns "
        "zero."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/25",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/7/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/26",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/27",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/24",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/25",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        p = parameters(period).gov.dwp.housing_benefit.means_test.capital
        household_capital = valued_capital(benunit, period, parameters, p)
        claimant_or_partner = person("is_claimant_or_partner", period)
        person_capital = valued_person_capital(
            benunit, period, parameters, p, claimant_or_partner
        )
        benunit_claimants_and_partners = add(
            benunit, period, ["is_claimant_or_partner"]
        )
        household_claimants_and_partners = benunit.max(
            person.household.sum(person("is_claimant_or_partner", period))
        )
        claimant_partner_divisor = max_(1, household_claimants_and_partners)
        household_capital_proxy = where(
            household_claimants_and_partners > 0,
            household_capital
            * benunit_claimants_and_partners
            / claimant_partner_divisor,
            0,
        )
        # SI 2006/214 reg 27(6) (NI: SR 2006/406 reg 25(6)): where the award of
        # Pension Credit is savings credit only, the Secretary of State's
        # calculation of capital is used, and the £16,000 limit applies to it.
        # The recalculation when capital rises above £16,000 during an
        # assessed income period (reg 27(7) and (8)) is not modelled. That
        # regulation is in the pension-age regulations, so it applies only
        # where they do.
        savings_credit_only = pension_age_regulations & benunit(
            "in_receipt_of_savings_credit_only", period
        )
        capital = where(
            savings_credit_only,
            exact_amount(benunit("pension_credit_assessable_capital", period)),
            household_capital_proxy + person_capital,
        )
        # Guarantee Credit passport: SI 2006/214 reg 26 (NI: SR 2006/406
        # reg 24) disregards the whole of the capital and income of a
        # claimant in receipt, or whose partner is in receipt, of a
        # guarantee credit. By reg 2(5), receipt includes awards withheld
        # solely under SPC Regs 2002 reg 13 (small amounts), which the
        # model does not withhold. Entitlement without a claim is not receipt.
        passported = pension_age_regulations & benunit(
            "in_receipt_of_guarantee_credit", period
        )
        # SI 2006/213 Sch 6 para 5 (NI: SR 2006/405 Sch 7 para 5) disregards
        # "the whole of his capital" where a claimant is on universal credit,
        # income support, an income-based jobseeker's allowance or an
        # income-related employment and support allowance (para 6: a
        # joint-claim partner on income-based JSA). With no capital the tariff
        # income is nil and the capital limit is met. See
        # housing_benefit_applicable_income for the age and benefit cap points.
        on_passporting_benefit = benunit(
            "housing_benefit_on_passporting_benefit", period
        )
        # The model rounds its own assessment to the nearest penny where HB permits it.
        # See reg. 80 and pension-age reg. 61(7) as made, renumbered to reg. 61(6)
        # when the substitution in SI 2007/2869 applies.
        return round_to_penny(
            where(passported | on_passporting_benefit, 0, max_(0, capital)),
            p.round_down,
        )

# Throwaway check, not for merging.
import collections

import numpy as np

from policyengine_uk import Simulation

HB = "housing_benefit_assessable_capital"
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def sims(situation):
    a, b = Simulation(situation=situation), Simulation(situation=situation)
    a.tax_benefit_system.update_variable(housing_benefit_assessable_capital)
    return a, b


def wrap(P, B, H, year):
    w = lambda g: {k: {a: (v if a == "members" else {year: v}) for a, v in d.items()} for k, d in g.items()}
    return {"people": w(P), "benunits": w(B), "households": w(H)}


def fam(savings, old_entry, son_entry, son=None, year=2026, pension=9500, country="ENGLAND", child=None, **home):
    P = {n: {"age": a, "private_pension_income": pension} for n, a in (("m", 80), ("f", 71))}
    P["s"] = {"age": 40, "employment_income": 30000, **(son or {})}
    old = ["m", "f"]
    if child is not None:
        P["c"] = {"age": 10, **child}; old.append("c")
    B = {"p": {"members": old}, "s": {"members": ["s"]}}
    if old_entry is not None: B["p"]["benunit_reported_capital"] = old_entry
    if son_entry is not None: B["s"]["benunit_reported_capital"] = son_entry
    H = {"h": {"members": list(P), "country": country, "tenure_type": "RENT_FROM_COUNCIL", "rent": 7200, "savings": savings, **home}}
    return wrap(P, B, H, year)


def show(label, s, year=2026):
    a, b = sims(s)
    f = lambda x, v: [round(float(z), 2) for z in x.calculate(v, year)]
    print(f"{label} | cap {f(a, HB)} -> {f(b, HB)} | HB {f(a, 'housing_benefit')[0]} -> {f(b, 'housing_benefit')[0]} | aa {f(b, 'housing_benefit_applicable_amount')[0]} inc {f(a, 'housing_benefit_applicable_income')[0]} GC {b.calculate('in_receipt_of_guarantee_credit', year)[0]}")


def test_households():
    lisa = {"lifetime_isa_balance": 12000}
    show("A issue", fam(20000, 20000, 0, pension=9000))
    show("A 16000", fam(16000, 16000, 0)); show("A 16000.01", fam(16000.01, 16000.01, 0))
    show("A 6000/24000", fam(30000, 6000, 24000))
    for s in (25000, 16000, 16000.01): show(f"B lisa parents {s}", fam(s, None, 9000, son=lisa))
    show("C shares 10000 full", fam(16500, None, 10000, directly_held_shares=10000))
    show("C shares 10000 at 9000", fam(16500, None, 9000, directly_held_shares=10000))
    show("C land in entry", fam(22000, None, 9500, owned_land=5000))
    show("C lisa left out", fam(20000, None, 10000, son=lisa))
    show("C lisa at balance", fam(25000, None, 40000, son={"lifetime_isa_balance": 40000}))
    show("C lisa at payout", fam(25000, None, 30000, son={"lifetime_isa_balance": 40000}))
    show("D son's land 10000, entry 0, parents 10500 (law 10500)", fam(10500, None, 0, owned_land=10000))
    show("D son's land 10000, entry 0, parents entry 10500 (law 10500)", fam(10500, 10500, 0, owned_land=10000))
    show("D son's second home 60000 debt 44000", fam(10500, None, 0, other_residential_property_value=60000, other_residential_property_secured_debt=44000))
    show("E child's savings 2000, parents 14500, son entry 0", fam(16500, None, 0, child={}))
    show("E same, parents' entry 14500", fam(16500, 14500, 0, child={}))
    show("E son only, no child in home", fam(16500, None, 0))
    show("F son's 9000 not in home's savings, parents 25000", fam(25000, None, 9000))
    show("F son's 9000 in home's savings", fam(34000, None, 9000))
    show("G son's cash ISA only in entry", fam(25000, None, 9000, son={"cash_isa_balance": 9000}))
    show("G parents' own LISA-free, son sSISA with corporate_wealth", fam(12000, None, 10000, son={"stocks_and_shares_isa_balance": 10000}, corporate_wealth=14000))
    for y, rate in ((2017, .75), (2018, .75), (2020, .8), (2021, .75), (2025, .75), (2027, .75)):
        for c in NATIONS[:: 3]:
            show(f"H {y} {c} lisa", fam(16000.01, None, 12000 * rate, son=lisa, year=y, country=c), y)
    a, b = sims(fam(16000, None, 9000, son=lisa))
    for y in (2027, 2028, 2030):
        print("I later", y, [round(float(v), 3) for v in b.calculate(HB, y)], b.calculate("savings", y), b.calculate("benunit_reported_capital", y), b.calculate("lifetime_isa_countable_capital", y))
    # both partners hold a Lifetime ISA; a dependant holds one too
    s = wrap(
        {"a": {"age": 30, "lifetime_isa_balance": 4000, "is_claimant_or_partner": True}, "b": {"age": 31, "lifetime_isa_balance": 8000, "is_claimant_or_partner": True}, "k": {"age": 18, "lifetime_isa_balance": 1000, "is_claimant_or_partner": False}, "t": {"age": 45, "is_claimant_or_partner": True}, "u": {"age": 28, "lifetime_isa_balance": 2000, "is_claimant_or_partner": True}},
        {"x": {"members": ["a", "b", "k"], "would_claim_uc": False, "benunit_reported_capital": 11000}, "y": {"members": ["t"], "would_claim_uc": False}, "z": {"members": ["u"], "would_claim_uc": False, "benunit_reported_capital": 1500}},
        {"h": {"members": ["a", "b", "k", "t", "u"], "savings": 7000}}, 2026)
    show("J couple with two LISAs + dependant's, tenant has 5000 (law 11000, 5000, 1500)", s)
    assert False, "printed"


def draw(rng, year, n):
    P, B, H, M = {}, {}, {}, []
    rate = 1 if year < 2017 else (.8 if year == 2020 else .75)
    for h in range(n):
        nf = int(rng.choice([1, 2, 2, 3])); prop = rng.random() < .3
        home = collections.Counter(); every = []; fams = []
        aggregate = rng.random() < .3
        for f in range(nf):
            old = rng.random() < .5; na = int(rng.choice([1, 2])); mem = []
            fin = lisa = shares = funds = ss = land = second = 0.0
            for i in range(na):
                k = f"p{h}_{f}_{i}"; mem.append(k)
                age = int(rng.integers(67, 92) if old else rng.integers(20, 49))
                d = {"age": age, "is_claimant_or_partner": True}
                if old:
                    d["state_pension"] = float(rng.choice([0, 6000, 9500, 12000])); d["private_pension_income"] = float(rng.choice([0, 4000, 9500, 13000]))
                else:
                    d["employment_income"] = float(rng.choice([0, 8000, 21000]))
                    if rng.random() < .1: d["self_employment_income"] = -2500.0
                cash = float(rng.choice([0, 0, 750.25, 3000, 6000, 6000.01, 9999.99, 13000.5, 16000, 16000.01, 21000.1]))
                fin += cash; home["savings"] += cash
                if rng.random() < .2: v = float(rng.choice([100.01, 5000, 12000.35])); d["cash_isa_balance"] = v; fin += v
                if rng.random() < .15: v = float(rng.choice([700.07, 8000])); d["stocks_and_shares_isa_balance"] = v; fin += v; ss += v
                if year >= 2018 and not old and rng.random() < .3:
                    v = float(rng.choice([1000.01, 4000, 12000, 27000.5])); d["lifetime_isa_balance"] = v; lisa += rate * v
                if rng.random() < .12: v = float(rng.choice([1000, 15000])); shares += v; home["directly_held_shares"] += v
                if rng.random() < .1: v = float(rng.choice([2000.5, 9000])); funds += v; home["unit_and_investment_trusts"] += v
                if prop and rng.random() < .3: v = float(rng.choice([5000, 20000])); land += .9 * v; home["owned_land"] += v
                P[k] = d
            if f == 0: P[mem[0]]["housing_benefit_reported"] = 1000.0
            if not old and rng.random() < .4:
                k = f"c{h}_{f}"; mem.append(k); P[k] = {"age": int(rng.integers(1, 15)), "is_claimant_or_partner": False}
                if rng.random() < .3: P[k]["cash_isa_balance"] = 2500.0
            entry = round(fin + funds + lisa + .9 * shares + 1e-9, 2)
            has = rng.random() < .5
            b = {"members": mem, "would_claim_uc": bool(rng.random() < .12), "would_claim_pc": bool(rng.random() < .4), "would_claim_housing_benefit": True}
            if has: b["benunit_reported_capital"] = entry
            elif rng.random() < .1: b["benunit_reported_capital"] = -3.0
            B[f"b{h}_{f}"] = b; every += mem
            home["_ss"] += ss
            fams.append(dict(year=year, home=h, f=f, nf=nf, old=old, na=na, has=has, true=round(entry + land, 2), land=land, lisa=lisa, shares=shares))
        ss = home.pop("_ss")
        if aggregate and (ss or home["directly_held_shares"] or home["unit_and_investment_trusts"]):
            home["corporate_wealth"] = ss + home["directly_held_shares"] + home["unit_and_investment_trusts"]
        ent = [m for m in fams if m["has"]]; c = NATIONS[rng.integers(4)]
        for m in fams:
            m.update(country=c, any=bool(ent), left=nf - len(ent), prop=home["owned_land"] > 0, other_lisa=sum(x["lisa"] for x in ent if x is not m))
        M += fams
        H[f"h{h}"] = {"members": every, "country": c, "tenure_type": str(rng.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"])), "rent": float(rng.choice([5200, 7200, 10400])), "council_tax": 1300.0, **{k: round(v, 2) for k, v in home.items()}}
    return wrap(P, B, H, year), M


def test_law():
    rng = np.random.default_rng(20261226); T = collections.Counter(); worse = []; moved = collections.Counter()
    for year in range(2015, 2031):
        s, M = draw(rng, year, 80)
        a, b = sims(s)
        ca, cb, ha, hb = (np.asarray(x.calculate(v, year), float) for v in (HB, "housing_benefit") for x in (a, b))
        ua, ub, pa, pb = (np.asarray(x.calculate(v, year), float) for v in ("universal_credit", "pension_credit") for x in (a, b))
        assert (ua == ub).all() and (pa == pb).all()
        out = np.asarray(b.calculate("housing_benefit_on_passporting_benefit", year)) | np.asarray(b.calculate("in_receipt_of_guarantee_credit", year)) | np.asarray(b.calculate("in_receipt_of_savings_credit_only", year))
        law = Simulation(situation=s)
        law.set_input(HB, year, np.where(out, cb, [m["true"] for m in M]).astype(np.float32)); hl = np.asarray(law.calculate("housing_benefit", year), float)
        for i, m in enumerate(M):
            T["families"] += 1; T["homes"] += m["f"] == 0
            if out[i]: T["out"] += 1; T["out moved"] += ca[i] != cb[i]; continue
            if not m["any"]: T["no entry in home"] += 1; T["no entry in home MOVED"] += ca[i] != cb[i] or ha[i] != hb[i]; continue
            kind = ("own entry" if m["has"] else "only one without" if m["left"] == 1 else "one of several without") + (", PROPERTY" if m["prop"] else ", no property") + (", LISA in another entry" if m["other_lisa"] and not m["has"] else "")
            da, db = abs(ca[i] - m["true"]), abs(cb[i] - m["true"]); ga, gb = abs(ha[i] - hl[i]), abs(hb[i] - hl[i])
            T[kind] += 1; T[kind + ": exact main"] += da < .015; T[kind + ": exact now"] += db < .015
            T[kind + ": HB right main"] += ga < .05; T[kind + ": HB right now"] += gb < .05
            if db > da + .015: T[kind + ": WORSE count"] += 1
            if "no property" in kind and "several" not in kind and db >= .015: print("INEXACT", ca[i], cb[i], str(m)[:400])
            if gb > ga + .05: T[kind + ": WORSE HB"] += 1; worse.append((kind, year, round(ca[i], 2), round(cb[i], 2), round(ha[i], 2), round(hb[i], 2), round(hl[i], 2), m))
            if hb[i] != ha[i]: moved[(year, m["country"], "old" if m["old"] else "young", "up" if hb[i] > ha[i] else "down")] += 1
    for k, v in sorted(T.items()): print(k, v)
    for w in worse: print("WORSE", str(w)[:420])
    print(dict(moved))
    assert False, "printed"


def test_alone():
    rng = np.random.default_rng(77); n = bad = 0
    for year in (2016, 2020, 2026, 2030):
        s, M = draw(rng, year, 14)
        whole = np.asarray(Simulation(situation=s).calculate(HB, year)); i = 0
        for h, home in s["households"].items():
            bs = {k: v for k, v in s["benunits"].items() if set(v["members"]) <= set(home["members"])}
            alone = np.asarray(Simulation(situation={"people": {p: s["people"][p] for p in home["members"]}, "benunits": bs, "households": {h: home}}).calculate(HB, year))
            bad += int((alone != whole[i:i + len(bs)]).sum()); n += len(bs); i += len(bs)
    print("FAMILIES", n, "DIFFERENT ALONE", bad)
    assert False, "printed"
