"""Made-up tables of four people, each living alone, over three years.

Person k is in benefit unit 50 - 10k and household 100k, so benefit units sort
the other way round from people. A throwaway file: it asserts no amounts.
"""

import json
import os

try:
    import pytest
except ImportError:  # reading the cases without pytest
    pytest = None

YEARS = (2024, 2025, 2026)
WD = "lifetime_isa_withdrawals"
HOME = "lifetime_isa_withdrawals_towards_first_home"
BABIES = "best_start_expected_babies"
PREG = "best_start_pregnancy_weeks"
FOOD = "best_start_foods_pregnancy_paid_weeks"
CONF = "uc_is_in_pregnancy_or_post_confinement_period"
CHARGE = "lifetime_isa_withdrawal_charge"
BABY_PAYMENT = "best_start_pregnancy_and_baby_payment"
# value a, value b, nothing
VALUES = {
    WD: (20_000.0, 8_000.0, 0.0),
    HOME: (12_000.0, 5_000.0, 0.0),
    BABIES: (3, 2, 1),
    PREG: (30, 26, 0),
    FOOD: (28, 10, 0),
    CONF: (True, True, False),
}
RESULT = {
    WD: CHARGE,
    HOME: CHARGE,
    BABIES: BABY_PAYMENT,
    PREG: BABY_PAYMENT,
    FOOD: "best_start_foods",
    CONF: "universal_credit",
}
# Which person has which value in which year. Person 9 is a stranger.
FACTS = {
    2024: {1: "a"},
    2025: {2: "b", 4: "a", 9: "a"},
    2026: {3: "a", 2: "b"},
}
SAME = [1, 2, 3, 4]
# layout: (the people listed in each year, years whose identifiers are given,
# whether benefit units and households are given each year too)
LAYOUTS = {
    "same-order": ({2025: SAME, 2026: SAME}, (2024, 2025, 2026), True),
    "other-order": ({2025: [3, 1, 4, 2], 2026: [4, 3, 2, 1]}, YEARS, True),
    "no-ids-later": ({2025: SAME, 2026: SAME}, (2024,), True),
    "no-ids-one-year": ({2025: SAME, 2026: [4, 3, 2, 1]}, (2024, 2026), True),
    "one-replaced": ({2025: [3, 1, 9, 2], 2026: [2, 3, 4, 1]}, YEARS, True),
    "people-only": ({2025: [3, 1, 4, 2], 2026: [4, 3, 2, 1]}, YEARS, False),
    "large-ids": ({2025: [3, 1, 4, 2], 2026: [4, 3, 2, 1]}, YEARS, True),
    "months": ({2025: [3, 1, 4, 2], 2026: [4, 3, 2, 1]}, YEARS, True),
    "last-year-first": ({2025: [3, 1, 4, 2], 2026: SAME}, (2026, 2025, 2024), True),
    "later-years-only": ({2025: [3, 1, 4, 2], 2026: [4, 3, 2, 1]}, YEARS, True),
    "one-later-year-only": ({2025: [3, 1, 4, 2], 2026: [4, 3, 2, 1]}, YEARS, True),
}


def value(name, person, year):
    return VALUES[name]["ab-".index(FACTS[year].get(person, "-"))]


def other_facts(name):
    """Facts that hold in every year, the same for each person."""
    person = {"age": 30}
    benunit = {"would_claim_uc": True}
    household = {
        "household_weight": 1.0,
        "region": "WALES" if name in (WD, HOME, CONF) else "SCOTLAND",
        "council_tax": 0.0,
        "rent": 0.0,
        "tenure_type": "OWNED_OUTRIGHT",
    }
    if name == HOME:
        person |= {
            "lifetime_isa_first_time_buyer": True,
            "lifetime_isa_months_since_first_payment": 24,
        }
        household |= {
            "main_residential_property_purchased": 240_000.0,
            "main_residential_property_purchased_is_in_uk": True,
            "main_residential_property_purchased_with_mortgage": True,
        }
    if name == CONF:
        person |= {
            "self_employment_income": 4_000.0,
            "hours_worked": 1_900.0,
            "employment_status": "FT_SELF_EMPLOYED",
        }
    return person, benunit, household


def core_data(name, layout):
    listed, given, groups = LAYOUTS[layout]
    listed = {2024: SAME, **listed}
    add = 2**33 if layout == "large-ids" else 0
    data = {}
    ids = {
        "person_id": lambda k: add + k,
        "person_benunit_id": lambda k: add + 50 - 10 * k,
        "person_household_id": lambda k: add + 100 * k,
        "benunit_id": lambda k: add + 50 - 10 * k,
        "household_id": lambda k: add + 100 * k,
    }
    first = given[0]
    for column, identify in ids.items():
        years = given if groups or column == "person_id" else given[:1]
        data[column] = {str(y): [identify(k) for k in listed[y]] for y in years}
    for table in other_facts(name):
        for column, fact in table.items():
            data[column] = {str(first): [fact] * 4}
    # The other one-off facts that the payment needs, in every year.
    needed = {HOME: (WD, 20_000.0), BABIES: (PREG, 26)}.get(name)
    if needed:
        data[needed[0]] = {str(y): [needed[1]] * 4 for y in YEARS}
    reported = {"later-years-only": (2025, 2026), "one-later-year-only": (2025,)}
    data[name] = {}
    for year in reported.get(layout, YEARS):
        # Without the benefit units' identifiers their rows are in the first
        # year's order.
        order = listed[year]
        if name == BABIES and not groups:
            order = SAME
        key = f"{year}-05" if layout == "months" and year > 2024 else str(year)
        data[name][key] = [value(name, k, year) for k in order]
    return data


def core_simulation(name, layout):
    from policyengine_core.data import Dataset

    from policyengine_uk import Simulation

    class MadeUp(Dataset):
        def __init__(self):
            pass

        def load_dataset(self):
            return core_data(name, layout)

    return Simulation(dataset=MadeUp())


def yearly(name, year, order, with_fact=True):
    import pandas as pd

    from policyengine_uk.data import UKSingleYearDataset

    person, benunit, household = other_facts(name)
    needed = {HOME: (WD, 20_000.0), BABIES: (PREG, 26)}.get(name)
    person = {
        "person_id": order,
        "person_benunit_id": [50 - 10 * k for k in order],
        "person_household_id": [100 * k for k in order],
        **{column: [fact] * len(order) for column, fact in person.items()},
    }
    if needed:
        person[needed[0]] = [needed[1]] * len(order)
    benunit = {
        "benunit_id": [50 - 10 * k for k in order],
        **{column: [fact] * len(order) for column, fact in benunit.items()},
    }
    household = {
        "household_id": [100 * k for k in order],
        **{column: [fact] * len(order) for column, fact in household.items()},
    }
    if with_fact:
        table = benunit if name == BABIES else person
        table[name] = [value(name, k, year) for k in order]
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame(benunit),
        household=pd.DataFrame(household),
        fiscal_year=year,
    )


def uk_simulation(name, layout):
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset

    if layout == "single-year":
        return Simulation(dataset=yearly(name, 2024, SAME))
    orders = {2024: SAME, 2025: [3, 1, 4, 2], 2026: [4, 3, 2, 1]}
    if layout == "uk-one-gone":
        orders[2025] = [3, 1, 2]
    skipped = {
        "uk-fact-in-2025-only": (2024, 2026),
        "uk-fact-in-2024-only": (2025, 2026),
    }
    tables = [
        yearly(name, year, order, year not in skipped.get(layout, ()))
        for year, order in orders.items()
    ]
    return Simulation(dataset=UKMultiYearDataset(datasets=tables))


UK_LAYOUTS = (
    "single-year",
    "uk-other-order",
    "uk-one-gone",
    "uk-fact-in-2025-only",
    "uk-fact-in-2024-only",
)


def shown(values):
    return [round(float(value), 2) for value in values]


if pytest:
    pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

    @pytest.mark.parametrize("name", list(VALUES))
    @pytest.mark.parametrize("layout", [*LAYOUTS, *UK_LAYOUTS])
    def test_tables(layout, name):
        make = core_simulation if layout in LAYOUTS else uk_simulation
        found = {}
        try:
            simulation = make(name, layout)
            ask = [name, RESULT[name], "household_net_income"]
            ask += ["self_employment_income"] if name == CONF else []
            for year in YEARS:
                for variable in ask:
                    values = simulation.calculate(variable, year)
                    found[f"{variable}@{year}"] = shown(values)
        except Exception as error:
            found["error"] = f"{type(error).__name__}: {error}"[:300]
        os.makedirs("/tmp/open3291", exist_ok=True)
        with open(f"/tmp/open3291/c_{layout}_{name}.json", "w") as file:
            json.dump({f"c/{layout}/{name}": found}, file)
