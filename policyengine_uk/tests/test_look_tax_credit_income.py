import subprocess
import sys
import time
from fractions import Fraction as F

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.utils.exact_parts import exact_from_parts
from policyengine_uk.utils.single_precision import exact_amount

INCOME = "tax_credits_current_year_income"
CHILD = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
WORKING = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"
NATIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def pair(a, b, year, award):
    return {
        "people": {
            "a": {"age": {year: 40}, "is_benunit_head": {year: True}, **{k: {year: v} for k, v in a.items()}},
            "b": {"age": {year: 40}, **{k: {year: v} for k, v in b.items()}},
            "c": {"age": {year: 2}},
        },
        "benunits": {"f": {"members": ["a", "b", "c"], "is_married": {year: True}, award: {year: 1}}},
        "households": {"h": {"members": ["a", "b", "c"]}},
    }


def test_show_report_couples():
    lines = []
    for pays in ((43_095.12, 43_095.12, 2_000.08, 33_000.04), (43_095.02, 43_095.03, 2_000.01, 33_000.01)):
        for year, award, name in ((2017, "working_tax_credit", WORKING), (2024, "child_tax_credit", CHILD)):
            who = [
                {"employment_income": p, "employee_pension_contributions_reported": pays[2], "personal_pension_contributions": pays[3]}
                for p in pays[:2]
            ]
            sim = Simulation(situation=pair(*who, year, award))
            stored = np.asarray(sim.calculate("pension_contributions", year)).astype(float).tolist()
            lines.append(f"{year} {pays} income {float(sim.calculate(INCOME, year)[0])!r} {name[:14]} {sim.calculate(name, year)[0]} stored {stored}")
    for pay, extra in (
        (10_000, {}), (10_000, {"other_investment_income": 1_000}), (10_000, {"personal_pension_contributions": 1_000}),
        (13_000, {}), (13_000, {"gift_aid": 80}), (10_000, {"statutory_sick_pay": 1_000}),
        (10_000, {"statutory_sick_pay": 1_000, "personal_pension_contributions": 1_000}),
        (20_000, {"payroll_giving": 700, "other_investment_income": 800, "personal_pension_contributions": 1_000, "gift_aid": 80}),
    ):
        y = 2024
        sim = Simulation(situation={
            "people": {"a": {"age": {y: 60}, "weekly_hours": {y: 16}, "working_tax_credit_reported": {y: 1}, "employment_income": {y: pay}, **{k: {y: v} for k, v in extra.items()}}},
            "benunits": {"f": {"members": ["a"], "would_claim_uc": {y: False}}},
            "households": {"h": {"members": ["a"]}},
        })
        lines.append(f"{pay} {extra} income {float(sim.calculate(INCOME, y)[0])} wtc pre {float(sim.calculate('working_tax_credit_pre_minimum', y)[0]) if 'working_tax_credit_pre_minimum' in sim.tax_benefit_system.variables else None} wtc {float(sim.calculate('working_tax_credit', y)[0])}")
    raise AssertionError("SHOW\n" + "\n".join(lines))


# An independent check: other inputs (totals entered as well as parts), a child
# and another adult with money of their own, four nations, exact fractions.
SIGNED = {"property_income": (-5_000, 30_000)}
RANGES = {
    "state_pension": (0, 12_000), "widowed_parents_allowance_reported": (0, 6_000), "private_pension_income": (0, 20_000),
    "savings_interest_income": (0, 9_000), "other_investment_income": (0, 20_000), "dividend_income": (0, 20_000),
    "property_income": (-5_000, 30_000), "property_finance_costs": (0, 35_000), "rent_from_boarders_and_lodgers": (0, 12_000),
    "sublet_income": (0, 12_000), "employment_income_before_lsr": (0, 60_000), "statutory_sick_pay": (0, 6_000),
    "self_employment_income": (0, 60_000), "incapacity_benefit_reported": (0, 6_000), "esa_contrib_reported": (0, 6_000),
    "miscellaneous_income": (0, 20_000), "carers_allowance": (0, 4_000), "payroll_giving": (0, 3_000), "trading_loss": (0, 30_000),
    "employee_pension_contributions_reported": (0, 30_000), "personal_pension_contributions": (0, 40_000), "gift_aid": (0, 20_000),
}
N = 600


def exact_income(d, mine):
    """Fractions of a pound for one family; d maps names to pence by person."""
    def s(name):
        return F(sum(int(d[name][i]) for i in mine), 100)
    one = sum(s(n) for n in ("state_pension", "widowed_parents_allowance_reported", "private_pension_income", "savings_interest_income", "other_investment_income", "dividend_income"))
    for i in mine:
        let, cost = int(d["property_income"][i]), int(d["property_finance_costs"][i])
        one += F(max(let - cost, 0) if let > 0 else let, 100)
        one += F(max(int(d["rent_from_boarders_and_lodgers"][i] + d["sublet_income"][i]) - 750_000, 0), 100)
    one = max(one - 300, F(0))
    two = sum(s(n) for n in ("employment_income_before_lsr", "statutory_sick_pay", "self_employment_income", "incapacity_benefit_reported", "esa_contrib_reported", "miscellaneous_income", "carers_allowance")) - s("payroll_giving")
    off = sum(s(n) for n in ("trading_loss", "employee_pension_contributions_reported", "personal_pension_contributions")) + s("gift_aid") * F(5, 4)
    return one + two - off


@pytest.mark.parametrize("reported", [70, 80])
@pytest.mark.parametrize("year", [2015, 2017, 2020, 2024])
def test_sweep(year, reported):
    rng = np.random.default_rng(77 + year)
    people, benunits, households, mine = {}, {}, {}, []
    for f in range(N):
        names = [f"a{f}"] + ([f"b{f}"] if f % 2 else []) + [f"k{f}"]
        start = len(people)
        for n in names:
            people[n] = {"age": {year: 3 if n[0] == "k" else reported}, "is_benunit_head": {year: n[0] == "a"}}
        people[f"o{f}"] = {"age": {year: 50}, "is_benunit_head": {year: True}}
        mine.append(list(range(start, start + 1 + f % 2)))
        award = "child_tax_credit" if f % 4 < 2 else "working_tax_credit"
        benunits[f"f{f}"] = {"members": names, "is_married": {year: bool(f % 2)}, "child_tax_credit": {year: float(f % 4 < 2)}, "working_tax_credit": {year: float(f % 4 >= 2)}}
        benunits[f"z{f}"] = {"members": [f"o{f}"], "is_married": {year: False}}
        households[f"h{f}"] = {"members": [*names, f"o{f}"], "region": {year: NATIONS[f % 4]}}
    sim = Simulation(situation={"people": people, "benunits": benunits, "households": households})
    count = len(people)
    d = {}
    for name, (low, high) in RANGES.items():
        d[name] = rng.integers(low * 100, high * 100, count) * (rng.random(count) < 0.4)
    # Bring each family to 16,190 within two pence with pay or a contribution.
    want = []
    for f, ids in enumerate(mine):
        aim = 1_619_000 + int(rng.integers(-2, 3))
        gap = F(aim, 100) - exact_income(d, ids)
        pence = int(gap * 100)  # towards zero; gift aid leaves quarters
        i = ids[-1]
        if pence >= 0:
            take = min(pence, 13_000_000 - int(d["employment_income_before_lsr"][i]))
            d["employment_income_before_lsr"][i] += take
        else:
            take = min(-pence, 13_000_000 - int(d["personal_pension_contributions"][i]))
            d["personal_pension_contributions"][i] += take
        want.append(max(exact_income(d, ids), F(0)))
    for name, pence in d.items():
        if reported and name == "state_pension":
            name = "state_pension_reported"
        sim.set_input(name, year, pence / 100)
    sim.set_input("rent_a_room_limit", year, np.full(count, 7_500.0))
    income = np.asarray(sim.calculate(INCOME, year))[::2]
    expected = np.array([float(w) for w in want])
    bad = np.flatnonzero(income != expected.astype(np.float32))
    near = [w for w in want if abs(w - 16_190) <= F(3, 100)]
    child = np.asarray(sim.calculate(CHILD, year))[::2]
    working = np.asarray(sim.calculate(WORKING, year))[::2]
    wrong = []
    for f, w in enumerate(want):
        if (w * 100).denominator != 1:
            continue
        got = child[f] if f % 4 < 2 else working[f]
        if bool(got) != (w <= 16_190):
            wrong.append((f, float(w), float(income[f])))
    # Against the formula as it was pushed: never more than storage apart.
    person = sim.persons
    apart = {}
    for name in ("pension_contributions", "employment_income", "state_pension", "gift_aid_grossed_up", "property_income_after_finance_costs", "taxable_rent_a_room_income"):
        a = exact_from_parts(person, name, sim.persons.simulation.calculate and __import__("policyengine_core.periods", fromlist=["period"]).period(year))
        b = np.asarray(sim.calculate(name, year)).astype(float)
        apart[name] = float(np.max(np.abs(a - b)))
    penny = [(float(w), float(income[f])) for f, w in enumerate(want) if (w * 100).denominator == 1 and round(float(income[f]) * 100) != w * 100]
    line = f"{year} reported={reported} families {N} near {len(near)} not the 32-bit sum {len(bad)} wrong penny {len(penny)} wrong decision {wrong[:3]} worst {max(abs(float(w) - float(x)) for w, x in zip(want, income)):.5f} pension apart {apart['state_pension']:.5f}"
    assert max(apart.values()) < 0.05, apart
    # What the model makes of each reported pension, the exact sum with that.
    pension = np.asarray(sim.calculate("state_pension", year)).astype(float)
    added = np.round(pension - d["state_pension"] / 100, 2)
    rows = [(i, d["state_pension"][i] / 100, pension[i], float(sim.calculate("state_pension_age_addition", year)[i])) for i in np.flatnonzero(added) if any(i in ids for ids in mine)]
    fixed = {k: np.array(v, copy=True) for k, v in d.items()}
    fixed["state_pension"] = np.round(pension * 100).astype(int)
    left = [(f, float(max(exact_income(fixed, ids), F(0))), float(income[f])) for f, ids in enumerate(mine) if abs(float(max(exact_income(fixed, ids), F(0))) - float(income[f])) > 0.004]
    raise AssertionError(f"SHOW {year} age {reported} reported pension differs from the model's: {rows[:6]} of {len(rows)}; incomes still off once that pension is used: {left[:4]}; without: {len(penny)}")
    assert not wrong and not penny, line
    assert reported or len(bad) == 0, line
    assert len(near) >= N / 2, line
    raise AssertionError("SHOW " + line)


def one(**inputs):
    y = 2024
    return {"people": {"a": {"age": {y: 70}, **{k: {y: v} for k, v in inputs.items()}}}, "benunits": {"f": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}


def old_income(sim, year, name):
    return np.asarray(sim.calculate(name, year)).astype(float)


REFORMS = {
    "none": None,
    "state pension up": {"gov.contrib.cec.state_pension_increase": 0.1},
    "no state pension": {"gov.contrib.abolish_state_pension": True},
    "basic rate": {"gov.hmrc.income_tax.rates.uk[0].rate": 0.25},
    "room": {"gov.hmrc.income_tax.rent_a_room.basic_amount": 1_000},
    "twice": {"gov.hmrc.pensions.pensions_programs": ["personal_pension_contributions", "personal_pension_contributions"]},
    "empty": {"gov.hmrc.pensions.pensions_programs": []},
}
NAMES = ["pension_contributions", "employment_income", "state_pension", "gift_aid_grossed_up", "property_income_after_finance_costs", "taxable_rent_a_room_income", "widowed_parents_allowance", "incapacity_benefit", "basic_income", "carers_allowance"]
PEOPLE = {
    "plain": dict(employment_income=30_000.01, personal_pension_contributions=5_000.02, employee_pension_contributions_reported=1_000.03, gift_aid=100.04, state_pension_reported=9_876.54, property_income=5_000.06, property_finance_costs=100.07, rent_from_boarders_and_lodgers=8_000.08, sublet_income=1_000.09),
    "negative": dict(employment_income=-30_000.01, personal_pension_contributions=-5_000.02, employee_pension_contributions_reported=1_000.03, gift_aid=-100.04, property_income=-5_000.06, property_finance_costs=100.07, sublet_income=-20.01),
    "zero": dict(employment_income=0, personal_pension_contributions=0, gift_aid=0),
    "large": dict(employment_income=5_000_000.01, personal_pension_contributions=200_000.02, employee_pension_contributions_reported=1_000_000.03, gift_aid=3_000_000.04, property_income=900_000.06, property_finance_costs=899_999.07),
    "supplied totals": dict(employment_income=30_000, pension_contributions=77.77, personal_pension_contributions=5_000, state_pension=1_234.56, state_pension_reported=9_000, gift_aid=80, gift_aid_grossed_up=55.55, property_income=50, property_income_after_finance_costs=44.44, taxable_rent_a_room_income=33.33, sublet_income=9_000, rent_a_room_relief=1.11),
    "supplied relief": dict(sublet_income=9_000.01, rent_a_room_relief=1.11),
}


@pytest.mark.parametrize("reform", list(REFORMS))
@pytest.mark.parametrize("who", list(PEOPLE))
def test_never_far_from_the_stored_total(who, reform):
    from policyengine_core.periods import period

    kwargs = {} if REFORMS[reform] is None else {"reform": REFORMS[reform]}
    sim = Simulation(situation=one(**PEOPLE[who]), **kwargs)
    branch = sim.get_branch("b")
    branch.set_input("employment_income", 2024, np.array([12_345.67]))
    cleared = sim.clone()
    cleared.set_input("personal_pension_contributions", 2024, np.array([222.22]))
    seen = {}
    for label, s in (("sim", sim), ("base", sim.baseline), ("clone", sim.clone()), ("branch", branch), ("cleared", cleared)):
        for year in (2024, 2025, 2030):
            for name in NAMES:
                stored = float(np.asarray(s.calculate(name, year))[0])
                exact = float(np.asarray(exact_from_parts(s.persons, name, period(year)) * np.ones(1))[0])
                assert abs(stored - exact) <= max(abs(stored), 1) * 2e-6 + 1e-4 or (who == "large" and abs(stored - exact) < 2), (label, year, name, stored, exact)
                seen[label, year, name] = exact
            s.calculate(INCOME, year)
    if who == "supplied totals":
        assert seen["sim", 2024, "pension_contributions"] == 77.77
        assert seen["cleared", 2024, "pension_contributions"] == 77.77
        assert seen["sim", 2024, "taxable_rent_a_room_income"] == 33.33


def test_traced_and_first_import():
    sim = Simulation(situation=one(**PEOPLE["plain"]), trace=True)
    a = float(sim.calculate(INCOME, 2024)[0])
    assert a == float(Simulation(situation=one(**PEOPLE["plain"])).calculate(INCOME, 2024)[0])
    for module in ("policyengine_uk.utils.exact_parts", "policyengine_uk.variables.gov.dwp.tax_credits_current_year_income"):
        subprocess.run([sys.executable, "-c", f"import {module}"], check=True)


def test_show_speed():
    import pandas as pd
    from policyengine_core.periods import period
    from policyengine_uk.data import UKSingleYearDataset

    n = 100_000
    ids = np.arange(n) + 1
    rng = np.random.default_rng(1)
    person = pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40, "employment_income": rng.random(n) * 50_000, "personal_pension_contributions": rng.random(n) * 5_000, "employee_pension_contributions": rng.random(n) * 5_000, "gift_aid": rng.random(n) * 50})
    data = UKSingleYearDataset(person=person, benunit=pd.DataFrame({"benunit_id": ids}), household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}), fiscal_year=2024)
    sim = Simulation(dataset=data)
    names = [n for n in NAMES if n != "carers_allowance"]
    for name in names:
        sim.calculate(name, 2024)
    t = time.time()
    worst = {}
    for name in names:
        exact = exact_from_parts(sim.persons, name, period(2024))
        worst[name] = float(np.max(np.abs(exact - np.asarray(sim.calculate(name, 2024)).astype(float))))
    t = time.time() - t
    raise AssertionError(f"SHOW speed {t:.2f} s for {len(names)} totals of {n} people\n{worst}")
