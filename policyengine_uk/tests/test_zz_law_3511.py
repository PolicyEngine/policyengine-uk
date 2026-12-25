"""Throwaway: each period's reduction by the schemes' rules, beside the model's."""
import numpy as np
import pytest
from policyengine_uk import Simulation
L, G, N = "student_loan_counted_for_benefits", "student_grant_counted_for_benefits", "uc_student_income_assessment_periods"
CTR = "simulated_council_tax_reduction_benunit"
PLACES = {"W": ("WALES", None), "S": ("SCOTLAND", None), **{k: ("ENGLAND", v) for k, v in dict(Me="MERTON", Ne="NEWHAM", Ki="KINGSTON_UPON_THAMES", We="WESTMINSTER").items()}}
YEAR = 2026
WK = 52 / 12
NEWHAM = {2017: 120, 2019: 135, 2023: 135, 2029: 105}
HOMES = []
for kind in ("loan", "grant"):
    for n in (4, 5, 9, 12):
        for kids in ((), (5,), (5, 8)):
            for couple in (False, True):
                for pay in (0, 9_000, 16_000):
                    for rent in (0, 8_000):
                        for amount in (5_000, 11_000):
                            HOMES.append((kind, n, kids, couple, pay, rent, amount))


def build(place, student, claim=True):
    c, la = PLACES[place]
    P, B, H = {}, {}, {}
    y = lambda d: {k: {YEAR: v} for k, v in d.items()}
    for i, (kind, n, kids, couple, pay, rent, amount) in enumerate(HOMES):
        a = {"age": 35, "council_tax_benefit_reported": 100, "employment_income": pay, "weekly_hours": 16 if pay else 0}
        if student:
            a |= {L if kind == "loan" else G: amount, N: n}
        m = [f"a{i}"]
        P[f"a{i}"] = y(a)
        if couple:
            P[f"z{i}"] = y({"age": 35, **({L: 7_000, N: 7} if student and rent else {})}); m.append(f"z{i}")
        for j, k in enumerate(kids):
            P[f"k{i}_{j}"] = y({"age": k}); m.append(f"k{i}_{j}")
        B[f"b{i}"] = {"members": m, **y({"would_claim_uc": claim, "claims_all_entitled_benefits": claim, "uc_housing_costs_element": rent, "uc_deduction_rate": 0, "is_married": couple})}
        H[f"h{i}"] = {"members": m, **y({"country": c, "region": "LONDON" if la else c, "council_tax": 1800, "savings": 0, **({"local_authority": la} if la else {})})}
    return Simulation(situation={"people": P, "benunits": B, "households": H})


def pennies(x):
    return np.floor(np.round(np.asarray(x, float) * 100, 3) + .5) / 100


@pytest.mark.parametrize("year", [2017, 2019, 2023, 2029])
@pytest.mark.parametrize("place", PLACES)
def test_law(place, year):
    if place == "S" and year < 2022:
        return
    global YEAR
    YEAR = year
    s1, s0, off = build(place, True), build(place, False), build(place, False, claim=False)
    g = lambda s, v: np.array(s.calculate(v, YEAR, map_to="benunit"), float)
    new, main = g(s1, CTR), g(s0, CTR)
    devolved = place in "WS"
    pre = "council_tax_reduction_working_age_" if devolved else "council_tax_reduction_"
    own_inc, own_aa = g(off, pre + "applicable_income"), g(off, pre + "applicable_amount")
    gross, uc_max = g(s0, "uc_earned_income_before_work_allowance"), g(s0, "uc_maximum_amount")
    month_award = np.maximum(0, pennies(uc_max / 12) - pennies((.63 if year < 2021 else .55) * g(s0, "uc_earned_income") / 12) - pennies(g(s0, "uc_unearned_income") / 12))
    child = g(s0, "uc_child_element")
    scot_base = g(s0, pre + "applicable_income") - g(s0, "council_tax_reduction_relevant_universal_credit_payments") if place == "S" else 0
    kind = np.array([h[0] == "loan" for h in HOMES]); n = np.array([h[1] for h in HOMES]); amount = np.array([h[6] for h in HOMES], float)
    uc_si = np.maximum(0, pennies(amount / n) - 110)
    own_si = np.where(kind, np.maximum(0, (amount - 693) / (n * WK) - 10), np.maximum(0, amount - 693) / (n * WK)) * WK
    if place == "S":
        own_si = np.maximum(0, amount / n - 27.5 * WK)
    both = np.array([h[3] and h[5] > 0 for h in HOMES])
    uc2, own2 = both * (pennies(1000) - 110), both * ((1000 - 27.5 * WK) if place == "S" else ((7000 - 693) / 7 - 10 * WK))
    taper = .25 if place == "Ne" else .2
    law = np.zeros(len(HOMES)); ended = np.zeros(len(HOMES), int)
    cap = g(s0, "uc_benefit_cap_reduction_after_floor")
    top = np.array(off.calculate(CTR, YEAR), float)
    for k in range(12):
        on, on2 = n > k, 7 > k
        award = np.maximum(0, month_award - on * uc_si - on2 * uc2)
        has = award > 0
        ended += ~has
        if place == "S":
            inc = np.where(has, scot_base / 12 + on * uc_si + on2 * uc2 + np.minimum(child / 12, award) * (child > 0), own_inc / 12 + on * own_si + on2 * own2)
            aa = own_aa / 12
        else:
            inc = np.where(has, gross / 12 + on * uc_si + on2 * uc2 + award, own_inc / 12 + on * own_si + on2 * own2)
            aa = np.where(has, uc_max / 12, own_aa / 12)
        law += np.maximum(0, (NEWHAM[year] if place == "Ne" else 150) - taper * np.maximum(0, inc - aa))
    ok = (cap == 0) & (g(s0, CTR) + top > 0)
    worse = ok & (np.abs(new - law) > np.abs(main - law) + 1)
    out = [f"{place} {year} top {top.max():.0f}: homes {ok.sum()} new!=main {(np.abs(new-main)>1)[ok].sum()} worse than main {worse.sum()}  too low {(new<law-1)[ok].sum()} most {((law-new)*ok).max():.0f}  too high {(new>law+1)[ok].sum()} most {((new-law)*ok).max():.0f}"]
    for label, m in (("none", ended == 0), ("some", (ended > 0) & (ended < 12)), ("all", ended == 12)):
        m = m & ok
        if m.any():
            out.append(f"  award ended {label}: {m.sum()} worse {(worse & m).sum()} low {((law-new)*m).max():.0f} high {((new-law)*m).max():.0f} mean|new-law| {np.abs(new-law)[m].mean():.0f} mean|main-law| {np.abs(main-law)[m].mean():.0f}")
    d1 = g(s1, pre + "applicable_income")
    for label, m in (("none", ended == 0), ("some", (ended > 0) & (ended < 12)), ("all", ended == 12)):
        for sign in (1, -1):
            i = int(np.argmax(sign * (new - law) * (m & ok)))
            out.append(f"  {label} {sign} {HOMES[i]} ended {ended[i]} law {law[i]:.2f} new {new[i]:.2f} main {main[i]:.2f} ucmax {uc_max[i]:.0f} aa {own_aa[i]:.0f} own inc {own_inc[i]:.0f} modelinc {d1[i]:.0f} si {own_si[i]:.1f}/{uc_si[i]:.1f} uc {g(s1,'universal_credit')[i]:.0f} gross {gross[i]:.0f} child {child[i]:.0f} base {scot_base[i] if place=='S' else 0:.0f}")
    for i in np.argsort(-(np.abs(new - law) - np.abs(main - law)) * ok)[:6]:
        out.append(f"  WORST {HOMES[i]} ended {ended[i]} law {law[i]:.2f} new {new[i]:.2f} main {main[i]:.2f} uc {g(s1,'universal_credit')[i]:.0f}")
    pytest.fail("\n".join(out))
