"""Throwaway: nominations in turn, a child born after an adoption, exports."""

import warnings

import pytest

from policyengine_uk.tests.test_state_pension_components import year_dataset

A = "uc_is_adopter_in_first_year"
F = "uc_is_responsible_foster_parent_of_child_under_one"
N = "uc_is_responsible_carer"
YEARS = (2023, 2024, 2025, 2026)
NAMES = ("universal_credit", "targeted_childcare_entitlement", "tax_free_childcare", "extended_childcare_entitlement")


def every(value):
    return dict.fromkeys(YEARS, value)


def couple(one, two, ages=(2,), region="LONDON", child=None):
    from policyengine_uk import Simulation

    people = {"one": {"age": every(35), **one}, "two": {"age": every(33), **two}}
    for k, age in enumerate(ages):
        people[f"c{k}"] = {"age": {y: max(0, age - (2026 - y)) for y in YEARS}, **(child or {})}
    names = list(people)
    return Simulation(situation={
        "people": people,
        "benunits": {"b": {"members": names, "would_claim_uc": every(True)}},
        "households": {"h": {"members": names, "region": every(region)}},
    })


def show(s, y=2026):
    cells = "/".join(f"{float(s.calculate(v, y, map_to='household').sum()):.2f}" for v in NAMES)
    return f"{cells} carer {s.calculate(N, y).astype(int).tolist()[:2]}"


# The second partner trades 35 hours a week; the first works fewer hours for pay.
PAY = {"employment_income": every(10000), "hours_worked": every(600)}
TRADER = {"self_employment_income": every(6000), "hours_worked": every(1820)}


def turn(first, second, ages=(2,), **kw):
    return show(couple({**PAY, **first}, {**TRADER, **second}, ages, **kw))


def born(entry, later=None, age=2, region="LONDON", pay=50000):
    return show(couple({"hours_worked": every(0), A: entry}, {"employment_income": every(pay), "hours_worked": every(1820)}, (age,), region=region, child=later))


def exported(entry):
    from policyengine_uk import Microsimulation
    from policyengine_uk.data import UKSingleYearDataset

    people = [{"age": 35, "male": True, "months": 0, "weekly": 0}] * 2
    s = Microsimulation(dataset=year_dataset(people, 2025))
    s.set_input(A, entry, [True, False])
    out = []
    for y in (2025, 2026):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            d = UKSingleYearDataset.from_simulation(s, y)
        m = Microsimulation(dataset=d)
        out.append(f"{y}: column {A in d.person.columns} {m.calculate(A, y).values.tolist()} warned {sum(A in str(w.message) for w in caught)}")
    return "; ".join(out)


CASES = {
    "A then B, both adopt": lambda: turn({A: {2024: True}}, {A: {2025: True}}),
    "A then B, child 3": lambda: turn({A: {2024: True}}, {A: {2025: True}}, (3,)),
    "A then B, two children": lambda: turn({A: {2024: True}}, {A: {2025: True}}, (2, 4)),
    "A fosters then B adopts": lambda: turn({F: {2024: True}}, {A: {2025: True}}),
    "A adopts then B fosters": lambda: turn({A: {2024: True}}, {F: {2025: True}}),
    "A then B, Scotland": lambda: turn({A: {2024: True}}, {A: {2025: True}}, region="SCOTLAND"),
    "A then B, Northern Ireland": lambda: turn({A: {2024: True}}, {A: {2025: True}}, region="NORTHERN_IRELAND"),
    "B only": lambda: turn({}, {A: {2025: True}}),
    "B entered as nominee 2026": lambda: turn({A: {2024: True}, N: {2026: False}}, {A: {2025: True}, N: {2026: True}}),
    "A then B in 2026": lambda: turn({A: {2024: True}}, {A: {2026: True}}),
    "A 2024, B nominee entered 2025 only": lambda: turn({A: {2024: True}, N: {2025: False}}, {N: {2025: True}}),
    "A 2024, B nominee entered 2025 only, in 2025": lambda: show(couple({**PAY, A: {2024: True}, N: {2025: False}}, {**TRADER, N: {2025: True}}, (2,)), 2025),
    "born after, adopted 2023, nothing later": lambda: born({2023: True}),
    "born after, adopted 2023, false later": lambda: born({2023: True, 2024: False, 2025: False, 2026: False}),
    "born after, false later, NO": lambda: born({2023: True, 2024: False, 2025: False, 2026: False}, {"child_left_care_status": {2026: "NO"}}),
    "born after, false later, child 3 of 2023": lambda: born({2023: True, 2024: False, 2025: False, 2026: False}, age=3),
    "born after, false later, no pay": lambda: born({2023: True, 2024: False, 2025: False, 2026: False}, pay=0),
    "adopted 2025 aged 1, false 2026": lambda: born({2025: True, 2026: False}),
    "nobody adopts": lambda: born({}),
    "export 2025": lambda: exported(2025),
}


def test_more():
    lines = []
    for name, case in CASES.items():
        try:
            lines.append(f"P {name}: {case()}")
        except Exception as error:
            lines.append(f"P {name}: STOPS {type(error).__name__} {str(error)[:200]}")
    pytest.fail("\n".join(["probes", *lines]), pytrace=False)
