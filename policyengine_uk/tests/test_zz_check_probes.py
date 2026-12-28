"""Throwaway: single questions about facts entered for an earlier year."""

import pytest

ADOPTER = "uc_is_adopter_in_first_year"
FOSTER = "uc_is_responsible_foster_parent_of_child_under_one"
START = "uc_is_in_startup_period"
TSTART = "tax_free_childcare_self_employment_start_up_period"
ABSENT = "tax_free_childcare_qualifying_temporary_absence"
YEARS = (2025, 2026)


def every(value, years=YEARS):
    return dict.fromkeys(years, value)


def sim(adults, ages, region="LONDON", unit=None, years=YEARS, child=None, **more):
    from policyengine_uk import Simulation

    y = max(years)
    people = {}
    for k, a in enumerate(adults):
        people[f"a{k}"] = {"age": every(35 - k, years), "hours_worked": every(1820 - 800 * k, years), **a}
    for k, age in enumerate(ages):
        people[f"c{k}"] = {"age": {x: max(0, age - (y - x)) for x in years}, **(child or {})}
    names = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {"b": {"members": names, "would_claim_uc": every(True, years), **(unit or {})}},
            "households": {"h": {"members": names, "region": every(region, years)}},
        },
        **more,
    )


def show(simulation, y=2026, names=("universal_credit", "targeted_childcare_entitlement", "tax_free_childcare", "extended_childcare_entitlement", "cost_of_living_means_tested_payment")):
    return "/".join(f"{float(simulation.calculate(v, y, map_to='household').sum()):.2f}" for v in names)


SIX = {"self_employment_income": every(6000)}
PAY = {"employment_income": every(10000)}


def birth(entry, ages=(2,), extra=None):
    adopter = {**SIX, ADOPTER: entry}
    years = (2022, 2023, 2025, 2026)
    return show(sim([{"employment_income": every(40000, years), ADOPTER: entry}, {"employment_income": every(20000, years)}], ages, years=years, child=extra))


def dataset(entry_year_only=True):
    import pandas as pd
    from policyengine_uk import Microsimulation
    from policyengine_uk.data import UKSingleYearDataset

    person = pd.DataFrame({
        "person_id": [1, 2, 3], "person_benunit_id": [1, 1, 1], "person_household_id": [1, 1, 1],
        "age": [35, 34, 2], "self_employment_income": [6000.0, 0, 0], "employment_income": [0, 10000.0, 0],
        "hours_worked": [1820.0, 1000.0, 0], ADOPTER: [True, False, False],
    })
    data = UKSingleYearDataset(
        person=person, benunit=pd.DataFrame({"benunit_id": [1], "would_claim_uc": [True]}),
        household=pd.DataFrame({"household_id": [1], "region": ["LONDON"], "household_weight": [1.0], "tenure_type": ["OWNED_OUTRIGHT"], "council_tax": [0.0], "rent": [0.0]}),
        fiscal_year=2025,
    )
    s = Microsimulation(dataset=data)
    return " ".join(f"{y}:{float(s.calculate('universal_credit', y).values.sum()):.2f},{s.calculate('uc_is_responsible_carer', y).values.tolist()},{float(s.calculate('targeted_childcare_entitlement', y).values.sum()):.2f}" for y in (2025, 2026, 2027))


def marginal(entry):
    s = sim([{**SIX, ADOPTER: entry}, PAY], [2])
    return s.calculate("marginal_tax_rate", 2026).round(4).tolist()


def reform():
    r = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2025": 0.6}}
    s = sim([{**SIX, ADOPTER: {2025: True}}, PAY], [3], reform=r)
    return show(s) + " base " + show(s.baseline) + " clone " + show(s.clone())


def neutral():
    from policyengine_core.reforms import Reform

    class none(Reform):
        def apply(self):
            self.neutralize_variable(ADOPTER)

    return show(sim([{**SIX, ADOPTER: {2025: True}}, PAY], [2], reform=none))


def set_later():
    s = sim([SIX, PAY], [2])
    first = show(s)
    s.set_input(ADOPTER, 2025, [True, False, False])
    second = show(s)
    s.set_input(ADOPTER, 2025, [False, False, False])
    return f"{first} {second} {show(s)}"


def export():
    s = sim([{**SIX, ADOPTER: {2025: True}}, PAY], [2])
    out = []
    for y in (2025, 2026):
        import warnings
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            from policyengine_uk.data import UKSingleYearDataset
            from policyengine_uk import Microsimulation
            d = UKSingleYearDataset.from_simulation(s, fiscal_year=y)
            m = Microsimulation(dataset=d)
            out.append(f"{y}:{float(m.calculate('universal_credit', y).values.sum()):.2f} warned {sum(ADOPTER in str(x.message) for x in w)}")
    return " ".join(out)


def axes():
    from policyengine_uk import Simulation
    s = Simulation(situation={
        "people": {"a": {"age": every(35), "hours_worked": every(1820), ADOPTER: {2025: True}}, "b": {"age": every(34), "employment_income": every(10000), "hours_worked": every(1000)}, "c": {"age": {2025: 1, 2026: 2}}},
        "benunits": {"u": {"members": ["a", "b", "c"], "would_claim_uc": every(True)}},
        "households": {"h": {"members": ["a", "b", "c"], "region": every("LONDON")}},
        "axes": [[{"name": "self_employment_income", "min": 0, "max": 6000, "count": 3, "period": 2026}]],
    })
    return s.calculate("universal_credit", 2026).round(2).tolist()


def taper(pay, profit, ages, fact=ADOPTER, year=2021, partner_hours=1000):
    years = (year - 1, year)
    return show(sim([{"self_employment_income": every(profit, years), fact: {year - 1: True}}, {"employment_income": every(pay, years), "hours_worked": every(partner_hours, years)}], ages, years=years), year)


def lone(profit, entry, y=2026, age=3, cost=5000, fact=TSTART, uc=False, **kw):
    years = (y - 1, y)
    return show(sim([{"self_employment_income": every(profit, years), fact: entry}], [age], years=years, unit={"would_claim_uc": every(uc, years), "would_claim_tfc": every(True, years), "would_claim_extended_childcare": every(True, years)}, child={"childcare_expenses": every(cost, years)}, **kw), y)


def single(profit, entry, fact=START, **a):
    return show(sim([{"self_employment_income": every(profit), fact: entry, **a}], []))


STUDENT = {"current_education": every("TERTIARY"), "is_in_full_time_education": every(True), "age": every(25)}

CASES = {
    "birth, adopter 2022, nothing later, child 2": lambda: birth({2022: True}),
    "birth, adopter 2022, false from 2023": lambda: birth({2022: True, 2023: False, 2025: False, 2026: False}),
    "birth, false, NO entered": lambda: birth({2022: True, 2023: False, 2025: False, 2026: False}, extra={"child_left_care_status": {2026: "NO"}}),
    "adopted 2025 child 2, false 2026": lambda: birth({2025: True, 2026: False}),
    "month 2025-10": lambda: show(sim([{**SIX, ADOPTER: {"2025-10": True}}, PAY], [2])),
    "months 2025-10:4": lambda: show(sim([{**SIX, ADOPTER: {"month:2025-10:4": True}}, PAY], [2])),
    "two years 2024": lambda: show(sim([{**SIX, ADOPTER: {"year:2024:2": True}}, PAY], [2])),
    "three years 2024": lambda: show(sim([{**SIX, ADOPTER: {"year:2024:3": True}}, PAY], [2])),
    "eternity": lambda: show(sim([{**SIX, ADOPTER: {"ETERNITY": True}}, PAY], [2])),
    "plain 2025": lambda: show(sim([{**SIX, ADOPTER: {2025: True}}, PAY], [2])),
    "plain 2025, child 3": lambda: show(sim([{**SIX, ADOPTER: {2025: True}}, PAY], [3])),
    "future entry 2027": lambda: show(sim([{**SIX, ADOPTER: {2027: True}}, PAY], [2])),
    "both partners in turn": lambda: show(sim([{**SIX, ADOPTER: {2024: True}}, {**PAY, FOSTER: {2025: True}}], [2])),
    "marginal": lambda: marginal({2025: True}),
    "reform": reform,
    "neutral": neutral,
    "set later": set_later,
    "axes": axes,
    "dataset": dataset,
    "export": export,
    "taper 8000": lambda: taper(8000, 6000, [3]),
    "taper 16000 two children": lambda: taper(16000, 7000, [3, 3]),
    "taper 20000 profit 7400": lambda: taper(20000, 7400, [3, 3]),
    "taper single 7400": lambda: show(sim([{"self_employment_income": every(7400, (2020, 2021)), ADOPTER: {2020: True}}], [3], years=(2020, 2021)), 2021),
    "one household": lambda: single(4000, {2025: True}),
    "one household, both": lambda: single(4000, {2025: True, 2026: True}),
    "one pound": lambda: single(1, {2025: True}),
    "one pound, both": lambda: single(1, {2025: True, 2026: True}),
    "zero": lambda: single(0, {2025: True}),
    "zero, gainful": lambda: single(0, {2025: True}, uc_is_in_gainful_self_employment=every(True)),
    "loss": lambda: single(-5000, {2025: True}),
    "student foster": lambda: show(sim([{FOSTER: {2025: True}, **STUDENT}], [])),
    "student foster both": lambda: show(sim([{FOSTER: every(True), **STUDENT}], [])),
    "student foster goes on": lambda: show(sim([{FOSTER: {2025: True}, "uc_is_foster_parent_or_new_friend_or_family_carer": {2026: True}, **STUDENT}], [])),
    "lone parent": lambda: lone(4000, {2025: True}),
    "lone parent both": lambda: lone(4000, {2025: True, 2026: True}),
    "lone parent Wales": lambda: lone(4000, {2025: True}, region="WALES"),
    "lone parent claims UC": lambda: lone(4000, {2025: True}, uc=True),
    "lone parent claims UC both": lambda: lone(4000, {2025: True, 2026: True}, uc=True),
    "2023 ended": lambda: show(sim([{"self_employment_income": every(1, (2022, 2023)), START: {2022: True}}], [], years=(2022, 2023)), 2023),
    "2023 February entered": lambda: show(sim([{"self_employment_income": every(1, (2022, 2023)), START: {2022: True}}], [], years=(2022, 2023), unit={"cost_of_living_payment_february_2023_award": {2023: "HAD_AWARD"}}), 2023),
    "scotland child payment": lambda: show(sim([{"self_employment_income": every(4000), START: {2025: True}}], [8], region="SCOTLAND"), names=("universal_credit", "scottish_child_payment", "warm_home_discount")),
    "start 2018 in 2019-2022": lambda: " ".join(str(sim([{"self_employment_income": every(4000, range(2018, 2023)), START: {2018: True}}], [], years=range(2018, 2023)).calculate("universal_credit", y).round(2).tolist()) for y in range(2019, 2023)),
}


def answers(part):
    lines = []
    for n, (name, case) in enumerate(CASES.items()):
        if n % 3 != part:
            continue
        try:
            lines.append(f"P {name}: {case()}")
        except Exception as error:
            lines.append(f"P {name}: STOPS {type(error).__name__} {str(error)[:200]}")
    pytest.fail("\n".join(["probes", *lines]), pytrace=False)


def test_probes_0():
    answers(0)


def test_probes_1():
    answers(1)


def test_probes_2():
    answers(2)
