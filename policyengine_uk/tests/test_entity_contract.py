"""Each year's rows name their people and groups by identifier.

A multi-year dataset holds the same people, benefit units and households in
every year, but its tables need not list them in the same order. These
regressions, ported from PolicyEngine/policyengine-uk#3010 (rounds 19 to 22
and 71 to 73), list a later year's rows in another order, with integer
identifiers, and check that uprating, the loader, the frozen-assumptions reset
and the ISA carry-forward each read every record's own values.
"""

import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating
from policyengine_uk.data.isa_income import LEGACY_CONTRACT
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.system import system

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Household 1 is in Scotland and household 2 in Northern Ireland, each with
# one person and one benefit unit sharing its identifier.
REGIONS = {1: "SCOTLAND", 2: "NORTHERN_IRELAND"}


def council_tax_year(year, households, bills, reductions=None):
    """One year of one-person households, listed in ``households``' order,
    with each household's bill and each person's reported reduction."""
    person = pd.DataFrame(
        {
            "person_id": households,
            "person_benunit_id": households,
            "person_household_id": households,
            "age": 32,
        }
    )
    if reductions is not None:
        person["council_tax_benefit_reported"] = reductions
    return UKSingleYearDataset(
        fiscal_year=year,
        person=person,
        benunit=pd.DataFrame({"benunit_id": households}),
        household=pd.DataFrame(
            {
                "household_id": households,
                "household_weight": 1.0,
                "region": [REGIONS[household] for household in households],
                "council_tax": bills,
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
            }
        ),
    )


def council_tax_dataset(later_households, bills, reductions=None):
    """2025 in identifier order, and 2026 in ``later_households``' order,
    with the same bill and reduction for each household in both years."""

    def in_order(values, households):
        return None if values is None else [values[h] for h in households]

    return UKMultiYearDataset(
        datasets=[
            council_tax_year(
                2025, [1, 2], in_order(bills, [1, 2]), in_order(reductions, [1, 2])
            ),
            council_tax_year(
                2026,
                list(later_households),
                in_order(bills, later_households),
                in_order(reductions, later_households),
            ),
        ]
    )


def test_uprating_grows_each_households_own_council_tax():
    """Round 19 #2 and round 20 #3: uprating a dataset whose 2026 household
    rows are in reverse order gives each household its own bill. Main
    multiplied the 2025 bills by row position, so household 2, which has no
    bill, took household 1's."""
    bills = {1: 2_400.0, 2: 0.0}

    def uprated(later_households):
        projected = apply_uprating(
            council_tax_dataset(later_households, bills), system.parameters
        )
        return projected[2026].household.set_index("household_id")["council_tax"]

    forward = uprated([1, 2])
    reverse = uprated([2, 1])
    assert reverse.loc[1] == pytest.approx(forward.loc[1])
    assert reverse.loc[2] == pytest.approx(0.0)


def test_loading_an_uprated_dataset_keeps_each_households_council_tax():
    """Round 21 #3: a simulation of an uprated dataset whose 2026 rows are in
    reverse order gives each household the council tax, less its reported
    reduction, that it has with its rows in order."""
    bills = {1: 2_000.0, 2: 1_000.0}
    reductions = {1: 900.0, 2: 100.0}

    def simulated(later_households):
        dataset = apply_uprating(
            council_tax_dataset(later_households, bills, reductions),
            system.parameters,
        )
        sim = Microsimulation(dataset=dataset)
        return sim.calculate("council_tax_less_benefit", 2026).tolist()

    assert simulated([2, 1]) == pytest.approx(simulated([1, 2]))


def reversed_people_dataset():
    """People 1 and 2 in 2025, listed in reverse order in 2026, each in a
    household and benefit unit sharing their identifier."""

    def year(fiscal_year, people, ages, earnings):
        return UKSingleYearDataset(
            fiscal_year=fiscal_year,
            person=pd.DataFrame(
                {
                    "person_id": people,
                    "person_benunit_id": people,
                    "person_household_id": people,
                    "age": ages,
                    "employment_income": earnings,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": people}),
            household=pd.DataFrame(
                {
                    "household_id": people,
                    "household_weight": 1.0,
                    "region": "LONDON",
                    "council_tax": 0.0,
                    "rent": 0.0,
                    "tenure_type": "OWNED_OUTRIGHT",
                }
            ),
        )

    return UKMultiYearDataset(
        datasets=[
            year(2025, [1, 2], [30, 60], [20_000.0, 50_000.0]),
            year(2026, [2, 1], [60, 30], [55_000.0, 22_000.0]),
        ]
    )


def test_loader_reads_each_persons_own_row_in_every_year():
    """Round 21 #3, without uprating: the loader takes each 2026 value from
    that person's own row. Main stored person rows by position, so person 1
    took person 2's 2026 age and earnings."""
    sim = Simulation(dataset=reversed_people_dataset())

    assert sim.calculate("person_id", 2026).tolist() == [1, 2]
    assert sim.calculate("age", 2026).tolist() == [30, 60]
    assert sim.calculate("employment_income", 2026).tolist() == [22_000, 55_000]


def test_frozen_assumptions_reset_each_persons_own_values():
    """Round 22 #2: with economic assumptions frozen, each person's 2026
    earnings are their own 2025 earnings, and their other 2026 inputs stay
    their own."""
    sim = Simulation(
        dataset=reversed_people_dataset(), scenario=no_economic_assumptions
    )

    assert sim.calculate("employment_income", 2026).tolist() == [20_000, 50_000]
    assert sim.calculate("age", 2026).tolist() == [30, 60]


def reversed_2025(reverse_groups):
    """2024 in identifier order, and 2025 with its person rows (and, with
    ``reverse_groups``, its group rows) in reverse order. The 2025 amounts
    are placeholders that uprating replaces."""

    def year(fiscal_year, people, groups, earnings, savings, residence):
        return UKSingleYearDataset(
            fiscal_year=fiscal_year,
            person=pd.DataFrame(
                {
                    "person_id": people,
                    "person_benunit_id": people,
                    "person_household_id": people,
                    "age": 35,
                    "employment_income": earnings,
                    "savings_interest_income": savings,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": groups}),
            household=pd.DataFrame(
                {
                    "household_id": groups,
                    "household_weight": 1.0,
                    "region": "LONDON",
                    "council_tax": 1_500.0,
                    "rent": 0.0,
                    "tenure_type": "OWNED_OUTRIGHT",
                    "main_residence_value": residence,
                }
            ),
        )

    return UKMultiYearDataset(
        datasets=[
            year(
                2024,
                [1, 2],
                [1, 2],
                [50_000.0, 20_000.0],
                [5_000.0, 200.0],
                [500_000.0, 100_000.0],
            ),
            year(
                2025,
                [2, 1],
                [2, 1] if reverse_groups else [1, 2],
                [1.0, 1.0],
                [1.0, 1.0],
                [1.0, 1.0],
            ),
        ]
    )


def assert_uprated_by_identifier(dataset):
    """Each 2025 amount grew from the same person's or household's 2024
    amount."""
    person = dataset[2025].person.set_index("person_id")
    household = dataset[2025].household.set_index("household_id")
    assert person.loc[1, "employment_income"] > 50_000
    assert person.loc[2, "employment_income"] < 25_000
    assert person.loc[1, "savings_interest_income"] > 4_000
    assert person.loc[2, "savings_interest_income"] < 500
    assert household.loc[1, "main_residence_value"] > 400_000
    assert household.loc[2, "main_residence_value"] < 200_000


@pytest.mark.parametrize("reverse_groups", [False, True])
def test_uprating_grows_each_records_own_amounts(reverse_groups):
    """Round 71 P0 #4 (person rows reversed) and round 72 P0 #4 (every
    table reversed). Main grew the 2024 amounts by row position, so person 1
    took person 2's earnings and savings."""
    dataset = apply_uprating(reversed_2025(reverse_groups), system.parameters)

    assert_uprated_by_identifier(dataset)


@pytest.mark.parametrize("reverse_groups", [False, True])
def test_uprating_a_loaded_dataset_in_place_grows_each_records_own_amounts(
    reverse_groups,
):
    """Rounds 71 and 72 as they ran: uprate, in place, the dataset a
    simulation loaded."""
    sim = Simulation(dataset=reversed_2025(reverse_groups))

    dataset = apply_uprating(sim.dataset, system.parameters, copy=False)

    assert_uprated_by_identifier(dataset)


def test_isa_carry_forward_follows_each_person():
    """Round 73 P0 #2: a legacy gross dataset whose 2025 person rows have no
    ISA column and are in reverse order carries each person's own 2024 ISA
    interest into 2025, so each person pays the income tax they pay with
    their rows in order."""

    def tables():
        return {
            "person": pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_benunit_id": [1, 2],
                    "person_household_id": [1, 2],
                    "age": [35, 35],
                    "employment_income": [50_000.0, 50_000.0],
                    "savings_interest_income": [3_000.0, 5_000.0],
                }
            ),
            "benunit": pd.DataFrame({"benunit_id": [1, 2]}),
            "household": pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "household_weight": [1.0, 1.0],
                    "region": ["LONDON", "LONDON"],
                    "council_tax": [1_500.0, 1_500.0],
                    "rent": [0.0, 0.0],
                    "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                }
            ),
        }

    def income_tax_by_person(reverse):
        first = tables()
        first["person"]["individual_savings_account_interest_income"] = [
            500.0,
            1_000.0,
        ]
        second = {
            name: table.iloc[::-1].reset_index(drop=True) if reverse else table
            for name, table in tables().items()
        }
        sim = Simulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    UKSingleYearDataset(
                        **first, fiscal_year=2024, isa_income_contract=LEGACY_CONTRACT
                    ),
                    UKSingleYearDataset(
                        **second, fiscal_year=2025, isa_income_contract=LEGACY_CONTRACT
                    ),
                ]
            )
        )
        return dict(
            zip(
                sim.calculate("person_id", 2025).tolist(),
                sim.calculate("income_tax", 2025).tolist(),
            )
        )

    forward = income_tax_by_person(reverse=False)
    reverse = income_tax_by_person(reverse=True)
    assert reverse[1] == pytest.approx(forward[1], abs=1)
    assert reverse[2] == pytest.approx(forward[2], abs=1)
