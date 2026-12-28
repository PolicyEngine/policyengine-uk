"""Throwaway: nothing entered."""

import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_v3_draw import elections, flat, wide
from zz_v3_sums import OFF, PAY, build, facts, law, least, rules

YEARS = range(2024, 2031)


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("draw", [wide, elections])
def test_plain(draw, seed):
    lines, people_, far_, over_, low_, paid_, couples = [], 0, 0, 0, 0, 0, 0
    near_ = due_ = 0
    best = worst = short_ = 0.0
    kinds, nets = dict.fromkeys(("far, MCA or CITR", "far, other", "over, other"), 0), []
    mark = hashlib.sha256()
    for year in YEARS:
        homes = draw(year, 1_100 if draw is wide else 500, seed)
        sim = build(year, homes)
        pay = np.asarray(sim.calculate(PAY, year), dtype=np.float32)
        net = np.asarray(sim.calculate("household_net_income", year), dtype=np.float32)
        mark.update(pay.tobytes())
        mark.update(net.tobytes())
        want, parts, f = law(sim, year, homes)
        got = pay.astype(float)
        tax = sum(k * np.asarray(sim.calculate(n, year), dtype=float) for n, k in (("income_tax", 1), ("CB_HITC", -1), ("winter_fuel_payment_charge", -1)))
        over = got - want
        far = over > want + 0.05
        people_ += len(got)
        far_ += far.sum()
        over_ += (over > 0.05).sum()
        nearer = want - np.abs(over)
        near_ += int((nearer > 0.05).sum())
        due_ += int((want > 0.05).sum())
        best = max(best, float(nearer.max()))
        worst = max(worst, float((over - want).max()))
        short_ = max(short_, float((want - got).max()))
        low_ += (over < -0.05).sum()
        paid_ += (got > 0).sum()
        who = flat(homes)
        couples += sum(2 for _, fs in homes for fam in fs if len(fam) > 1 and fam[1].get("age", 45) >= 16)
        hidden = (f["citr"] > 0) | (f["mca"] > 0)
        nets.append(hidden)
        kinds["far, MCA or CITR"] += int((far & hidden).sum())
        kinds["far, other"] += int((far & ~hidden).sum())
        kinds["over, other"] += int(((over > 0.05) & ~hidden).sum())
        show = [i for i in np.argsort(-over) if over[i] > 0.05 and not hidden[i]]
        for i in show:
            trace(year, homes, f, i, lines)
            mates = [who[j] for j in np.flatnonzero(f["bu"] == f["bu"][i]) if j != i]
            lines.append(f"{'FAR' if far[i] else 'over' if over[i] > 0 else 'low'} {year}{f['nation'][i]} got {got[i]:.2f} law {want[i]:.2f} {parts.get(i)} tax {tax[i]:.2f} {short(who[i])} | {[short(x) for x in mates]}")
    head = f"PL {draw.__name__} {seed} people {people_} in couples {couples} paid {paid_} FURTHER {far_} over {over_} under {low_} due {due_} nearer {near_} most nearer {best:.2f} most further {worst:.2f} most short {short_:.2f} mark {mark.hexdigest()[:16]} {kinds}"
    pytest.fail("\n".join(x[:395] for x in [head] + lines), pytrace=False)


def short(p):
    names = dict(employment_income="pay", employee_pension_contributions="N", personal_pension_contributions="R", savings_interest_income="int", dividend_income="div", property_income="prop", property_finance_costs="fin", self_employment_income="se", gift_aid="gift", other_tax_credits="cred", community_investment_tax_relief="citr", married_couples_allowance="mca", blind_persons_allowance="blind", unused_pension_annual_allowance="aa", state_pension="sp", age="age")
    return " ".join(f"{names[k]}{v:g}" if abs(v) < 1e5 and round(v, 0) == v else f"{names[k]}{v:.2f}" for k, v in p.items())


def trace(year, homes, f, i, lines):
    """What the model measures for the person's own family."""
    k = 0
    for nation, fams in homes:
        for fam in fams:
            if k <= i < k + len(fam):
                home, j = (nation, [fam]), i - k
            k += len(fam)
    seen = []
    sim = build(year, [home])
    formula = next(iter(sim.tax_benefit_system.variables[PAY].formulas.values()))
    scope = getattr(formula, "__func__", formula).__globals__
    real = scope["person_variable_with_inputs"]

    def record(*args, **kw):
        values = real(*args, **kw)
        seen.append((getattr(args[3], "__name__", "?"), [round(float(np.asarray(x, dtype=float)[j]), 2) for x in values]))
        return values

    scope["person_variable_with_inputs"] = record
    try:
        got = sim.calculate(PAY, year)[j]
    finally:
        scope["person_variable_with_inputs"] = real
    lines.append(f"    alone {got:.2f} " + " ".join(f"{n[:9]}{v}" for n, v in seen))


CASES = [
    (2026, "E", [dict(employment_income=49_515.95, employee_pension_contributions=37_302.71, dividend_income=17_372.23, property_income=823.19, gift_aid=95.64), dict(employment_income=11_408.82)]),
    (2026, "E", [dict(employment_income=50_339.14, employee_pension_contributions=37_302.71, dividend_income=17_372.23), dict(employment_income=11_408.82)]),
    (2026, "E", [dict(employment_income=49_515.95, employee_pension_contributions=37_302.71, dividend_income=17_372.23, property_income=823.19, gift_aid=95.64)]),
    (2028, "S", [dict(employment_income=31_056.83, employee_pension_contributions=2_391.12, personal_pension_contributions=11_907.59, property_income=9_389.90, property_finance_costs=2_415.97, self_employment_income=2_808.55), dict(employment_income=12_972.83)]),
    (2028, "S", [dict(employment_income=31_056.83, employee_pension_contributions=2_391.12, personal_pension_contributions=11_907.59, property_income=9_389.90, self_employment_income=2_808.55)]),
    (2028, "S", [dict(employment_income=33_865.38, employee_pension_contributions=2_391.12, personal_pension_contributions=11_907.59, property_income=9_389.90)]),
    (2025, "S", [dict(employment_income=33_865.38, employee_pension_contributions=2_391.12, personal_pension_contributions=11_907.59, property_income=9_389.90)]),
    (2028, "S", [dict(employment_income=43_255.28, employee_pension_contributions=2_391.12, personal_pension_contributions=11_907.59)]),
    (2025, "E", [dict(employment_income=14_600.0, employee_pension_contributions=600.0, other_tax_credits=250.0, community_investment_tax_relief=250.0), dict(employment_income=0.0)]),
    (2025, "E", [dict(employment_income=14_600.0, employee_pension_contributions=600.0), dict(employment_income=0.0)]),
    (2025, "E", [dict(employment_income=20_000.0, employee_pension_contributions=6_000.0, other_tax_credits=250.0, community_investment_tax_relief=250.0), dict(employment_income=0.0)]),
    (2025, "E", [dict(employment_income=10_000.0, employee_pension_contributions=1_000.0, property_income=6_000.0, property_finance_costs=2_000.0, other_tax_credits=300.0, community_investment_tax_relief=300.0)]),
    (2025, "E", [dict(age=70, employment_income=10_000.0, employee_pension_contributions=1_000.0, property_income=6_000.0, property_finance_costs=2_000.0, married_couples_allowance=4_360.0), dict(age=92, state_pension=9_000.0)]),
    (2028, "E", [dict(age=70, employment_income=9_000.0, employee_pension_contributions=1_000.0, state_pension=6_000.0, married_couples_allowance=4_360.0), dict(age=92, state_pension=9_000.0)]),
    (2025, "E", [dict(employment_income=49_000.0, employee_pension_contributions=38_800.0, personal_pension_contributions=13_000.0, savings_interest_income=1_400.0), dict(employment_income=30_000.0)]),
    (2025, "E", [dict(employment_income=49_000.0, employee_pension_contributions=38_000.0, personal_pension_contributions=1_000.0, savings_interest_income=1_400.0), dict(employment_income=30_000.0)]),
    (2025, "E", [dict(employment_income=45_000.0, employee_pension_contributions=35_000.0, personal_pension_contributions=2_000.0, savings_interest_income=6_000.0), dict(employment_income=30_000.0)]),
]


def test_cases():
    lines = ["CASES"]
    for year, nation, fam in CASES:
        homes = [(nation, [fam])]
        sim = build(year, homes)
        want, parts, f = law(sim, year, homes)
        net = float(sim.calculate("household_net_income", year)[0])
        off = float(build(year, homes, reform=OFF).calculate("household_net_income", year)[0])
        v = lambda n: float(np.asarray(sim.calculate(n, year), dtype=float)[0])
        lines.append(f"{year}{nation} paid {v(PAY):.2f} law {want[0]:.2f} {parts.get(0)} net {net:.2f} without {off:.2f} Step 5 {v('income_tax_pre_charges'):.2f} tax {v('income_tax'):.2f} MA {v('marriage_allowance_tax_reduction'):.2f} fin {v('property_finance_cost_relief'):.2f} {short(fam[0])} | {[short(x) for x in fam[1:]]}")
        trace(year, homes, f, 0, lines)
    pytest.fail("\n".join(x[:395] for x in lines), pytrace=False)
