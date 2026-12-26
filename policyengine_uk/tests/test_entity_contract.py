"""Each year's rows name their people and groups by identifier.

A multi-year dataset holds the same people, benefit units and households in
every year, but its tables need not list them in the same order. The first
regressions, ported from PolicyEngine/policyengine-uk#3010 (rounds 19 to 22
and 71 to 73), list a later year's rows in another order, with integer
identifiers, and check that uprating, the loader, the frozen-assumptions reset
and the ISA carry-forward each read every record's own values.

The rest check the identity contract of policyengine_uk.data.entity_contract:
each class of identifier it refuses raises UKDatasetContractError at every
place that reads a dataset. The message names the column, the year and the
first row at fault, and quotes no identifier, since licensed microdata can
reach it.

The tests after those cover review round 1 of PolicyEngine/policyengine-uk#3030:
a later year keeps its own index name (P0-1), loading leaves the caller's
dataset as it was (P0-2), unsigned identifiers beyond the signed 64-bit range
load with a warning and compare exactly (P1-1), the simulation stores the
identifiers the collision check checked (P1-2), filter_dataset's refusals name
the year (P1-3) and a set-drift refusal names rows (P2). The permutation
property (P1-4) is in test_multi_year_row_order_property.py. The last cover
review round 2's P0: a later year whose index has another number of levels
from the first year's loads, its index levels unnamed.
"""

import h5py
import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    reset_growthfactor_uprating,
)
from policyengine_uk.data.entity_contract import (
    UKDatasetContractError,
    align_years,
    check_entity_tables,
)
from policyengine_uk.data.filter_dataset import filter_dataset
from policyengine_uk.data.isa_income import (
    ADDITIVE_CONTRACT,
    LEGACY_CONTRACT,
    normalized_dataset,
)
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.system import system
from policyengine_uk.utils.entity_ids import EntityIdWarning
from policyengine_uk.utils.subsample import subsample_dataset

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


def assert_uprated_by_identifier(dataset, households=True):
    """Each 2025 amount grew from the same person's (and, with
    ``households``, household's) 2024 amount."""
    person = dataset[2025].person.set_index("person_id")
    assert person.loc[1, "employment_income"] > 50_000
    assert person.loc[2, "employment_income"] < 25_000
    assert person.loc[1, "savings_interest_income"] > 4_000
    assert person.loc[2, "savings_interest_income"] < 500
    if households:
        household = dataset[2025].household.set_index("household_id")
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
    simulation loaded. Only the person amounts are checked: once the loader
    has encoded a table's enum columns, main's in-place uprating writes that
    table's amounts to a decoded copy, which the separate in-place enum
    tables fix covers, and the household table holds region and tenure."""
    sim = Simulation(dataset=reversed_2025(reverse_groups))

    dataset = apply_uprating(sim.dataset, system.parameters, copy=False)

    assert_uprated_by_identifier(dataset, households=False)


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


# The identity contract.

IDENTIFIERS = {
    "person_id": [1, 2],
    "person_benunit_id": [1, 2],
    "person_household_id": [1, 2],
    "benunit_id": [1, 2],
    "household_id": [1, 2],
}


def contract_year(year, **identifiers):
    """Two one-person households in ``year``, with any identifier column
    replaced by the one given."""
    ids = {**IDENTIFIERS, **identifiers}
    return UKSingleYearDataset(
        fiscal_year=year,
        person=pd.DataFrame(
            {
                "person_id": ids["person_id"],
                "person_benunit_id": ids["person_benunit_id"],
                "person_household_id": ids["person_household_id"],
                "age": [40, 40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids["benunit_id"]}),
        household=pd.DataFrame(
            {
                "household_id": ids["household_id"],
                "household_weight": 1.0,
                "region": "LONDON",
                "council_tax": 0.0,
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
            }
        ),
    )


def contract_dataset(years):
    """A dataset of ``contract_year``s, from a mapping of each year to the
    identifier columns it replaces."""
    return UKMultiYearDataset(
        datasets=[contract_year(year, **columns) for year, columns in years.items()]
    )


# One row per class of identifier the contract refuses: the years of the
# dataset, with the columns each replaces, and the message it raises.
REFUSED = {
    "text": (
        {2025: {"person_id": ["1", "2"]}},
        r"^person_id in 2025 holds text in row 0, which is no identifier\.",
    ),
    "bytes": (
        {2025: {"person_household_id": [b"1", b"2"]}},
        r"^person_household_id in 2025 holds bytes in row 0,",
    ),
    "boolean": (
        {2025: {"benunit_id": [True, False]}},
        r"^benunit_id in 2025 holds a boolean in row 0,",
    ),
    "missing value": (
        {2025: {"household_id": pd.Series([1, None], dtype=object)}},
        r"^household_id in 2025 holds a missing value in row 1,",
    ),
    "NaN": (
        {2025: {"household_id": [1.0, np.nan]}},
        r"^household_id in 2025 holds NaN in row 1,",
    ),
    "infinity": (
        {2025: {"benunit_id": [1.0, np.inf]}},
        r"^benunit_id in 2025 holds an infinity in row 1,",
    ),
    "fraction": (
        {2025: {"person_id": [1.0, 2.5]}},
        r"^person_id in 2025 holds a fraction in row 1,",
    ),
    # An unsigned 64-bit column holds any of its values as identifiers, so
    # only a float (or a Python integer) can be outside the range.
    "outside 64 bits": (
        {2025: {"person_id": [1.0, 2.0**63]}},
        r"^person_id in 2025 holds a number outside the signed 64-bit integer "
        r"range in row 1,",
    ),
    "repeated person": (
        {2025: {"person_id": [1, 1]}},
        r"^person_id in 2025 repeats 1 identifier, the first in rows 0 and 1\.",
    ),
    "repeated group": (
        {2025: {"household_id": [1, 1], "person_household_id": [1, 1]}},
        r"^household_id in 2025 repeats 1 identifier, the first in rows 0 and 1\.",
    ),
    "link to no group": (
        {2025: {"person_household_id": [1, 3]}},
        r"^person_household_id in 2025 puts 1 person in a household that "
        r"household_id does not hold, the first in row 1\.",
    ),
    "32-bit collision": (
        {
            2025: {
                "household_id": [1, 2**32 + 1],
                "person_household_id": [1, 2**32 + 1],
            }
        },
        r"^household_id in 2025 holds 2 identifiers that the simulation stores "
        r"as the same 32-bit integer as another, the first in rows 0 and 1\.",
    ),
    "later year, other people": (
        {2025: {}, 2026: {"person_id": [1, 3]}},
        r"^person_id in 2026 holds other people than in 2025: 1 missing \(the "
        r"first in row 1 of 2025\) and 1 added \(the first in row 1 of 2026\)\.",
    ),
    "later year, moved people": (
        {2025: {}, 2026: {"person_household_id": [2, 1]}},
        r"^person_household_id puts 2 people in another household in 2026 than "
        r"in 2025, the first in row 0 of 2025\.",
    ),
    "later year, text identifiers": (
        {2025: {}, 2026: {"person_id": ["1", "2"]}},
        r"^person_id in 2026 holds text in row 0,",
    ),
    "later year, other benefit units": (
        {2025: {}, 2026: {"benunit_id": [1, 3], "person_benunit_id": [1, 3]}},
        r"^benunit_id in 2026 holds other benefit units than in 2025: 1 missing "
        r"\(the first in row 1 of 2025\) and 1 added \(the first in row 1 of "
        r"2026\)\.",
    ),
    "later year, other households": (
        {2025: {}, 2026: {"household_id": [1, 3], "person_household_id": [1, 3]}},
        r"^household_id in 2026 holds other households than in 2025: 1 missing "
        r"\(the first in row 1 of 2025\) and 1 added \(the first in row 1 of "
        r"2026\)\.",
    ),
    "later year, moved benefit units": (
        {2025: {}, 2026: {"person_benunit_id": [2, 1]}},
        r"^person_benunit_id puts 2 people in another benefit unit in 2026 than "
        r"in 2025, the first in row 0 of 2025\.",
    ),
    "later year, link to no group": (
        {2025: {}, 2026: {"person_household_id": [1, 3]}},
        r"^person_household_id in 2026 puts 1 person in a household that "
        r"household_id does not hold, the first in row 1\.",
    ),
    "later year, repeated group": (
        {2025: {}, 2026: {"household_id": [1, 1], "person_household_id": [1, 1]}},
        r"^household_id in 2026 repeats 1 identifier, the first in rows 0 and 1\.",
    ),
}


@pytest.mark.parametrize("years, message", REFUSED.values(), ids=list(REFUSED))
def test_loading_refuses_each_class_of_identifier(years, message):
    with pytest.raises(UKDatasetContractError, match=message):
        Microsimulation(dataset=contract_dataset(years))


@pytest.mark.parametrize("years, message", REFUSED.values(), ids=list(REFUSED))
def test_align_years_refuses_each_class_of_identifier(years, message):
    with pytest.raises(UKDatasetContractError, match=message):
        align_years(contract_dataset(years))


@pytest.mark.parametrize(
    "load",
    [lambda dataset: Microsimulation(dataset=dataset), align_years],
    ids=["Microsimulation", "align_years"],
)
def test_a_later_year_without_an_identifier_column_is_refused(load):
    later = contract_year(2026)
    later.benunit = later.benunit.drop(columns="benunit_id")
    dataset = UKMultiYearDataset(datasets=[contract_year(2025), later])
    with pytest.raises(
        UKDatasetContractError,
        match=r"^The benunit table in 2026 has no benunit_id column\.$",
    ):
        load(dataset)


def test_a_link_column_of_another_length_is_refused():
    """Tables give every column one value per row, so only a direct call of
    build_from_ids or check_entity_tables can give a link column of another
    length than person_id."""
    with pytest.raises(
        UKDatasetContractError,
        match=r"^person_benunit_id in 2025 holds 1 value for 2 people\.",
    ):
        check_entity_tables([1, 2], [1], [1, 2], [1, 2], [1, 2], year=2025)


# Each place that reads a multi-year dataset row by row, given one whose 2026
# holds person 3 in place of person 2.
SITES = {
    "apply_uprating": lambda dataset: apply_uprating(dataset, system.parameters),
    "reset_growthfactor_uprating": reset_growthfactor_uprating,
    "normalized_dataset": normalized_dataset,
    "subsample_dataset": lambda dataset: subsample_dataset(
        dataset, np.array([1, 2]), np.array([1, 1])
    ),
}


@pytest.mark.parametrize("site", SITES.values(), ids=list(SITES))
def test_each_site_refuses_a_year_with_other_people(site):
    dataset = contract_dataset({2025: {}, 2026: {"person_id": [1, 3]}})
    with pytest.raises(UKDatasetContractError, match=r"^person_id in 2026 holds"):
        site(dataset)


# An identifier no refusal may quote, in every refused dataset below.
QUOTED_NOWHERE = 987_654_321


@pytest.mark.parametrize(
    "years",
    [
        {2025: {"person_id": [QUOTED_NOWHERE, QUOTED_NOWHERE]}},
        {2025: {"person_household_id": [1, QUOTED_NOWHERE]}},
        {
            2025: {
                "household_id": [QUOTED_NOWHERE, QUOTED_NOWHERE + 2**32],
                "person_household_id": [QUOTED_NOWHERE, QUOTED_NOWHERE + 2**32],
            }
        },
        {2025: {}, 2026: {"person_id": [1, QUOTED_NOWHERE]}},
        {
            2025: {"person_id": [1, QUOTED_NOWHERE]},
            2026: {"person_id": [1, QUOTED_NOWHERE], "person_household_id": [2, 1]},
        },
        {2025: {"benunit_id": [1, QUOTED_NOWHERE + 0.5]}},
        {2025: {"person_id": [str(QUOTED_NOWHERE), "2"]}},
    ],
    ids=["repeat", "link", "32-bit", "later year", "moved", "fraction", "text"],
)
def test_refusals_quote_no_value_from_the_data(years):
    """Licensed microdata can reach these messages, so they name columns,
    years, rows and counts, never an identifier."""
    with pytest.raises(UKDatasetContractError) as refusal:
        align_years(contract_dataset(years))
    message = str(refusal.value)
    for digits in ("987", "654", "321"):
        assert digits not in message, message


def test_core_dataset_route_refuses_a_repeated_household(tmp_path):
    """A policyengine-core dataset file builds through build_from_ids, which
    checks the identifiers before anything else and names the file's first
    period's year."""
    path = tmp_path / "core.h5"
    columns = {
        "person_id": [1, 2],
        "person_benunit_id": [1, 2],
        "person_household_id": [1, 1],
        "benunit_id": [1, 2],
        "household_id": [1, 1],
        "age": [40, 40],
    }
    with h5py.File(path, "w") as file:
        for column, values in columns.items():
            file.create_dataset(f"{column}/2025", data=np.array(values))

    with pytest.raises(
        UKDatasetContractError,
        match=(
            r"^household_id in 2025 repeats 1 identifier, the first in rows 0 "
            r"and 1\."
        ),
    ):
        Microsimulation(dataset=str(path))


@pytest.mark.parametrize(
    "household_id, message",
    [
        (
            "001",
            r"^filter_dataset takes a household_id for 2025 that is a whole "
            r"number, not text\.$",
        ),
        (1.5, r"for 2025 that is a whole number, not a fraction\.$"),
        (True, r"for 2025 that is a whole number, not a boolean\.$"),
        (
            QUOTED_NOWHERE,
            r"^The household_id given to filter_dataset names no household in "
            r"2025\.$",
        ),
    ],
    ids=["text", "fraction", "boolean", "absent"],
)
def test_filter_dataset_refuses_a_household_it_cannot_name(household_id, message):
    """A caller may take household_id from licensed microdata, so the
    refusal says what is wrong with it without quoting it. Each refusal
    names the year (round 1 P1-3: head's refusal of a household_id that is
    no whole number named it only in the chained cause)."""
    sim = Microsimulation(dataset=contract_dataset({2025: {}}))
    with pytest.raises(UKDatasetContractError, match=message) as refusal:
        filter_dataset(sim, household_id, 2025)
    assert str(household_id) not in str(refusal.value)


def test_whole_floats_and_integers_name_the_same_records():
    """1 and 1.0 are one identifier, so a year giving its identifiers as
    floats holds the same people as one giving them as integers."""
    floats = {column: [2.0, 1.0] for column in IDENTIFIERS}
    dataset = contract_dataset({2025: {}, 2026: floats})

    aligned = align_years(dataset)

    assert aligned[2026].person["person_id"].tolist() == [1.0, 2.0]
    assert check_entity_tables(*floats.values(), year=2026)[0].dtype == np.int64


def test_align_years_leaves_the_callers_tables_alone():
    dataset = contract_dataset(
        {2025: {}, 2026: {column: [2, 1] for column in IDENTIFIERS}}
    )
    later = dataset[2026]
    before = {
        name: table.copy() for name, table in zip(later.table_names, later.tables)
    }

    aligned = align_years(dataset)

    assert aligned is not dataset
    assert dataset[2026] is later
    for name, table in zip(later.table_names, later.tables):
        pd.testing.assert_frame_equal(table, before[name])
    for name in ("person", "benunit", "household"):
        table = getattr(aligned[2026], name)
        assert table[f"{name}_id"].tolist() == [1, 2]
        assert table.index.equals(getattr(aligned[2025], name).index)
    assert aligned[2025] is dataset[2025]


def test_align_years_returns_an_aligned_dataset_itself():
    dataset = contract_dataset({2025: {}, 2026: {}})

    assert align_years(dataset) is dataset
    assert align_years(dataset, in_place=True) is dataset


def test_align_years_in_place_gives_the_datasets_years_the_aligned_tables():
    dataset = contract_dataset(
        {2025: {}, 2026: {column: [2, 1] for column in IDENTIFIERS}}
    )
    later = dataset[2026]

    assert align_years(dataset, in_place=True) is dataset

    assert dataset[2026] is later
    assert later.person["person_id"].tolist() == [1, 2]


# Review round 1, P0-1: a later year keeps its own index name.


def named_index_dataset():
    """Two people, each in a household and benefit unit sharing their
    identifier, listed in the same order in 2025 and 2026. The 2025 person
    table's index runs 1, 0 and is named person_household_id, which is also a
    column; the 2026 table's index is unnamed and runs 0, 1. Both years hold
    the student loan inputs uprating reads, with one repayment for both."""

    def year(fiscal_year, index):
        return UKSingleYearDataset(
            fiscal_year=fiscal_year,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_benunit_id": [1, 2],
                    "person_household_id": [1, 2],
                    "age": 30,
                    "student_loan_plan": "PLAN_2",
                    "highest_education": "TERTIARY",
                    "student_loan_repayments": 1_000.0,
                },
                index=index,
            ),
            benunit=pd.DataFrame({"benunit_id": [1, 2]}),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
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
            year(2025, pd.Index([1, 0], name="person_household_id")),
            year(2026, pd.RangeIndex(2)),
        ]
    )


def test_align_years_keeps_each_tables_own_index_name():
    """A later table takes the first year's index labels, so a label names
    the same record in every year, and keeps its own index name. Head gave
    the 2026 person table the 2025 index's name too."""
    aligned = align_years(named_index_dataset())

    index = aligned[2026].person.index
    assert index.tolist() == [1, 0]
    assert index.name is None


def test_uprating_a_year_whose_first_years_index_is_named_after_a_column():
    """The reviewer's reproduction. Student loan uprating joins region onto
    the 2026 person table on person_household_id, which pandas refuses while
    the table's index carries that name as well."""
    projected = apply_uprating(named_index_dataset(), system.parameters)

    person = projected[2026].person
    assert person.index.name is None
    assert person["student_loan_plan"].tolist() == ["PLAN_2", "PLAN_2"]


# Review round 1, P0-2: loading leaves the caller's dataset as it was.

CONTRACTS = {"additive": ADDITIVE_CONTRACT, "legacy": LEGACY_CONTRACT}


def regions_dataset(reverse_people, contract):
    """Two one-person households in Scotland and Northern Ireland in 2025 and
    2026, with region and tenure as text, under ``contract``. With
    ``reverse_people``, 2026 lists its person rows in reverse order; the
    benefit unit and household rows, and every index, stay as in 2025."""

    def year(fiscal_year, people):
        return UKSingleYearDataset(
            fiscal_year=fiscal_year,
            person=pd.DataFrame(
                {
                    "person_id": people,
                    "person_benunit_id": people,
                    "person_household_id": people,
                    "age": 32,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1, 2]}),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "household_weight": 1.0,
                    "region": [REGIONS[1], REGIONS[2]],
                    "council_tax": [2_400.0, 1_200.0],
                    "rent": 0.0,
                    "tenure_type": "OWNED_OUTRIGHT",
                }
            ),
            isa_income_contract=contract,
        )

    return UKMultiYearDataset(
        datasets=[
            year(2025, [1, 2]),
            year(2026, [2, 1] if reverse_people else [1, 2]),
        ]
    )


@pytest.mark.parametrize("contract", list(CONTRACTS), ids=list(CONTRACTS))
@pytest.mark.parametrize("reverse_people", [False, True], ids=["in-order", "reordered"])
def test_loading_leaves_the_callers_dataset_as_it_was(reverse_people, contract):
    """The loader encodes a copy of every table of every year, so uprating
    the caller's dataset still reads region names, and the caller's dataset
    keeps its years and their stored tables, whether or not its rows needed
    aligning. Head encoded the additive dataset's tables in place. It
    encoded the reordered one through tables its aligned copy shared and
    left the decoding maps on the copy alone, so uprating the caller's
    dataset met region codes: the finding. It encoded the in-order one as
    main did, maps included, so only its stored tables changed: the
    behaviour change. Uprating comes first, so each case fails for its own
    reason."""
    source = regions_dataset(reverse_people, CONTRACTS[contract])
    years = {year: source[year] for year in source.years}
    stored = {year: [table.copy() for table in years[year].tables] for year in years}

    sim = Simulation(dataset=source)

    projected = apply_uprating(source, system.parameters)
    assert projected[2026].household["region"].tolist() == [REGIONS[1], REGIONS[2]]
    for year, single_year in years.items():
        assert source[year] is single_year
        for before, after in zip(stored[year], single_year.tables):
            pd.testing.assert_frame_equal(after, before)
    # The simulation's own dataset is aligned and decodes every year.
    for year in sim.dataset.years:
        assert sim.dataset[year].person["person_id"].tolist() == [1, 2]
        assert sim.dataset[year].household["region"].tolist() == [
            REGIONS[1],
            REGIONS[2],
        ]


@pytest.mark.parametrize("reverse_people", [False, True], ids=["in-order", "reordered"])
def test_a_dataset_file_loads_aligned_and_decodable(reverse_people, tmp_path):
    """The file route encodes the dataset it reads, once aligned, before the
    multi-year loader sees it, so every year the simulation holds is in the
    first year's order and decodes its regions, and uprates."""
    path = tmp_path / "regions.h5"
    regions_dataset(reverse_people, ADDITIVE_CONTRACT).save(str(path))

    sim = Simulation(dataset=str(path))

    for year in sim.dataset.years:
        assert sim.dataset[year].person["person_id"].tolist() == [1, 2]
        assert sim.dataset[year].household["region"].tolist() == [
            REGIONS[1],
            REGIONS[2],
        ]
    projected = apply_uprating(sim.dataset, system.parameters)
    assert projected[2026].household["region"].tolist() == [REGIONS[1], REGIONS[2]]


# Review round 1, P1-1: unsigned identifiers beyond the signed 64-bit range.


def test_unsigned_identifier_beyond_the_signed_range_loads_with_a_warning():
    """The reviewer's reproduction. C1 lets a whole identifier outside the
    32-bit range that becomes no other identifier load with an
    EntityIdWarning, as on main. The simulation stores its low 32 bits, as
    it does for any integer identifier. Head refused it."""
    dataset = UKMultiYearDataset(
        datasets=[
            UKSingleYearDataset(
                fiscal_year=2025,
                person=pd.DataFrame(
                    {
                        "person_id": np.array([2**63 + 1], dtype=np.uint64),
                        "person_benunit_id": [1],
                        "person_household_id": [1],
                        "age": [40],
                    }
                ),
                benunit=pd.DataFrame({"benunit_id": [1]}),
                household=pd.DataFrame(
                    {
                        "household_id": [1],
                        "household_weight": [1.0],
                        "region": ["LONDON"],
                        "council_tax": [0.0],
                        "rent": [0.0],
                        "tenure_type": ["OWNED_OUTRIGHT"],
                    }
                ),
            )
        ]
    )

    with pytest.warns(EntityIdWarning, match=r"^person_id ranges"):
        sim = Simulation(dataset=dataset)

    assert sim.calculate("person_id", 2025).tolist() == [1]


def test_unsigned_identifiers_beyond_the_signed_range_align_by_identifier():
    """Unsigned identifiers of 2**63 or more match a later year's rows by
    exact identifier. Head refused them."""
    first = np.array([2**63 + 1, 2**63 + 2], dtype=np.uint64)
    reversed_groups = {
        column: [2, 1]
        for column in (
            "person_benunit_id",
            "person_household_id",
            "benunit_id",
            "household_id",
        )
    }
    dataset = contract_dataset(
        {
            2025: {"person_id": first},
            2026: {"person_id": first[::-1].copy(), **reversed_groups},
        }
    )

    aligned = align_years(dataset)

    for name in ("person", "benunit", "household"):
        assert (
            getattr(aligned[2026], name)[f"{name}_id"].tolist()
            == getattr(aligned[2025], name)[f"{name}_id"].tolist()
        )
    assert aligned[2026].person["person_household_id"].tolist() == [1, 2]


def test_signed_and_unsigned_identifiers_compare_exactly():
    """A link and a group identifier of different signedness compare as the
    whole numbers they are. NumPy would compare a signed and an unsigned
    64-bit integer as floats, and 2**63 and 2**63 - 1 are the same float, so
    that comparison would find a household for the person."""
    with pytest.raises(
        UKDatasetContractError,
        match=(
            r"^person_household_id in 2025 puts 1 person in a household that "
            r"household_id does not hold, the first in row 0\."
        ),
    ):
        check_entity_tables(
            [1], [1], np.array([2**63], dtype=np.uint64), [1], [2**63 - 1], year=2025
        )
    # The same identifier in each signedness is one household.
    checked = check_entity_tables(
        [1], [1], np.array([2**62], dtype=np.uint64), [1], [2**62], year=2025
    )
    assert [column.tolist() for column in checked[2:]] == [[2**62], [1], [2**62]]


# Review round 1, P1-2: the simulation stores the identifiers it checked.

# A whole float above the 32-bit range, and the 32-bit integer the simulation
# stores for the integer it equals: its low 32 bits, as a signed number. NumPy
# casts such a float to 32 bits by platform instead (to -2**31 on x86 and to
# 2**31 - 1 on ARM), and the collision check never saw that value.
FLOAT_BEYOND_INT32 = 2.0**31 + 1
STORED_BEYOND_INT32 = 2**31 + 1 - 2**32


def test_a_float_identifier_is_stored_as_the_integer_it_equals():
    """The 32-bit integer the simulation stores for a whole float identifier
    is the one the collision check checked, as for the integer it equals."""

    def stored(person_id):
        with pytest.warns(EntityIdWarning):
            sim = Simulation(dataset=contract_dataset({2025: {"person_id": person_id}}))
        return sim.calculate("person_id", 2025).tolist()

    assert stored([1.0, FLOAT_BEYOND_INT32]) == [1, STORED_BEYOND_INT32]
    assert stored([1, int(FLOAT_BEYOND_INT32)]) == [1, STORED_BEYOND_INT32]


def test_a_core_file_float_identifier_is_stored_as_the_integer_it_equals(
    tmp_path,
):
    """The same through a policyengine-core dataset file, whose first period
    the simulation stores, exports and rebuilds from."""
    path = tmp_path / "core.h5"
    columns = {
        "person_id": [1.0, FLOAT_BEYOND_INT32],
        "person_benunit_id": [1.0, 2.0],
        "person_household_id": [1.0, 2.0],
        "benunit_id": [1.0, 2.0],
        "household_id": [1.0, 2.0],
        "age": [40, 40],
        "household_weight": [1.0, 1.0],
        "region": [b"LONDON", b"LONDON"],
        "council_tax": [0.0, 0.0],
        "rent": [0.0, 0.0],
        "tenure_type": [b"OWNED_OUTRIGHT", b"OWNED_OUTRIGHT"],
    }
    with h5py.File(path, "w") as file:
        for column, values in columns.items():
            file.create_dataset(f"{column}/2025", data=np.array(values))

    with pytest.warns(EntityIdWarning):
        sim = Simulation(dataset=str(path))

    assert sim.calculate("person_id", 2025).tolist() == [1, STORED_BEYOND_INT32]


# Review round 1, P2: a set-drift refusal names rows.


def test_set_drift_names_the_first_added_row_when_none_is_missing():
    """A later year with an extra person names that person's row, and, with
    no one missing, no missing row."""
    later = contract_year(2026)
    later.person = pd.concat(
        [later.person, later.person.iloc[[1]].assign(person_id=3)],
        ignore_index=True,
    )
    dataset = UKMultiYearDataset(datasets=[contract_year(2025), later])

    with pytest.raises(
        UKDatasetContractError,
        match=(
            r"^person_id in 2026 holds other people than in 2025: 0 missing and "
            r"1 added \(the first in row 2 of 2026\)\."
        ),
    ):
        align_years(dataset)


# Review round 2, P0: a later year's index of another depth.

# Two named levels, as a table read in batches can carry.
BATCH_INDEX = pd.MultiIndex.from_tuples(
    [("batch", 0), ("batch", 1)], names=["batch", "row"]
)
# The 2025 person index and the 2026 one, by case.
INDEX_DEPTHS = {
    "two-levels-then-one": (BATCH_INDEX, pd.RangeIndex(2)),
    "one-level-then-two": (pd.RangeIndex(2), BATCH_INDEX),
}


def index_depth_dataset(first_index, later_index, reverse_later=False):
    """People 1 and 2, aged 30 and 40, each in a household and benefit unit
    sharing their identifier, under the additive ISA contract. The 2025
    person table has ``first_index`` and the 2026 one ``later_index``; every
    other index runs 0, 1. With ``reverse_later``, the 2026 person rows come
    as person 2, then person 1."""

    def year(fiscal_year, index, reverse=False):
        order = [1, 0] if reverse else [0, 1]
        return UKSingleYearDataset(
            fiscal_year=fiscal_year,
            person=pd.DataFrame(
                {
                    "person_id": [[1, 2][i] for i in order],
                    "person_benunit_id": [[1, 2][i] for i in order],
                    "person_household_id": [[1, 2][i] for i in order],
                    "age": [[30, 40][i] for i in order],
                },
                index=index,
            ),
            benunit=pd.DataFrame({"benunit_id": [1, 2]}),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "household_weight": 1.0,
                    "region": "LONDON",
                    "council_tax": 0.0,
                    "rent": 0.0,
                    "tenure_type": "OWNED_OUTRIGHT",
                }
            ),
            isa_income_contract=ADDITIVE_CONTRACT,
        )

    return UKMultiYearDataset(
        datasets=[
            year(2025, first_index),
            year(2026, later_index, reverse=reverse_later),
        ]
    )


@pytest.mark.parametrize(
    ("first_index", "later_index"),
    list(INDEX_DEPTHS.values()),
    ids=list(INDEX_DEPTHS),
)
def test_a_later_index_of_another_depth_loads_with_unnamed_levels(
    first_index, later_index
):
    """The reviewer's reproduction (two levels, then one) and its mirror.
    A dataset whose 2026 person index has another number of levels from
    2025's loads each year's own ages, as main does. The 2026 person table
    takes 2025's index labels with every level unnamed: its own names do
    not fit those levels, and 2025's are not copied, so no index name can
    also be a column's. Head gave 2025's index the 2026 index's names, and
    pandas refused their count with a ValueError."""
    dataset = index_depth_dataset(first_index, later_index)

    sim = Simulation(dataset=dataset)

    for year in (2025, 2026):
        assert sim.calculate("age", year).tolist() == [30, 40]
    index = align_years(dataset)[2026].person.index
    assert index.equals(first_index)
    assert list(index.names) == [None] * first_index.nlevels


def test_a_later_index_of_another_depth_in_another_order_is_reordered():
    """The same as the two-levels-then-one case, with the 2026 person rows
    in reverse order, so the reorder path rather than the relabel path
    aligns them. 2026 still loads each person's own age, and its person
    index takes 2025's labels with both levels unnamed."""
    first_index, later_index = INDEX_DEPTHS["two-levels-then-one"]
    dataset = index_depth_dataset(first_index, later_index, reverse_later=True)

    sim = Simulation(dataset=dataset)

    for year in (2025, 2026):
        assert sim.calculate("age", year).tolist() == [30, 40]
    aligned = align_years(dataset)[2026].person
    assert aligned["person_id"].tolist() == [1, 2]
    assert aligned.index.equals(first_index)
    assert list(aligned.index.names) == [None, None]
