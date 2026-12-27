"""Throwaway: what moves against main, on made-up homes of ten kinds."""
import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

PAY = "low_earners_pension_payment"
KINDS = ["single", "couple", "couple and children", "lone parent", "pensioners", "two families", "grown children", "losses", "savers", "landlords"]
REGIONS = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
RESULTS = """income_tax national_insurance household_tax household_benefits household_gross_income household_net_income hbai_household_net_income
hbai_household_net_income_ahc equiv_household_net_income real_household_net_income household_net_income_ahc
gov_spending gov_tax gov_balance universal_credit pension_credit housing_benefit child_benefit council_tax_benefit working_tax_credit
child_tax_credit winter_fuel_allowance CB_HITC winter_fuel_payment_charge personal_pension_contributions_tax tax_free_childcare
marginal_tax_rate income_support esa_income jsa_income state_pension personal_allowance makes_marriage_allowance_election
uses_property_allowance benefit_cap_reduction""".split()


def r(g, low, high):
    return float(round(g.uniform(low, high), 2))


def earner(g, top=60_000):
    pay = r(g, 500, 16_000) if g.random() < 0.5 else r(g, 12_000, top)
    p = {"age": int(g.integers(23, 64)), "employment_income": pay}
    if g.random() < 0.7:
        p["employee_pension_contributions"] = round(pay * float(g.choice([0.03, 0.05, 0.08, 0.4])), 2)
    if g.random() < 0.2:
        p["personal_pension_contributions"] = r(g, 50, 3_000)
    return p


def home(g, kind):
    child = lambda: {"age": int(g.integers(0, 16))}
    e = lambda **k: {**earner(g), **k}
    if kind == "single":
        return [[e()]]
    if kind == "couple":
        return [[e(), e()]]
    if kind == "couple and children":
        return [[e(), e(), child(), child()]]
    if kind == "lone parent":
        return [[e(), child()]]
    if kind == "pensioners":
        old = {"age": int(g.integers(67, 85)), "state_pension": r(g, 4_000, 12_000), "private_pension_income": r(g, 0, 9_000)}
        return [[{**earner(g, 30_000), "age": int(g.integers(66, 75)), "state_pension": r(g, 0, 11_000)}, old]]
    if kind == "two families":
        return [[e(), e(), child()], [e(), child()]]
    if kind == "grown children":
        return [[e(), e()], [e(age=20)], [e(age=24)]]
    if kind == "losses":
        return [[e(self_employment_income=-r(g, 500, 9_000)), e()]]
    if kind == "savers":
        return [[e(savings_interest_income=r(g, 0, 9_000), dividend_income=r(g, 0, 20_000)), e(dividend_income=r(g, 0, 4_000))]]
    receipts = r(g, 500, 9_000)
    return [[e(property_rental_income=receipts, property_income=round(receipts * 0.8, 2), property_finance_costs=r(g, 0, 2_000)), e()]]


def build(year, homes, **options):
    people, benunits, households = {}, {}, {}
    i = b = 0
    for h, (region, rent, families) in enumerate(homes):
        everyone = []
        for family in families:
            names = []
            for member in family:
                people[f"p{i}"] = {k: {year: v} for k, v in member.items()}
                names.append(f"p{i}")
                i += 1
            benunits[f"b{b}"] = {"members": names, "would_claim_uc": {year: b % 3 > 0}}
            b += 1
            everyone += names
        households[f"h{h}"] = {"members": everyone, "region": {year: region}, "rent": {year: rent}, "council_tax": {year: 1_500}}
    return Simulation(situation={"people": people, "benunits": benunits, "households": households}, **options)


@pytest.mark.parametrize("part", range(4))
def test_moves(part):
    out, moved, kinds, places = [], {}, {}, {}

    def note(table, key, x):
        n, low, high, years = table.get(key, (0, 0, 0, []))
        table[key] = (n + int((abs(x) > 1e-3).sum()), min(low, x.min()), max(high, x.max()), years + [year])

    for year in range(2015 + part, 2031, 4):
        g = np.random.default_rng([99, year])
        homes = [
            (REGIONS[g.integers(0, 5)], float(g.choice([0, 7_200])), home(g, KINDS[k % 10])) for k in range(50)
        ]
        sim = build(year, homes)
        new = PAY in sim.tax_benefit_system.variables
        off = build(year, homes, reform={"gov.hmrc.pensions.low_earners_pension_payment.in_effect": {"2015-01-01.2040-01-01": False}}) if new else sim
        prints = []
        for name in RESULTS:
            if name not in sim.tax_benefit_system.variables:
                out.append(f"no {name}")
                continue
            base = np.asarray(off.calculate(name, year)).astype(np.float32)
            prints.append(hashlib.sha256(base.tobytes()).hexdigest()[:4])
            if new:
                change = np.asarray(sim.calculate(name, year)).astype(float) - base
                if abs(change).max() > 1e-3:
                    note(moved, name, change)
        out.append(f"PR {year} homes {len(homes)} people {len(off.calculate('age', year))} {' '.join(prints)}")
        if new:
            net = np.asarray(sim.calculate("household_net_income", year)).astype(float) - np.asarray(off.calculate("household_net_income", year)).astype(float)
            for k, kind in enumerate(KINDS):
                x = net[k::10]
                if (abs(x) > 0.005).any():
                    note(kinds, kind, x)
            for z in REGIONS:
                x = net[[h[0] == z for h in homes]]
                if (abs(x) > 0.005).any():
                    note(places, z, x)
    for label, table in (("MV", moved), ("KI", kinds), ("RE", places)):
        out.append(label + " " + "; ".join(f"{k} {n} {low:.2f}/{high:.2f} {[y % 100 for y in ys]}" for k, (n, low, high, ys) in table.items()))
    pytest.fail("\n".join(l[i : i + 390] for l in out for i in range(0, len(l), 390)), pytrace=False)
