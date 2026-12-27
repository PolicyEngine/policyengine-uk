import hashlib

import numpy as np
import pytest

from policyengine_uk.tests.test_zz_reader_x1 import PAY, NATIONS, build, law, least, rates


def w(pay, n, **k):
    return dict(employment_income=float(pay), employee_pension_contributions=float(n), **k)


def test_hand_two():
    out = ["HAND TWO"]
    T = "income_tax_pre_charges"
    couples = [
        ("13700/460 & 12400", [w(13_700, 460), w(12_400, 0)], [134.0, 0.0]),
        ("55000/20000 & 30000", [w(55_000, 20_000), w(30_000, 0)], [4_486.0, 3_486.0]),
        ("14000/600 & 12500", [w(14_000, 600), w(12_500, 0)], [166.0, 0.0]),
    ]
    for label, m, tax in couples:
        s = build(2025, [("LONDON", m)])
        e = build(2025, [("LONDON", m)], {T: tax})
        c = build(2025, [("LONDON", [{**p, "would_claim_marriage_allowance": False} for p in m])], {T: tax})
        L, _ = law(s, 2025, np.array(["LONDON"] * 2))
        g = lambda q, v: np.round(np.array(q.calculate(v, 2025), dtype=float), 2)
        out.append(f" {label}: law {L} no entry {g(s, PAY)} own tax {g(s, T)} | entered {g(e, PAY)} no claim+entered {g(c, PAY)} income tax {g(s, 'income_tax')}->{g(e, 'income_tax')} hnet {g(s, 'household_net_income')}->{g(e, 'household_net_income')}")
        for name in ("earned_taxable_income", "allowances", "earned_income_tax"):
            q = build(2025, [("LONDON", m)], {name: [float(x) for x in s.calculate(name, 2025)]})
            out.append(f"    {name} right: {g(q, PAY)}")
        q = build(2025, [("LONDON", m), ("LONDON", [w(20_000, 0)])], {T: tax + [None]})
        out.append(f"    entered beside a home without: {g(q, PAY)}")
    known = [
        (2025, "LONDON", w(50_270, 49_275, savings_interest_income=8_000)),
        (2025, "LONDON", w(50_270, 50_270, dividend_income=20_000)),
        (2026, "NORTHERN_IRELAND", w(50_652, 10_645, personal_pension_contributions=7_130, dividend_income=13_753)),
        (2025, "LONDON", w(58_322, 32_505, personal_pension_contributions=14_743, savings_interest_income=3_087, dividend_income=56_885, gift_aid=6_712)),
        (2027, "SCOTLAND", w(7_556, 5_498)),
        (2027, "LONDON", w(51_270, 1_000, personal_pension_contributions=2_000, savings_interest_income=4_000)),
        (2025, "LONDON", w(110_000, 100_000, personal_pension_contributions=10_000)),
        (2025, "LONDON", w(120_000, 120_000, unused_pension_annual_allowance=60_000)),
        (2025, "LONDON", w(110_000, 110_000, unused_pension_annual_allowance=60_000)),
        (2025, "WALES", w(60_000, 50_000)),
        (2025, "LONDON", w(60_000, 50_000)),
    ]
    for year, region, p in known:
        s = build(year, [(region, [p])])
        L, f = law(s, year, np.array([region]))
        out.append(f" {year} {region[:2]} {p}: head {float(s.calculate(PAY, year)[0]):.2f} own sums {L[0]:.2f} saved {f['saved'][0]:.2f} step3 {f['step3'][0]:.2f}")
    pytest.fail("\n".join(x[:420] for x in out), pytrace=False)


SAME = [
    "income_tax", "national_insurance", "universal_credit", "pension_credit", "housing_benefit", "child_benefit",
    "council_tax_benefit", "working_tax_credit", "child_tax_credit", "winter_fuel_allowance", "CB_HITC",
    "personal_pension_contributions_tax", "hbai_household_net_income", "hbai_household_net_income_ahc", "household_tax",
    "household_net_income", "household_benefits", "gov_spending", "gov_balance", "adjusted_net_income",
]


@pytest.mark.parametrize("part", range(4))
def test_against_main(part):
    lines = []
    for year in range(2015 + part, 2031, 4):
        for basic in (None, 0.25):
            g = np.random.default_rng([9, year])
            people, benunits, households = {}, {}, {}
            for h in range(120):
                fams = 1 + (g.random() < 0.2)
                members = []
                for b in range(fams):
                    names = []
                    age = int(g.choice([19, 25, 40, 40, 58, 67, 74, 75, 81]))
                    for a in range(1 + (g.random() < 0.5)):
                        n = f"p{len(people)}"
                        pay = float(g.choice([0, 6_000, 12_570, 13_000, g.uniform(0, 30_000), g.uniform(0, 130_000)]))
                        d = dict(age=age, employment_income=round(pay, 2))
                        if g.random() < 0.6:
                            d["employee_pension_contributions"] = round(float(g.choice([-300, 0, 600, pay, pay * 0.05])), 2)
                        if g.random() < 0.3:
                            d["personal_pension_contributions"] = round(float(g.uniform(0, 4_000)), 2)
                        if g.random() < 0.3:
                            d["savings_interest_income"] = round(float(g.uniform(0, 9_000)), 2)
                        if g.random() < 0.2:
                            d["self_employment_income"] = round(float(g.uniform(-8_000, 20_000)), 2)
                        if g.random() < 0.2:
                            d["dividend_income"] = round(float(g.uniform(0, 20_000)), 2)
                        if age > 66:
                            d["state_pension"] = 9_000.0
                        people[n] = d
                        names.append(n)
                    for a in range(int(g.choice([0, 0, 1, 2]))):
                        n = f"p{len(people)}"
                        people[n] = dict(age=int(g.integers(0, 16)))
                        names.append(n)
                    benunits[f"b{len(benunits)}"] = {"members": names, "would_claim_uc": {year: True}, "would_claim_child_benefit": {year: True}}
                    members += names
                households[f"h{h}"] = {"members": members, "region": {year: NATIONS[g.integers(0, 4)]}, "rent": {year: round(float(g.choice([0, 6_000, 12_000])), 2)}}
            from policyengine_uk import CountryTaxBenefitSystem, Simulation

            reform = {}
            if basic:
                reform["gov.hmrc.income_tax.rates.uk[0].rate"] = {"2015-01-01.2035-01-01": basic}
            paid, homes = 0, 0
            if PAY in CountryTaxBenefitSystem().variables if year == 2015 + part else HAS[0]:
                HAS[0] = True
            sit = dict(people={k: {a: {year: b} for a, b in v.items()} for k, v in people.items()}, benunits=benunits, households=households)
            if HAS[0]:
                law_ = Simulation(situation=sit, reform=reform or None)
                x = np.array(law_.calculate(PAY, year), dtype=float)
                paid, homes = x.sum(), (x > 0).sum()
                rise = np.array(law_.calculate("household_net_income", year), dtype=float).sum()
                reform["gov.hmrc.pensions.low_earners_pension_payment.in_effect"] = {"2015-01-01.2040-01-01": False}
            s = Simulation(situation=sit, reform=reform or None)
            digest, tot = [], 0
            for v in SAME:
                if v not in s.tax_benefit_system.variables:
                    digest.append("none")
                    continue
                x = np.array(s.calculate(v, year))
                same = ""
                if HAS[0]:
                    y = np.array(law_.calculate(v, year))
                    same = "" if np.array_equal(x, y) else "*"
                digest.append(hashlib.sha1(np.ascontiguousarray(x).tobytes()).hexdigest()[:3] + same)
            extra = f" payments {homes} sum {paid:.2f} hnet rise {rise - np.array(s.calculate('household_net_income', year), dtype=float).sum():.2f}" if HAS[0] else ""
            lines.append(f"M{year}{'r' if basic else ' '} n{len(people)} {' '.join(digest)}{extra}")
    pytest.fail("\n".join(lines), pytrace=False)


HAS = [False]
