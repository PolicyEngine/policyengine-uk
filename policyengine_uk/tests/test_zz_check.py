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

"""Throwaway check: main's formula, the repaired one and hidden true ownership."""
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


def two(old, savings, old_entry, son_entry, son=None, old_extra=None, year=2026, pension=9500, ages=(80, 71), home=None, country="ENGLAND"):
    P = {f"o{i}": {"age": a, "private_pension_income": pension} for i, a in enumerate(ages)}
    P["o0"].update(old_extra or {})
    P["s"] = {"age": 40, "employment_income": 30000, **(son or {})}
    B = {"p": {"members": [f"o{i}" for i in range(len(ages))]}, "s": {"members": ["s"]}}
    if old_entry is not None: B["p"]["benunit_reported_capital"] = old_entry
    if son_entry is not None: B["s"]["benunit_reported_capital"] = son_entry
    H = {"h": {"members": list(P), "country": country, "tenure_type": "RENT_FROM_COUNCIL", "rent": 7200, "savings": savings, **(home or {})}}
    return wrap(P, B, H, year)


def show(label, s, year=2026):
    a, b = sims(s)
    f = lambda x, v: [round(float(z), 2) for z in x.calculate(v, year)]
    print(f"{label} | cap {f(a, HB)} -> {f(b, HB)} | HB {f(a, 'housing_benefit')} -> {f(b, 'housing_benefit')} | UC cap {f(b, 'uc_assessable_capital')} PC cap {f(b, 'pension_credit_assessable_capital')}")


def uc(label, savings, entry, son, year=2026, **home):
    s = two(0, savings, None, entry, son=son, ages=(50, 48), pension=0, home=home)
    x = Simulation(situation=s)
    f = lambda v: [round(float(z), 2) for z in x.calculate(v, year)]
    print(f"UC {label} | UC cap {f('uc_assessable_capital')} | UC {f('universal_credit')}")


def test_households():
    lisa = {"lifetime_isa_balance": 12000}
    show("issue", two(0, 20000, 20000, 0, pension=9000))
    show("6000/24000", two(0, 30000, 6000, 24000))
    show("LISA 12,000 entry 9,000, parents 25,000", two(0, 25000, None, 9000, son=lisa))
    show("LISA 26,000 entry 19,500, parents 26,000", two(0, 26000, None, 19500, son={"lifetime_isa_balance": 26000}))
    show("LISA left out of the entry: son 10,000 savings entry 10,000, parents 15,500", two(0, 25500, None, 10000, son=lisa))
    show("same, entry 19,000", two(0, 25500, None, 19000, son=lisa))
    show("LISA left out of the entry: son 10,000 savings entry 10,000, parents 10,000", two(0, 20000, None, 10000, son=lisa))
    show("shares 30,000 full value, parents 17,000", two(0, 17000, None, 30000, home={"directly_held_shares": 30000}))
    show("shares 30,000 less 10%, parents 17,000", two(0, 17000, None, 27000, home={"directly_held_shares": 30000}))
    show("shares 10,000 full value, parents 16,500", two(0, 16500, None, 10000, home={"directly_held_shares": 10000}))
    show("shares 10,000 less 10%, parents 16,500", two(0, 16500, None, 9000, home={"directly_held_shares": 10000}))
    show("unit trusts 30,000, parents 17,000", two(0, 17000, None, 30000, home={"unit_and_investment_trusts": 30000}))
    show("son's stocks and shares ISA 30,000, parents 17,000", two(0, 17000, None, 30000, son={"stocks_and_shares_isa_balance": 30000}))
    show("son's cash ISA 30,000, parents 17,000", two(0, 17000, None, 30000, son={"cash_isa_balance": 30000}))
    for land in (20000, 5000):
        show(f"son's land {land} in entry with 5,000 savings, parents 17,000", two(0, 22000, None, 5000 + land * .9, home={"owned_land": land}))
        show(f"son's land {land} left out of the entry, parents 17,000", two(0, 22000, None, 5000, home={"owned_land": land}))
    uc("LISA 12,000 entry 9,000, couple 25,000", 25000, 9000, lisa)
    uc("LISA 12,000 no entry, couple 25,000", 25000, None, lisa)
    uc("no LISA entry 0, couple 25,000", 25000, 0, {})
    for y in (2015, 2019, 2024, 2030):
        for c in NATIONS:
            show(f"{y} {c} LISA, parents 25,000", two(0, 25000, None, 9000 if y > 2017 else 0, son=lisa if y > 2017 else {}, year=y, country=c), y)
    x, y = sims(two(0, 25000, None, 9000, son=lisa))
    print("2030 from 2026", [round(float(v), 2) for v in y.calculate(HB, 2030)], y.calculate("savings", 2030), y.calculate("lifetime_isa_balance", 2030))
    import pytest; pytest.fail("printed", pytrace=False)


def draw(rng, year, n, given):
    P, B, H, M = {}, {}, {}, []
    for h in range(n):
        nf = int(rng.choice([1, 2, 2, 2, 3]))
        mode = str(rng.choice(given)); home = collections.Counter(); every = []; fam = []
        for f in range(nf):
            old = rng.random() < .55; na = int(rng.choice([1, 2])); mem = []; fin = land = lisa = shares = 0.0
            for i in range(na):
                k = f"p{h}_{f}_{i}"; mem.append(k)
                age = int(rng.integers(67, 90) if old else rng.integers(19, 60))
                d = {"age": age, "is_claimant_or_partner": True}
                if old:
                    d["state_pension"] = float(rng.choice([0, 7000, 11500])); d["private_pension_income"] = float(rng.choice([0, 6000, 12000]))
                elif rng.random() < .5: d["employment_income"] = float(rng.choice([9000, 26000])); 
                if not old and rng.random() < .1: d["self_employment_income"] = -3000.0
                cash = float(rng.choice([0, 500, 5999.99, 8000, 10000.01, 16000, 16000.01, 23456.78])); fin += cash; home["savings"] += cash
                if rng.random() < .2: v = float(rng.choice([1000, 6000.55])); d["cash_isa_balance"] = v; fin += v
                if rng.random() < .15: v = float(rng.choice([2500, 9000.25])); d["stocks_and_shares_isa_balance"] = v; fin += v
                if year >= 2018 and not old and age < 50 and rng.random() < .15:
                    v = float(rng.choice([4000, 12000, 26000])); d["lifetime_isa_balance"] = v; lisa += (.8 if year == 2020 else .75) * v
                if rng.random() < .12: v = float(rng.choice([1000, 12000])); shares += v; home["directly_held_shares"] += v
                if i == 0 and f == 0: d["housing_benefit_reported"] = 1000.0
                P[k] = d
            if not old and rng.random() < .4:
                k = f"c{h}_{f}"; mem.append(k); P[k] = {"age": 8, "is_claimant_or_partner": False}
                if rng.random() < .3: P[k]["cash_isa_balance"] = 2000.0
            true = round(fin + lisa + .9 * shares, 2)
            has = mode == "all" or (mode == "first" and f == 0) or (mode == "second" and f == 1) or (mode == "last" and f == nf - 1)
            b = {"members": mem, "would_claim_uc": bool(rng.random() < .15), "would_claim_pc": bool(rng.random() < .5), "would_claim_housing_benefit": True}
            if has: b["benunit_reported_capital"] = true
            B[f"b{h}_{f}"] = b; every += mem
            fam.append(dict(home=h, f=f, nf=nf, mode=mode, has=has, true=true, lisa=lisa, shares=shares, year=year))
        ent = [m for m in fam if m["has"]]
        for m in fam:
            m["other_lisa"] = sum(x["lisa"] for x in ent if x is not m); m["one_left"] = len(fam) - len(ent) <= 1; m["any"] = bool(ent)
        M += fam
        H[f"h{h}"] = {"members": every, "country": NATIONS[rng.integers(4)], "tenure_type": str(rng.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY"])), "rent": float(rng.choice([6000, 9600])), "council_tax": 1400.0, **{k: round(v, 2) for k, v in home.items()}}
    return wrap(P, B, H, year), M


def test_law():
    rng = np.random.default_rng(4242); T = collections.Counter(); ex = {}; worse_hb = []
    for year in range(2015, 2031):
        s, M = draw(rng, year, 90, ["none", "all", "first", "second", "last"])
        a, b = sims(s)
        ca, cb, ha, hb = (np.asarray(x.calculate(v, year), float) for v in (HB, "housing_benefit") for x in (a, b))
        out = np.asarray(b.calculate("housing_benefit_on_passporting_benefit", year)) | np.asarray(b.calculate("in_receipt_of_guarantee_credit", year)) | np.asarray(b.calculate("in_receipt_of_savings_credit_only", year))
        # Housing Benefit by law: the true capital put straight in
        law = Simulation(situation=s); c = cb.copy()
        for i, m in enumerate(M):
            if not out[i]: c[i] = m["true"]
        law.set_input(HB, year, c.astype(np.float32)); hl = np.asarray(law.calculate("housing_benefit", year), float)
        for i, m in enumerate(M):
            T["families"] += 1
            if out[i]:
                T["passported/SC only"] += 1; T["passported moved"] += abs(ca[i] - cb[i]) > 0; continue
            if not m["any"]: T["no entry in home"] += 1; T["no entry moved"] += (ca[i] != cb[i]) or ha[i] != hb[i]; continue
            kind = "own entry" if m["has"] else ("only family without" if m["one_left"] else "one of two without")
            if m["other_lisa"] and not m["has"]: kind += ", other's LISA"
            da, db = abs(ca[i] - m["true"]), abs(cb[i] - m["true"])
            if kind[:4] == "only" and db >= .02: print("INEXACT", year, ca[i], cb[i], str(m)[:300])
            T[kind] += 1; T[kind + ": exact now"] += db < .02; T[kind + ": exact before"] += da < .02
            if db > da + .02: T[kind + ": WORSE count"] += 1; ex.setdefault(kind, []).append((year, round(ca[i], 2), round(cb[i], 2), m))
            ga, gb = abs(ha[i] - hl[i]), abs(hb[i] - hl[i])
            T[kind + ": HB right now"] += gb < .05; T[kind + ": HB right before"] += ga < .05
            if gb > ga + .05: T[kind + ": WORSE HB"] += 1; worse_hb.append((kind, year, round(ha[i], 2), round(hb[i], 2), round(hl[i], 2), m))
    for k, v in sorted(T.items()): print(k, v)
    for w in [w for w in worse_hb if w[0][:4] == "only"]: print("HB", str(w)[:400])
    import pytest; pytest.fail("printed", pytrace=False)


def later_batch_and_neighbours():
    """Each home alone gives what it gives among the others."""
    rng = np.random.default_rng(99); n = bad = 0
    for year in (2015, 2021, 2026, 2030):
        s, M = draw(rng, year, 14, ["all", "first", "second"])
        whole = np.asarray(Simulation(situation=s).calculate(HB, year)); i = 0
        for h, home in s["households"].items():
            bs = {k: v for k, v in s["benunits"].items() if set(v["members"]) <= set(home["members"])}
            alone = Simulation(situation={"people": {p: s["people"][p] for p in home["members"]}, "benunits": bs, "households": {h: home}})
            got = np.asarray(alone.calculate(HB, year)); bad += int((got != whole[i:i + len(bs)]).sum()); n += len(bs); i += len(bs)
    print("FAMILIES", n, "DIFFERENT ALONE", bad)
    # input in one year, results in the next
    a, b = sims(two(0, 20000, 20000, 0)); print("2027 cap", b.calculate(HB, 2027), b.calculate("savings", 2027), b.calculate("benunit_reported_capital", 2027))
    a, b = sims(two(0, 20000, None, 0)); print("2030 parents without entry", b.calculate(HB, 2030), b.calculate("savings", 2030))
    a, b = sims(two(0, 20000, 20000, None)); print("2030 son without entry", b.calculate(HB, 2030), b.calculate("savings", 2030))
    import pytest; pytest.fail("printed", pytrace=False)
