"""Throwaway comparison by a reviewer. Made-up households only."""
import hashlib
import math
import numpy as np
import pytest
from policyengine_uk import Simulation

HOMES = 130
SI = ["student_loan_counted_for_benefits", "student_grant_counted_for_benefits", "uc_student_income_assessment_periods"]
PLACES = [
    ("ENGLAND", "LONDON", None), ("ENGLAND", "NORTH_EAST", None), ("SCOTLAND", "SCOTLAND", None),
    ("WALES", "WALES", None), ("NORTHERN_IRELAND", "NORTHERN_IRELAND", None), ("ENGLAND", "SOUTH_EAST", "OXFORD"),
    ("ENGLAND", "LONDON", "MERTON"), ("ENGLAND", "LONDON", "NEWHAM"), ("ENGLAND", "LONDON", "KINGSTON_UPON_THAMES"),
    ("ENGLAND", "LONDON", "WESTMINSTER"), ("SCOTLAND", "SCOTLAND", None), ("WALES", "WALES", None),
]
UNIT = ["universal_credit_pre_benefit_cap", "uc_benefit_cap_reduction", "uc_benefit_cap_reduction_after_floor", "uc_deductions", "universal_credit",
        "uc_income_reduction", "uc_unearned_income", "uc_earned_income", "uc_maximum_amount", "uc_benefit_cap", "uc_benefit_cap_welfare_benefits",
        "uc_childcare_element", "uc_standard_allowance", "benefit_cap_share_of_year_in_operation", "forgoes_universal_credit_for_tax_free_childcare",
        "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_relevant_universal_credit_payments",
        "council_tax_reduction_applicable_income", "council_tax_reduction_pensioner", "oxford_council_tax_reduction",
        "simulated_council_tax_reduction_benunit", "council_tax_reduction_non_dep_deductions", "uc_child_element",
        "council_tax_reduction_universal_credit_award", "is_uc_entitled", "uc_award_carries_deductions", "tax_free_childcare"]
HOUSE = ["council_tax_reduction", "household_net_income"]


def money(x):
    return math.floor(round(x * 100, 4) + 0.5) / 100


def draw(year):
    r = np.random.default_rng(3511 + year)
    homes = []
    for h in range(HOMES):
        units = []
        for u in range(1 + int(r.random() < 0.3)):
            base = int(r.choice([19, 24, 25, 33, 45, 58, 67, 72], p=[.08, .08, .14, .3, .22, .08, .05, .05]))
            adults = []
            for _ in range(int(r.integers(1, 3))):
                kind = r.random()
                a = {"age": max(18, base - int(r.integers(0, 9))),
                     "employment_income": float(r.choice([0, 0, 0, 3_000, 9_000, 16_000, 24_000, 38_000])),
                     "self_employment_income": float(r.choice([0, 0, 0, 0, -2_500, 5_000])),
                     "spousal_maintenance_income": float(r.choice([0, 0, 0, 1_200.05])),
                     "private_pension_income": float(r.choice([0, 0, 0, 2_000])),
                     "weekly_hours": float(r.choice([0, 12, 20, 37]))}
                if kind < 0.75:
                    n = int(r.integers(0, 13))
                    full = r.random() < 0.5
                    a.update({
                        SI[0]: float(r.choice([0, 0, -300, 110 * n, 110 * n + 0.05, 2_000, 6_000.55, 9_118, 14_135, 24_000])),
                        SI[1]: float(r.choice([0, 0, 0, -50, 900, 2_600, 5_000.37, 12_990])), SI[2]: n,
                        "is_in_full_time_education": bool(full),
                        "current_education": "TERTIARY" if full else "NOT_IN_EDUCATION"})
                adults.append(a)
            kids = [{"age": int(r.integers(0, 18)), "is_disabled_for_benefits": bool(r.random() < .15)} for _ in range(int(r.choice([0, 0, 1, 1, 2, 3])))]
            units.append((adults, kids, {"would_claim_uc": bool(r.random() < .93), "claims_all_entitled_benefits": True, "is_married": len(adults) == 2,
                "uc_housing_costs_element": float(r.choice([0, 0, 4_000, 9_000.19, 21_000])), "uc_deduction_rate": float(r.choice([0, 0, .05, .1, .15]))}))
        homes.append((units, PLACES[h % len(PLACES)], float(r.choice([0, 0, 0, 7_300, 17_000])), float(r.choice([1_000, 1_800, 2_900]))))
    return homes


def build(homes, year, student, reform=None):
    P, B, H = {}, {}, {}
    for h, (units, (c, reg, la), sav, ct) in enumerate(homes):
        allm = []
        for u, (ad, kids, bu) in enumerate(units):
            mem = []
            for i, a in enumerate(ad + kids):
                k = f"p{h}_{u}_{i}"
                P[k] = {n: {year: v} for n, v in a.items() if student or n not in SI}
                mem.append(k)
            B[f"b{h}_{u}"] = {"members": mem, **{n: {year: v} for n, v in bu.items()}}
            allm += mem
        H[f"h{h}"] = {"members": allm, "country": {year: c}, "region": {year: reg}, "savings": {year: sav}, "council_tax": {year: ct},
                      **({"local_authority": {year: la}} if la else {})}
    kw = {"reform": reform} if reform else {}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **kw)


def run(sim, year):
    out = {}
    for n in UNIT + HOUSE:
        out[n] = np.array(sim.calculate(n, year)).astype(float)
    return out


def periods(ad, uc_claimant=True):
    s = [0.0] * 12
    for a in ad:
        n = a.get(SI[2], 9) if (SI[0] in a) else 0
        amt = max(0, a.get(SI[0], 0)) + max(0, a.get(SI[1], 0))
        if n:
            m = max(0, money(amt / n) - 110)
            for p in range(n):
                s[p] += m
    return s


@pytest.mark.parametrize("year", list(range(2015, 2027)))
def test_table(year):
    homes = draw(year)
    s0 = build(homes, year, False)
    plain = run(s0, year)
    have = SI[0] in s0.tax_benefit_system.variables
    lines = [f"{year} NOINPUT " + " ".join(f"{hashlib.md5(np.round(v, 1).astype('float32').tobytes()).hexdigest()[:4]}" for v in plain.values())
             + f" net={plain['household_net_income'].sum():.0f} ctr={plain['council_tax_reduction'].sum():.0f} uc={plain['universal_credit'].sum():.0f}"]
    if not have:
        pytest.fail("\n".join(lines))
    with_ = run(build(homes, year, True), year)
    taper = float(s0.tax_benefit_system.parameters(year).gov.dwp.universal_credit.means_test.reduction_rate)
    b, n, bad, badsc, kinds, scot, worst = 0, 0, [], [], {}, [], 0
    ended = part = both = capd = 0
    errs = []
    for h, (units, (c, reg, la), sav, ct) in enumerate(homes):
        for ad, kids, bu in units:
            i = b
            b += 1
            g = {k: v[i] for k, v in plain.items() if k not in HOUSE}
            w = {k: v[i] for k, v in with_.items() if k not in HOUSE}
            si = periods(ad)
            if not any(si):
                continue
            n += 1
            both += sum(1 for a in ad if any(periods([a]))) == 2
            if g["forgoes_universal_credit_for_tax_free_childcare"] or w["forgoes_universal_credit_for_tax_free_childcare"]:
                kinds["tfc"] = kinds.get("tfc", 0) + 1
                continue
            if g["universal_credit_pre_benefit_cap"] <= 0:
                exp = (0, 0)
                aw = [0] * 12
                paid = aw
            else:
                m0 = max(0, money(g["uc_maximum_amount"] / 12) - money(taper * g["uc_earned_income"] / 12) - money(g["uc_unearned_income"] / 12))
                aw = [max(0, m0 - x) for x in si]
                W = money((g["uc_benefit_cap_welfare_benefits"] - g["universal_credit_pre_benefit_cap"]) / 12)
                C = g["uc_benefit_cap"] / 12
                C = money(C) if math.isfinite(C) else C
                cc = money(g["uc_childcare_element"] / 12)
                sh = g["benefit_cap_share_of_year_in_operation"]
                red = [min(a, max(0, a + W - C - cc)) * sh if a > 0 else 0 for a in aw]
                paid = [a - q for a, q in zip(aw, red)]
                d = money(bu["uc_deduction_rate"] * g["uc_standard_allowance"] / 12) * g["uc_award_carries_deductions"]
                pay = [q - min(d, max(0, q - .01)) for q in paid]
                exp = (sum(aw), sum(pay))
                capd += sum(red) > 0
                ended += sum(aw) == 0
                part += (sum(aw) > 0) and (0 in [round(a, 2) for a in aw])
            e = max(abs(exp[0] - w["universal_credit_pre_benefit_cap"]), abs(exp[1] - w["universal_credit"]))
            worst = max(worst, e if e < .1 else 0)
            if e >= .1:
                errs.append(e)
                bad.append(f"b{i}{c[:2]} exp{exp[0]:.2f}/{exp[1]:.2f} got{w['universal_credit_pre_benefit_cap']:.2f}/{w['universal_credit']:.2f} ages{[a['age'] for a in ad]}")
            if c == "SCOTLAND" and g["universal_credit_pre_benefit_cap"] > 0 and not g["council_tax_reduction_pensioner"] and not w["council_tax_reduction_pensioner"]:
                tot = sum(si)
                got = w["council_tax_reduction_working_age_applicable_income"] - w["council_tax_reduction_relevant_universal_credit_payments"] - (
                    g["council_tax_reduction_working_age_applicable_income"] - g["council_tax_reduction_relevant_universal_credit_payments"])
                if abs(got - tot) > .1:
                    badsc.append(f"b{i} SI{tot:.2f} got{got:.2f}")
                scot.append(1)
            if c == "WALES" and g["universal_credit_pre_benefit_cap"] > 0 and not g["council_tax_reduction_pensioner"] and not w["council_tax_reduction_pensioner"]:
                got = w["council_tax_reduction_working_age_applicable_income"] - g["council_tax_reduction_working_age_applicable_income"]
                a0 = g["universal_credit"] + g["uc_deductions"]
                want = sum(si) + sum(paid) - a0
                if abs(got - want) > .25:
                    badsc.append(f"b{i}WA want{want:.2f} got{got:.2f}")
                scot.append(1)
    dn = with_["household_net_income"] - plain["household_net_income"]
    dc = with_["council_tax_reduction"] - plain["council_tax_reduction"]
    up = [f"h{j}{homes[j][1][0][:2]}{(homes[j][1][2] or '')[:3]} net{dn[j]:+.0f} ctr{dc[j]:+.0f} a{[a['age'] for x in homes[j][0] for a in x[0]]}" for j in range(HOMES) if dn[j] > .5 or dc[j] > .5]
    anystud = [any(any(periods(x[0])) for x in q[0]) for q in homes]
    leak = sum(1 for j in range(HOMES) if not anystud[j] and (abs(dn[j]) > .005 or abs(dc[j]) > .005))
    ox = np.abs(with_["oxford_council_tax_reduction"] - plain["oxford_council_tax_reduction"]).max()
    lines.append(f"{year} units={b} withSI={n} both={both} ended={ended} part={part} capped={capd} worst<.1={worst:.3f} BAD={len(bad)} MAX={max([0]+errs):.3f} {[round(x,2) for x in errs]}")
    lines.append(f"{year} CTRchecked={len(scot)} bad={len(badsc)} {badsc[:3]} oxmax={ox:.2f} leak={leak} lose={(dn < -.5).sum()} ctrdown={(dc < -.5).sum()} tfc={kinds}")
    lines.append(f"{year} UP={len(up)} {up[:5]}")
    pytest.fail("\n".join(lines))
