"""Throwaway: each tax result and allowance entered right, wrong and zero."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_zz_v3_plain import short
from zz_v3_draw import elections, flat, wide
from zz_v3_sums import PAY, build, law

from policyengine_uk.variables.gov.hmrc.pensions.low_earners_pension_payment import TAX_RESULTS

NAMES = [*TAX_RESULTS, "marriage_allowance"]
GROUPS = [NAMES, ["personal_allowance", "allowances", "received_allowances_earned_income"], ["income_tax_pre_charges", "income_tax", "personal_allowance"], ["income_tax", "income_tax_pre_charges"]]


@pytest.mark.parametrize("kind", ["right", "wrong", "zero"])
@pytest.mark.parametrize("year", range(2024, 2031))
def test_entries(year, kind):
    seed = 50 + ["right", "wrong", "zero"].index(kind)
    homes = wide(year, 190, seed) + elections(year, 90, seed)
    who = flat(homes)
    n = len(who)
    plain = build(year, homes)
    base = np.asarray(plain.calculate(PAY, year), dtype=float)
    net = np.asarray(plain.calculate("household_net_income", year), dtype=float)
    want, parts, f = law(plain, year, homes)
    g = np.random.default_rng([year, seed])
    total = far_ = above = lost = netfar = 0
    lines = []
    singles = [[x] for k, x in enumerate(NAMES) if k % 3 == year % 3]
    for names in singles + GROUPS:
        for half in (False, True):
            keep = g.random(n) < (0.5 if half else 2)
            entries = {}
            for name in names:
                v = np.asarray(plain.calculate(name, year), dtype=float)
                if kind == "wrong":
                    v = np.round(v * g.uniform(0.2, 2, n) + g.choice([0, 0.4, 900], n), 2)
                if kind == "zero":
                    v = v * 0
                flag = name.startswith("meets")
                if flag and kind == "wrong":
                    v = 1 - np.asarray(plain.calculate(name, year), dtype=float)
                entries[name] = [(bool(x) if flag else float(x)) if k else None for x, k in zip(v, keep)]
            sim = build(year, homes, entries)
            got = np.asarray(sim.calculate(PAY, year), dtype=float)
            over = got - want
            far = over > want + 0.05
            total += n
            far_ += far.sum()
            above += (over > 0.05).sum()
            lost += ((base > 0.05) & (got < base - 0.05)).sum()
            label = names[0] if len(names) == 1 else f"group of {len(names)}"
            if (far & ~(base > 2 * want + 0.05)).any():
                i = np.flatnonzero(far & ~(base > 2 * want + 0.05))[0]
                mates = [short(who[j]) for j in np.flatnonzero(f["bu"] == f["bu"][i]) if j != i]
                lines.append(f"NEW {label} half={half} n {far.sum()}: {year}{f['nation'][i]} got {got[i]:.2f} plain {base[i]:.2f} law {want[i]:.2f} entry {entries[names[0]][i]} {short(who[i])} | {mates}")
    head = f"EN {kind} {year} people {n} x {total // n} = {total} plain further {(base > 2 * want + 0.05).sum()} FURTHER {far_} above {above} lost {lost}"
    pytest.fail("\n".join(x[:395] for x in [head] + lines[:4]), pytrace=False)


def person(pay, n, **k):
    return {"employment_income": float(pay), "employee_pension_contributions": float(n), **k}


def test_no_allowance():
    # ITA 2007 s. 56: nobody drawn here has a Personal Allowance.
    out = []
    far_ = total = 0
    for year in (2024, 2025, 2027, 2029):
        homes = [h for h in wide(year, 300, 77)]
        for _, fs in homes:
            for fam in fs:
                for p in fam:
                    p.pop("blind_persons_allowance", None)
        who = flat(homes)
        n = len(who)
        zero = {"personal_allowance": [0.0] * n}
        sim = build(year, homes, zero)
        got = np.asarray(sim.calculate(PAY, year), dtype=float)
        want, parts, f = law(sim, year, homes, no_allowance=np.ones(n, bool), given=np.zeros(n), got=np.zeros(n))
        far = got > 2 * want + 0.05
        total += n
        far_ += far.sum()
        # Their right tax alone, as they would copy it from a bill.
        only = {"income_tax_pre_charges": [float(x) for x in sim.calculate("income_tax_pre_charges", year)]}
        two = np.asarray(build(year, homes, only).calculate(PAY, year), dtype=float)
        out.append(f"NOPA {year} n {n} FURTHER {far.sum()} paid {(got > 0).sum()} law pays {(want > 0).sum()}; only their tax entered: further {(two > 2 * want + 0.05).sum()} paid {(two > 0).sum()}")
        for i in np.flatnonzero(far)[:2]:
            out.append(f"   got {got[i]:.2f} law {want[i]:.2f} {parts.get(i)} {short(who[i])}")
    a = [("E", [[person(12_000, 600)]])]
    for e in ({"income_tax_pre_charges": [2_280.0]}, {"income_tax": [2_280.0]}, {"earned_income_tax": [2_280.0]}, {"earned_taxable_income": [11_400.0]}, {"income_tax_pre_charges": [2_280.0], "personal_allowance": [0.0]}):
        out.append(f"12,000/600 without an allowance, entered {e}: {float(build(2025, a, e).calculate(PAY, 2025)[0]):.2f}")
    pytest.fail("\n".join(x[:395] for x in [f"NOPA total {total} FURTHER {far_}"] + out), pytrace=False)


def test_hand():
    out = []
    P = PAY
    show = lambda homes, year=2025, e=None: [round(float(x), 2) for x in build(year, homes, e).calculate(P, year)]
    pair = [("E", [[person(13_700, 460), person(12_400, 0)]])]
    for name, v in (("nothing", None), ("income_tax_pre_charges", [134.0, 0.0]), ("earned_income_tax", [134.0, 0.0]), ("income_tax", [134.0, 0.0]), ("earned_taxable_income", [670.0, 0.0])):
        out.append(f"13,700/460 + 12,400 {name}: {show(pair, e={name: v} if v else None)}")
    known = [("E", [[person(49_000, 38_800, personal_pension_contributions=13_000, savings_interest_income=1_400), person(30_000, 0)]])]
    out.append(f"49,000 couple {show(known)}")
    for k in ({}, {"savings_interest_income": 1_400}, {"personal_pension_contributions": 13_000}):
        out.append(f"49,000 couple with only {k}: {show([('E', [[person(49_000, 38_800, **k), person(30_000, 0)]])])}")
    out.append(f"13,800/600 marriage_allowance 1,260 alone {show([('E', [[person(13_800, 600)]])], e={'marriage_allowance': [1_260.0]})}, spouse 9,000 {show([('E', [[person(13_800, 600), person(9_000, 0)]])])}")
    one = lambda **k: [("E", [[person(12_000, 600, **k)]])]
    out.append(f"12,000/600 tax 0 entered {show(one(), e={'income_tax_pre_charges': [0.0]})} none {show(one())} income_tax 0 {show(one(), e={'income_tax': [0.0]})}")
    out.append(f"20,000/600/1000/500 {show([('E', [[person(20_000, 600, personal_pension_contributions=1_000, savings_interest_income=500)]])], e={'income_tax_pre_charges': [1_366.0]})}")
    for label, h, y in [
        ("13,000", person(13_000, 600), 2025), ("30,000", person(30_000, 600), 2025), ("60/50", person(60_000, 50_000), 2025),
        ("110/100/10", person(110_000, 100_000, personal_pension_contributions=10_000), 2025),
        ("120 unused", person(120_000, 120_000, unused_pension_annual_allowance=60_000), 2025), ("110 unused", person(110_000, 110_000, unused_pension_annual_allowance=60_000), 2025),
        ("50,270/49,275/8,000 int", person(50_270, 49_275, savings_interest_income=8_000), 2025), ("50,270 all, 20,000 div", person(50_270, 50_270, dividend_income=20_000), 2025),
        ("51,270", person(51_270, 1_000, personal_pension_contributions=2_000, savings_interest_income=4_000), 2025), ("51,270 in 2027", person(51_270, 1_000, personal_pension_contributions=2_000, savings_interest_income=4_000), 2027),
        ("cred only", person(20_000, 5_000, other_tax_credits=1_486), 2025), ("cred citr", person(20_000, 5_000, other_tax_credits=1_486, community_investment_tax_relief=1_486), 2025),
        ("wrong input", {"employment_income": 12_000.0, "employee_pension_contributions": 600.0}, 2025), ("right input", {"employment_income": 12_000.0, "personal_pension_contributions": 600.0}, 2025),
    ]:
        homes = [("E", [[h]])]
        s = build(y, homes)
        L, parts, _ = law(s, y, homes)
        out.append(f"{label} {y}: {float(s.calculate(P, y)[0]):.2f} law {L[0]:.2f} {parts.get(0)}")
    for y, nat, h in ((2027, "S", person(7_556, 5_498)), (2026, "N", person(50_652, 10_645, personal_pension_contributions=7_130, dividend_income=13_753)), (2025, "W", person(60_000, 50_000))):
        homes = [(nat, [[h]])]
        s = build(y, homes)
        L, parts, _ = law(s, y, homes)
        out.append(f"{nat}{y} {h['employment_income']}: {float(s.calculate(P, y)[0]):.2f} law {L[0]:.2f} {parts.get(0)}")
    c = [("E", [[person(60_000, 50_000), person(30_000, 0)]])]
    out.append(f"60/50 + 30,000 {show(c)}")
    # Another year's tax entered must not matter; two years in one simulation.
    sim = build(2025, [("E", [[person(12_000, 600)]])])
    sim.set_input("income_tax_pre_charges", 2024, np.array([500.0]))
    out.append(f"tax of 2024 entered, 2025 payment {float(sim.calculate(P, 2025)[0]):.2f}")
    land = [("E", [[person(12_500, 600, property_rental_income=1_500.0, property_income=600.0)], [person(12_000, 600)]])]
    out.append(f"landlord {show(land)} route {[int(x) for x in build(2025, land).calculate('uses_property_allowance', 2025)]}; tax 0.01 entered {show(land, e={'income_tax_pre_charges': [0.01, 0.01]})}; property_income_tax 90/0.01 {show(land, e={'property_income_tax': [90.0, 0.01]})}")
    pytest.fail("\n".join(x[:395] for x in ["HAND"] + out), pytrace=False)
