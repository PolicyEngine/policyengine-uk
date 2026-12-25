"""Throwaway look: results printed through a failure."""

import time

import numpy as np
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import (
    allocate_part_2_disregard,
    part_2_capital_income_components,
)
from policyengine_uk.utils.part_2_tax import part_2_legacy_income_tax


class pension_credit_income(Variable):
    label = "Income for Pension Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float

    def formula(benunit, period, parameters):
        pc = parameters(period).gov.dwp.pension_credit
        sources = pc.guarantee_credit.income
        person = benunit.members
        is_claimant_or_partner = person("is_claimant_or_partner", period)
        total = 0
        for source in sources:
            if person.entity.get_variable(source).entity.is_person:
                # Nothing in the State Pension Credit Act 2002 ss. 15 to 16
                # or SPC Regs 2002 regs. 15 to 18 lets a loss on one source
                # be set against another, so a negative source, such as a
                # property loss, counts as nil.
                total += benunit.sum(
                    max_(0, person(source, period)) * is_claimant_or_partner
                )
            else:
                total += add(benunit, period, [source])

        # Under Schedule IV paragraph 18, DWP excepts Part II capital
        # from the actual-income disregard at any capital value.
        matched, private_pension_part_2_income, disregarded = (
            part_2_capital_income_components(person, period)
        )
        # Removing a source before matching could reassign its trust
        # income to unrelated interest when a reform counts that source.
        other_part_2_income = sum(
            amount for source, amount in matched.items() if source not in sources
        )
        total += benunit.sum(
            (other_part_2_income - disregarded) * is_claimant_or_partner
        )
        if "private_pension_income" not in sources:
            total += benunit.sum(private_pension_part_2_income * is_claimant_or_partner)

        # Benefit-unit sources (pension_credit_earnings, which already counts
        # only the claimant and partner, working tax credit and tariff income)
        # are counted once.
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        if bi.interactions.include_in_means_tests:
            total += benunit.sum(
                person("basic_income", period) * is_claimant_or_partner
            )
        pension_contributions = benunit.sum(
            person("pension_contributions", period) * is_claimant_or_partner
        )
        # Reg 17(10)(a) disregards tax on income that DWP takes into account.
        # Reg 17(11) replaces tax and contributions on self-employed earnings
        # with notional amounts under the Computation of Earnings Regulations
        # 1996 reg 14.
        # The deduction can be negative for one person, where another
        # member's earnings move a Step 7 charge off them. The test takes the
        # counted members' sum less the tax actually payable on self-employed
        # profit, which the notional tax replaces, and floors that at nil, so
        # it never adds tax to income.
        counted, pension_disregard = allocate_part_2_disregard(matched, disregarded)
        miscellaneous_disregard = matched.get("miscellaneous_income", 0) - counted.get(
            "miscellaneous_income", 0
        )
        income_tax = max_(
            0,
            part_2_legacy_income_tax(
                benunit,
                period,
                parameters,
                is_claimant_or_partner,
                counted,
                pension_disregard,
                miscellaneous_disregard,
            )
            - benunit("pension_credit_self_employment_income_tax", period),
        )
        # Reg 17(10)(b) disregards contributions deducted from the income:
        # Class 1. Notional amounts replace Classes 2 and 4 (reg 17(11)), and
        # Class 3 is paid by choice and deducted from nothing.
        class_1 = max_(
            0,
            person("national_insurance", period)
            - add(person, period, ["ni_class_2", "ni_class_3", "ni_class_4"]),
        )
        tax = income_tax + benunit.sum(
            (class_1 + person("pension_credit_self_employment_deductions", period))
            * is_claimant_or_partner
        )
        pen_con_deduction_rate = pc.income.pension_contributions_deduction
        deductions = tax + pension_contributions * pen_con_deduction_rate
        # Schedule VI earnings disregards (reg. 17(9)).
        earnings_disregard = benunit("pension_credit_earnings_disregard", period)
        return max_(0, total - deductions - earnings_disregard)


class pension_credit_earnings(Variable):
    label = "e"
    entity = BenUnit
    definition_period = YEAR
    value_type = float

    def formula(benunit, period, parameters):
        gc = parameters(period).gov.dwp.pension_credit.guarantee_credit
        sources = list(gc.earnings_sources) + list(gc.statutory_payments)
        person = benunit.members
        earnings = sum(max_(0, person(source, period)) for source in sources)
        return benunit.sum(earnings * person("is_claimant_or_partner", period))


class guarantee_credit(Variable):
    label = "g"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        income = benunit("pension_credit_income", period)
        minimum_guarantee = benunit("minimum_guarantee", period)
        eligible = benunit("is_guarantee_credit_eligible", period)
        return max_(0, minimum_guarantee - income) * eligible


class is_guarantee_credit_eligible(Variable):
    label = "i"
    entity = BenUnit
    definition_period = YEAR
    value_type = bool

    def formula(benunit, period, parameters):
        return benunit("pension_credit_income", period) <= benunit(
            "minimum_guarantee", period
        )


OLD = (pension_credit_income, pension_credit_earnings, guarantee_credit, is_guarantee_credit_eligible)


class old(Reform):
    def apply(self):
        for v in OLD:
            self.update_variable(v)


REG = ("NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND")


def sim(families, year, reform=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, fam, home) in enumerate(families):
        m = [f"p{i}_{j}" for j in range(len(people))]
        for n, x in zip(m, people):
            s["people"][n] = {k: {year: v} for k, v in x.items()}
        s["benunits"][f"b{i}"] = {
            "members": m, "would_claim_pc": {year: True}, "would_claim_uc": {year: False},
            "claims_all_entitled_benefits": {year: True},
            **{k: {year: v} for k, v in fam.items()},
        }
        s["households"][f"h{i}"] = {
            "members": m, "savings": {year: 0}, "region": {year: REG[i % 4]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: 7800}, "council_tax": {year: 2000},
            **{k: {year: v} for k, v in home.items()},
        }
    kw = {"reform": reform} if reform else {}
    return Simulation(situation=s, **kw)


import random as _rnd  # noqa


def f(x):
    return [round(float(v), 6) for v in x]


def test_a_reviewer():
    c3 = 907.40
    base = lambda pen, prof, c: ([dict(age=75, state_pension=pen, pension_credit_reported=100, would_claim_marriage_allowance=False), dict(age=62, self_employment_income=prof, ni_class_3=c, would_claim_marriage_allowance=False)], {}, dict(region="WALES", savings=20000))
    fam = [base(3021.88, 12603.40, 0), base(3021.88, 12603.40, c3), base(3024.26, 12600.05, 0), base(3024.26, 12600.05, c3)]
    names = ["pension_credit_income", "guarantee_credit", "savings_credit", "housing_benefit", "simulated_council_tax_reduction_benunit"]
    lines = []
    for r in (None, old):
        s = sim(fam, 2023, r)
        lines += [f"P1 {'old' if r else 'fix'} {v} {f(s.calculate(v, 2023))}" for v in names]
    fam = [([dict(age=80, state_pension=7000, self_employment_income=7320, ni_class_3=c)], {}, dict(region="WALES")) for c in (0, 174.5)]
    fam += [([dict(age=67, state_pension=11000, ni_class_3=c)], {}, dict(region="NORTH_WEST", savings=20000)) for c in (0, c3)]
    fam += [([dict(age=75, state_pension=11250.28, employment_income=3297.25), dict(age=75, state_pension=599.06, employment_income=3380.14)], {}, dict(region="NORTHERN_IRELAND"))]
    for r in (None, old):
        s = sim(fam, 2025, r)
        lines += [f"P2/3 {'old' if r else 'fix'} {v} {f(s.calculate(v, 2025))}" for v in names]
    raise AssertionError("LOOK\n" + "\n".join(lines))


SRC = ["state_pension", "private_pension_income", "spousal_maintenance_income", "miscellaneous_income", "employment_income", "self_employment_income"]


def test_b_equality():
    """incomes of whole pence, untaxed, at and either side of the guarantee"""
    lines = []
    for year in (2023, 2024, 2025, 2026, 2029):
        g = sim([([dict(age=67)], {}, {}), ([dict(age=67), dict(age=67)], {}, {})], year)
        mg = [round(float(x) * 100, 3) for x in g.calculate("minimum_guarantee", year)]
        if any(abs(x - round(x)) > 0.09 for x in mg):
            lines.append(f"B {year} guarantee pence {mg}")
        draw = _rnd.Random(year)
        fam, want = [], []
        for i in range(800):
            couple = i % 2
            G = round(mg[couple])
            d = draw.choice((-1, 0, 0, 1))
            total = G - d
            n = 2 if couple else 1
            cells = [(p, s) for p in range(n) for s in SRC]
            use = draw.sample(cells, draw.choice((2, 3, 4)))
            earn = [c for c in use if c[1] in SRC[4:]]
            if earn or len(use) < 2:
                use = [c for c in use if c[1] not in SRC[4:]] + earn[:1]
                earn = earn[:1]
            if len(use) == len(earn):
                use.append((0, "state_pension")) if (0, "state_pension") not in use else None
            amt = {}
            if earn:
                e = draw.randrange(200000, 500000)
                amt[earn[0]] = e
                total -= e - (52000 if couple else 26000)
            rest = [c for c in use if c not in earn]
            cuts = sorted(draw.randrange(1, total) for _ in rest[1:])
            for c, a, b in zip(rest, [0] + cuts, cuts + [total]):
                amt[c] = b - a
            people = [dict(age=67, would_claim_marriage_allowance=False) for _ in range(n)]
            over = False
            for (p, s_), v in amt.items():
                people[p][s_] = v / 100
            for p in range(n):
                if sum(v for (q, _), v in amt.items() if q == p) > 1250000:
                    over = True
            if over:
                continue
            if draw.random() < .3:
                people[0]["ni_class_3"] = 907.40
            fam.append((people, {}, {})); want.append(d)
        want = np.array(want)
        for r in (None, old):
            s = sim(fam, year, r)
            gc = np.asarray(s.calculate("guarantee_credit", year)); inc = np.asarray(s.calculate("pension_credit_income", year), float)
            G = np.asarray(s.calculate("minimum_guarantee", year), float)
            odd = np.abs((G - inc) * 100 - want) > 0.6
            bad = ((gc > 0) != (want > 0)) & ~odd
            lines.append(f"B {year} {'old' if r else 'fix'} n={len(fam)} eq={(want==0).sum()} notasmeant={odd.sum()} wrong={bad.sum()} eqtrace={(bad&(want==0)).sum()} maxerr={np.abs(gc-np.maximum(want,0)/100)[~odd].max():.6f}")
            if odd.any() and not r:
                i = int(np.flatnonzero(odd)[0]); lines.append(f"   e.g. {fam[i][0]} inc {inc[i]} G {G[i]} d {want[i]}")
            if bad.any() and not r:
                i = int(np.flatnonzero(bad)[0]); lines.append(f"   BAD {fam[i][0]} inc {inc[i]} G {G[i]} d {want[i]} gc {gc[i]}")
    raise AssertionError("LOOK\n" + "\n".join(lines))


def test_c_savings_zero():
    """couples aged 80 whose Savings Credit taper leaves exactly nothing"""
    lines = []
    for year in (2024, 2025, 2026):
        g = sim([([dict(age=80), dict(age=80)], {}, {})], year)
        p = g.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp.pension_credit
        thr = float(p.savings_credit.threshold.COUPLE) * 52
        G = float(g.calculate("minimum_guarantee", year)[0])
        over = 1.5 * (G - thr)
        total = round((G + over) * 100, 4)
        lines.append(f"C {year} G {G:.4f} thr {thr:.4f} income pence at nil {total}")
        total = int(np.floor(total + 1e-6))
        draw = _rnd.Random(year); fam = []
        for i in range(600):
            a = draw.randrange(700000, 1200000); rest = total - a
            b = draw.randrange(1, rest) if i % 2 else rest
            q = dict(age=80, state_pension=b / 100, would_claim_marriage_allowance=False)
            if rest - b: q["private_pension_income"] = (rest - b) / 100
            fam.append(([dict(age=80, state_pension=a / 100, would_claim_marriage_allowance=False), q], {}, {}))
        res = []
        for r in (None, old):
            s = sim(fam, year, r)
            sc = np.asarray(s.calculate("savings_credit", year)); hb = np.asarray(s.calculate("housing_benefit", year), float)
            gc = np.asarray(s.calculate("guarantee_credit", year)); ct = np.asarray(s.calculate("simulated_council_tax_reduction_benunit", year), float)
            res.append((sc, hb, ct))
            lines.append(f"C {year} {'old' if r else 'fix'} trace={(sc>0).sum()} max={sc.max():.5f} gc>0={(gc>0).sum()} hb {hb.min():.2f}..{hb.max():.2f}")
        (a, b, c), (d, e, h) = res
        lines.append(f"C {year} trace only fix {((a>0)&~(d>0)).sum()} only old {((d>0)&~(a>0)).sum()} HB moved >1p {(abs(b-e)>.01).sum()} CTR {(abs(c-h)>.01).sum()}")
    raise AssertionError("LOOK\n" + "\n".join(lines))


def test_d_inputs():
    lines = []
    P = {"people": {"a": {"age": {2024: 67, 2025: 68}, "state_pension": {2024: 5000, 2025: 5000}}}}
    s = Simulation(situation={**P, "benunits": {"b": {"members": ["a"], "pension_credit_income": {2024: 11000}}}})
    lines.append(f"D entered 2024 only: 2024 inc {f(s.calculate('pension_credit_income',2024))} gc {f(s.calculate('guarantee_credit',2024))}; 2025 inc {f(s.calculate('pension_credit_income',2025))} gc {f(s.calculate('guarantee_credit',2025))}")
    s = Simulation(situation={**P, "benunits": {"b": {"members": ["a"]}}})
    x = f(s.calculate("guarantee_credit", 2025)); s.set_input("pension_credit_income", 2025, np.array([11000.0]))
    lines.append(f"D late input: before {x} after gc {f(s.calculate('guarantee_credit',2025))} inc {f(s.calculate('pension_credit_income',2025))}")
    s = Simulation(situation={**P, "benunits": {"b": {"members": ["a"]}}})
    f(s.calculate("pension_credit_income", 2025)); s.set_input("pension_credit_income", 2025, np.array([11000.0]))
    lines.append(f"D income calculated, then entered: gc {f(s.calculate('guarantee_credit',2025))} inc {f(s.calculate('pension_credit_income',2025))}")
    for v in (0, -5.0, 11809.2, 11809.199, 50000):
        s = Simulation(situation={**P, "benunits": {"b": {"members": ["a"], "pension_credit_income": {2025: v}}}})
        lines.append(f"D entered {v}: gc {f(s.calculate('guarantee_credit',2025))} elig {s.calculate('is_guarantee_credit_eligible',2025)}")
    s = Simulation(situation={**P, "benunits": {"b": {"members": ["a"], "pension_credit_income": {2025: 11000}}}})
    c = s.clone(); br = s.get_branch("x")
    lines.append(f"D clone {f(c.calculate('guarantee_credit',2025))} branch {f(br.calculate('guarantee_credit',2025))}")
    raise AssertionError("LOOK\n" + "\n".join(lines))


VARS = ["pension_credit_income", "guarantee_credit", "savings_credit", "pension_credit", "housing_benefit", "simulated_council_tax_reduction_benunit", "income_support", "universal_credit", "winter_fuel_allowance", "hbai_household_net_income"]


def test_e_population():
    lines = []
    for year in (2023, 2024, 2025, 2026):
        draw = _rnd.Random(100 + year); fam = []
        for i in range(700):
            n = draw.choice((1, 2, 2)); people = []
            for j in range(n):
                p = dict(age=draw.choice((45, 62, 66, 67, 75, 80, 92)), would_claim_marriage_allowance=draw.random() < .3)
                if draw.random() < .8: p["state_pension"] = draw.randrange(0, 1300000) / 100
                if draw.random() < .4: p["private_pension_income"] = draw.randrange(0, 1500000) / 100
                if draw.random() < .3: p["employment_income"] = draw.randrange(0, 2000000) / 100
                if draw.random() < .3: p["self_employment_income"] = draw.randrange(-200000, 2000000) / 100
                if draw.random() < .2: p["property_income"] = draw.randrange(-200000, 800000) / 100
                if draw.random() < .2: p["spousal_maintenance_income"] = draw.randrange(0, 300000) / 100
                if draw.random() < .2: p["personal_pension_contributions"] = draw.randrange(0, 200000) / 100
                if draw.random() < .15:
                    p["savings_interest_income"] = draw.randrange(1, 300000) / 100; p["part_2_capital_income"] = p["savings_interest_income"] / 2
                people.append(p)
            fam.append((people, {}, dict(savings=draw.choice((0, 5000, 12000, 20000)))))
        a, b = sim(fam, year), sim(fam, year, old)
        for v in VARS:
            x, y = np.asarray(a.calculate(v, year), float), np.asarray(b.calculate(v, year), float)
            d = np.abs(x - y); k = int(d.argmax())
            if d.max() > 0.0011 or v in ("guarantee_credit",): lines.append(f"E {year} {v} paid {(x>0).sum()} max diff {d.max():.5f} n>1p {(d>.01).sum()}" + (f" e.g. {k} {x[k]:.4f} {y[k]:.4f}" if d.max() > .01 else ""))
    raise AssertionError("LOOK\n" + "\n".join(lines))


def test_f_reforms():
    lines = []
    def neut(*names):
        class r(Reform):
            def apply(self):
                for n in names: self.neutralize_variable(n)
        return r
    fam = [([dict(age=75, state_pension=4000, pension_credit_reported=100), dict(age=62, self_employment_income=13000, ni_class_3=907.4)], {}, {}),
           ([dict(age=75, state_pension=4000, pension_credit_reported=100), dict(age=62, employment_income=14000, ni_class_3=907.4)], {}, {}),
           ([dict(age=75, state_pension=4000, private_pension_income=9000)], {}, {})]
    for names in ((), ("national_insurance",), ("ni_class_3",), ("ni_class_1_employee",), ("pension_credit_self_employment_deductions",), ("pension_credit_earnings",), ("minimum_guarantee",), ("guarantee_credit_shortfall",), ("income_tax",)):
        row = []
        for o in (False, True):
            if o and names == ("guarantee_credit_shortfall",): continue
            r = tuple(x for x in (old if o else None, neut(*names) if names else None) if x)
            class both(Reform):
                def apply(self, r=r):
                    for x in r: x.apply(self)
            s = sim(fam, 2025, both if r else None)
            row.append((f(s.calculate("pension_credit_income", 2025)), f(s.calculate("guarantee_credit", 2025))))
        lines.append(f"F {names} {row}")
    raise AssertionError("LOOK\n" + "\n".join(lines))


def test_g_time():
    fam = [([dict(age=75, state_pension=9000 + i % 700, savings_interest_income=100, part_2_capital_income=50, private_pension_income=3000)], {}, {}) for i in range(4000)]
    lines = []
    for r in (None, old, None, old):
        s = sim(fam, 2025, r); s.calculate("savings_credit", 2025); 
        s2 = sim(fam, 2025, r); t = time.time(); s2.calculate("pension_credit", 2025); lines.append(f"G {'old' if r else 'fix'} {time.time()-t:.2f}s")
    raise AssertionError("LOOK\n" + "\n".join(lines))


def test_h_savings_nil_single():
    lines = []
    for year in (2023, 2024, 2025, 2026):
        g = sim([([dict(age=80)], {}, {}), ([dict(age=80), dict(age=80)], {}, {})], year)
        p = g.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp.pension_credit
        for rel in (0, 1):
            thr = round(float(p.savings_credit.threshold.COUPLE if rel else p.savings_credit.threshold.SINGLE) * 5200)
            G = round(float(g.calculate("minimum_guarantee", year)[rel]) * 100)
            twice = 3 * (G - thr)
            total = G + twice // 2
            draw = _rnd.Random(year + rel); fam = []
            for i in range(400):
                q = [dict(age=80, would_claim_marriage_allowance=False) for _ in range(1 + rel)]
                if rel:
                    a = draw.randrange(total - 1250000, 1250000); b = total - a
                    c = draw.randrange(1, a)
                    q[0]["state_pension"] = c / 100; q[0]["spousal_maintenance_income" if i % 2 else "private_pension_income"] = (a - c) / 100
                    q[1]["state_pension"] = b / 100
                else:
                    profit = draw.randrange(max(300000, total + 26000 - 1250000), 1000000)
                    q[0]["self_employment_income"] = profit / 100
                    q[0]["state_pension"] = (total + 26000 - profit) / 100
                if i % 5 == 0: q[0]["ni_class_3"] = 907.4
                fam.append((q, {}, dict(region="WALES")))
            res = []
            for r in (None, old):
                s = sim(fam, year, r)
                res.append([np.asarray(s.calculate(v, year), float) for v in ("savings_credit", "housing_benefit", "simulated_council_tax_reduction_benunit", "pension_credit_income")])
            (a, b, c, x), (d, e, h, y) = res
            lines.append(f"H {year} rel{rel} odd={twice%2} inc {x.min():.4f}..{x.max():.4f} fix trace {(a>0).sum()} max {a.max():.5f}; old trace {(d>0).sum()} max {d.max():.5f}; only fix {((a>0)&~(d>0)).sum()} only old {((d>0)&~(a>0)).sum()}; HB moved {(abs(b-e)>.01).sum()} {np.abs(b-e).max():.2f} CTR {(abs(c-h)>.01).sum()}")
    raise AssertionError("LOOK\n" + "\n".join(lines))


def test_j_exact_traders():
    from fractions import Fraction as F
    lines = []
    for year in (2023, 2024, 2025, 2026):
        g = sim([([dict(age=67), dict(age=67)], {}, {})], year)
        G = F(round(float(g.calculate("minimum_guarantee", year)[0]) * 100), 100)
        draw = _rnd.Random(year); fam = []; gap = []
        for i in range(500):
            profit = F(draw.randrange(1257100, 1450000), 100)
            old_age = i % 2
            con = F(draw.randrange(0, 90000), 100) if i % 3 else F(0)
            save = draw.choice((0, 11999, 20000))
            tariff = -(-max(0, save - 10000) // 500) * 52
            work = F("0.20") * (profit - 12570)
            if not old_age:
                work += {2023: F("0.09"), 2024: F("0.06"), 2025: F("0.06"), 2026: F("0.06")}[year] * (profit - 12570) + (F("179.40") if year == 2023 else 0)
            other = profit - work - 520 + tariff - con / 2
            need = G - other
            pen = F(int(need * 100) + draw.choice((-1, 0, 1, 2)), 100)
            if pen < 0: continue
            people = [dict(age=75, state_pension=float(pen), pension_credit_reported=100, would_claim_marriage_allowance=False),
                      dict(age=70 if old_age else 62, self_employment_income=float(profit), personal_pension_contributions=float(con), ni_class_3=907.4 if draw.random() < .4 else 0, would_claim_marriage_allowance=False)]
            home = dict(savings=save)
            fam.append((people, {}, home)); gap.append(need - pen)
        s = sim(fam, year); want = np.array([float(x) for x in gap])
        gc = np.asarray(s.calculate("guarantee_credit", year), float); el = np.asarray(s.calculate("is_guarantee_credit_eligible", year))
        rc = np.asarray(s.calculate("in_receipt_of_guarantee_credit", year)); hb = np.asarray(s.calculate("housing_benefit", year), float)
        bad = ((gc > 0) != (want > 0)) | (el != (want >= 0)) | (rc != (want > 0)) | ((want > 0) & (abs(hb - 7800) > .01))
        o = np.asarray(sim(fam, year, old).calculate("guarantee_credit", year)); wo = (o > 0) != (want > 0)
        lines.append(f"J {year} n={len(fam)} zero={(want==0).sum()} pos={(want>0).sum()} wrong={bad.sum()} old wrong={wo.sum()} maxerr={abs(gc-np.maximum(want,0)).max():.6f}")
        if bad.any():
            i = int(np.flatnonzero(bad)[0]); lines.append(f"  BAD {i} {fam[i]} want {want[i]} gc {gc[i]} hb {hb[i]}")
    fam = [([dict(age=80, state_pension=x, self_employment_income=7320)], {}, dict(region="WALES")) for x in (6997.94, 6997.95)]
    for r in (None, old):
        s = sim(fam, 2025, r)
        lines.append(f"J newissue {'old' if r else 'fix'} sc {[float(v) for v in s.calculate('savings_credit', 2025)]} hb {f(s.calculate('housing_benefit', 2025))}")
    # A dependant's odd amounts, a grown-up child's income, and another family leave the couple as it is.
    fam = [([dict(age=67, state_pension=11809.2), dict(age=30, employment_income=10000.333)], {}, {}),
           ([dict(age=67, state_pension=11809.2)], {}, {})]
    s = sim(fam, 2025); lines.append(f"J others mg {f(s.calculate('minimum_guarantee', 2025))} inc {f(s.calculate('pension_credit_income', 2025))} gc {f(s.calculate('guarantee_credit', 2025))}")
    raise AssertionError("LOOK\n" + "\n".join(lines))
