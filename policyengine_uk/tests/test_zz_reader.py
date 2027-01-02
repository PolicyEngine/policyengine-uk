import copy
import random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_education_maintenance_allowance import assessment

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
EMA = "education_maintenance_allowance"
COUNT = "ema_prior_positive_or_negative_confirmations"
YEARS = range(2025, 2031)
NI = "NORTHERN_IRELAND"


def student(count, weeks, country=NI, at=2026, **more):
    p = {k: {at: v} for k, v in assessment(country).items()}
    p["age"] = {2026: 17}
    if count is None:
        p.pop(COUNT)
    else:
        p[COUNT] = count if isinstance(count, dict) else {2026: count}
    p["ema_payable_weeks"] = weeks
    for k, v in more.items():
        p[k] = v
    return p


W11 = {2026: 1, 2027: 1}
SOLO = {
    "A 116 then 1+1": student(116, W11),
    "B 115 then 1+2": student(115, {2026: 1, 2027: 2}),
    "C 116, 2027 count 0": student({2026: 116, 2027: 0}, W11),
    "D no count": student(None, W11),
    "E count in 2027 only": student({2027: 116}, W11),
    "F start at 0, 20+97": student(0, {2026: 20, 2027: 97}),
    "G start at 0, 20+98": student(0, {2026: 20, 2027: 98}),
    "H 116, 0 then 1": student(116, {2026: 0, 2027: 1}),
    "I 0, 200 then 1": student(0, {2026: 200, 2027: 1}),
    "J 118": student(118, W11),
    "K 117, 2027 count 0": student({2026: 117, 2027: 0}, W11),
    "L Wales 116": student(116, W11, "WALES"),
    "M Highland 116": student(
        116, W11, "SCOTLAND", ema_scotland_highland_school={2026: True},
        ema_course_type={2026: "SCHOOL"}, ema_course_learning_hours={2026: 25}),
    "N England 116": student(116, W11, "ENGLAND"),
    "O Wales then NI": student(116, W11, ema_assessment_country={2026: "WALES", 2027: NI}),
    "P NI then Wales": student(116, W11, ema_assessment_country={2026: NI, 2027: "WALES"}),
    "Q 110,5 paid,2 neg,2027 count 117": student({2026: 110, 2027: 117}, {2026: 5, 2027: 3}),
    "R same, no 2027 count": student(110, {2026: 5, 2027: 3}),
    "S -3 then 1": student(116, {2026: -3, 2027: 1}),
    "T 116, bonuses": student(116, W11, ema_qualifying_bonus_count={2026: 1, 2027: 1}),
    "U all entered 2025, 110, 7+1": student({2025: 110}, {2026: 7, 2027: 1}, at=2025),
    "V facts 2027 only, 116, 5+1": student({2027: 116}, {2026: 5, 2027: 1}, at=2027),
    "W not resident 2026": student(116, W11, ema_residency_conditions_met={2026: False, 2027: True}),
    "X 2027 count -1": student({2026: 100, 2027: -1}, {2026: 5, 2027: 5}),
    "Y 2026 count -1": student({2026: -1, 2027: 115}, {2026: 5, 2027: 2}),
    "Z 80, 30 each year": student(80, {y: 30 for y in YEARS}),
    "AA appeal: 100, 16 paid, 2027 count 116, 1": student({2026: 100, 2027: 116}, {2026: 16, 2027: 1}),
    "AB 2027 weeks only": student(116, {2027: 1}),
    "AC income over 2026": student(116, W11, ema_assessed_income={2026: 30000, 2027: 0}),
}
OVERRIDE = {
    "OA EMA 2026 entered 0": student(116, W11, **{EMA: {2026: 0}}),
    "OB EMA 2026 entered 600": student(100, {2026: 17, 2027: 2}, **{EMA: {2026: 600}}),
    "OC weekly award 2027 entered": student(116, W11, ema_weekly_award={2027: 30}),
}


def build(homes):
    people, groups = {}, {}
    for i, members in enumerate(homes):
        names = [f"p{i}_{j}" for j in range(len(members))]
        people.update(zip(names, copy.deepcopy(members)))
        groups[f"h{i}"] = {"members": names}
    return Simulation(situation={
        "people": people, "benunits": copy.deepcopy(groups), "households": groups})


def values(sim, years=YEARS):
    return np.array([sim.calculate(EMA, y) for y in years])


def attempt(f):
    try:
        return f()
    except Exception as e:  # printed below
        return f"STOP {type(e).__name__} {str(e)[:120]}"


def test_reader():
    out, alone = [], {}
    for name, p in {**SOLO, **OVERRIDE}.items():
        got = attempt(lambda: values(build([[p]]))[:, 0].tolist())
        alone[name] = got
        out.append(f"{name}: {got}")
    for label, names in (("joint", list(SOLO)), ("reversed", list(SOLO)[::-1])):
        got = attempt(lambda: values(build([[SOLO[n]] for n in names])))
        if isinstance(got, str):
            out.append(f"{label}: {got}")
            continue
        bad = [(n, got[:, i].tolist()) for i, n in enumerate(names) if got[:, i].tolist() != alone[n]]
        out.append(f"{label}: differs from alone: {bad}")
    a, b = SOLO["A 116 then 1+1"], SOLO["H 116, 0 then 1"]
    adult = {"age": {2026: 45}, "employment_income": {2026: 18000}}
    out.append(f"two in one home 2026,2027: {attempt(lambda: values(build([[adult, a, b]]), (2026, 2027)).tolist())}")
    two = Simulation(situation={
        "people": {"p": adult, "a": a, "q": adult, "b": b},
        "benunits": {"u": {"members": ["p", "a"]}, "v": {"members": ["q", "b"]}},
        "households": {"h": {"members": ["p", "a", "q", "b"]}}})
    out.append(f"two families in one home: {attempt(lambda: values(two, (2026, 2027)).tolist())}")
    plain = copy.deepcopy(a)
    plain["ema_payable_weeks"] = {2026: 0, 2027: 0}
    s, t = build([[adult, a]]), build([[adult, plain]])
    for v in ("household_net_income", "hbai_household_net_income", "gov_spending", "household_benefits"):
        out.append(f"{v} from EMA 2026,2027: {[round(float(s.calculate(v, y).sum() - t.calculate(v, y).sum()), 2) for y in (2026, 2027)]}")
    out.append(f"April 2027 month: {attempt(lambda: s.calculate(EMA, '2027-04').tolist())}")
    # Random households against hand rules, one simulation of 400 homes.
    rng, homes, rule, old, consistent = random.Random(7), [], [], [], []
    for _ in range(400):
        p, w1, w2 = rng.choice([0, 60, 90, 110, 115, 116, 117]), rng.randint(0, 30), rng.randint(0, 30)
        paid = min(w1, max(0, 117 - p))
        later = rng.choice([None, p, p + paid, p + paid + rng.randint(0, 3)])
        ok = rng.random() < 0.5
        if ok and later is not None:
            later = max(later, p + paid)
        true = max(p + paid, later or 0)
        if ok:
            w1, w2 = paid, min(w2, max(0, 117 - true))
        homes.append([student({2026: p} if later is None else {2026: p, 2027: later}, {2026: w1, 2027: w2})])
        rule.append(30 * min(w2, max(0, 117 - true)))
        old.append(30 * min(w2, max(0, 117 - (p if later is None else later))))
        consistent.append(ok)
    got = values(build(homes), (2026, 2027))[1]
    rule, old, ok = np.array(rule), np.array(old), np.array(consistent)
    out.append(f"random 400: differ from rule {int((got != rule).sum())}, of them entered by the inputs' text {int(((got != rule) & ok).sum())}; largest {float(np.abs(got - rule).max())}; below rule {int((got < rule).sum())}; differ from main's sum {int((got != old).sum())}; by the text {int(ok.sum())}")
    raise AssertionError("\n".join("DIAG " + o for o in out))
