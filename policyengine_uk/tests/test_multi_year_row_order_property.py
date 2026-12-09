"""A later year of a multi-year dataset may list its rows in any order.

The property (review round 1, P1-4, of PolicyEngine/policyengine-uk#3030):
permuting each later year's person, benefit-unit and household rows, each
table and each year independently, changes nothing a simulation loads. In
every year each person, benefit unit and household keeps its identifier and
its own values, and each person keeps their benefit unit and household. There
are two later years, so a year aligned to the year before it, rather than to
the first year, breaks the property too.

The module imports nothing that main lacks, so it also runs against main's
code, where it fails: main stored a later year's person rows by position, so
a person's later values sat in the population slot of whoever held that row
in the first year.
"""

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

FIRST_YEAR = 2025
LATER_YEARS = (2026, 2027)
NAMES = {"benunit": "benefit unit", "household": "household"}
# Identifiers the simulation stores exactly, as 32-bit integers.
identifiers = st.integers(-(2**31), 2**31 - 1)


@st.composite
def populations(draw):
    """Up to three households of one or two benefit units of one to three
    people, with distinct identifiers; and, for each later year, an order of
    each table's rows drawn independently and whether that year's tables keep
    the index labels of the rows they hold."""
    sizes = draw(
        st.lists(
            st.lists(st.integers(1, 3), min_size=1, max_size=2),
            min_size=1,
            max_size=3,
        )
    )
    household_of_benunit = [h for h, units in enumerate(sizes) for _ in units]
    benunit_sizes = [size for units in sizes for size in units]
    benunit_of_person = [b for b, size in enumerate(benunit_sizes) for _ in range(size)]

    def distinct(count):
        return draw(st.lists(identifiers, min_size=count, max_size=count, unique=True))

    households = distinct(len(sizes))
    benunits = distinct(len(benunit_sizes))
    people = distinct(len(benunit_of_person))

    def layout():
        orders = {
            "person": draw(st.permutations(range(len(people)))),
            "benunit": draw(st.permutations(range(len(benunits)))),
            "household": draw(st.permutations(range(len(households)))),
        }
        return orders, draw(st.booleans())

    return (
        households,
        benunits,
        people,
        household_of_benunit,
        benunit_of_person,
        {year: layout() for year in LATER_YEARS},
    )


def year_tables(year, households, benunits, people, household_of, benunit_of):
    """The person, benefit unit and household tables of ``year``, in
    identifier-list order, with values distinct for every record and year."""
    shift = year - FIRST_YEAR
    person = pd.DataFrame(
        {
            "person_id": people,
            "person_benunit_id": [benunits[b] for b in benunit_of],
            "person_household_id": [households[household_of[b]] for b in benunit_of],
            "age": [20 + row + 40 * shift for row in range(len(people))],
        }
    )
    benunit = pd.DataFrame(
        {
            "benunit_id": benunits,
            "benunit_reported_capital": [
                1_000.0 * (row + 1) + 100_000.0 * shift for row in range(len(benunits))
            ],
        }
    )
    household = pd.DataFrame(
        {
            "household_id": households,
            "household_weight": [
                1.0 + row + 10.0 * shift for row in range(len(households))
            ],
            "region": "LONDON",
            "council_tax": 0.0,
            "rent": 0.0,
            "tenure_type": "OWNED_OUTRIGHT",
        }
    )
    return {"person": person, "benunit": benunit, "household": household}


def values_by(sim, identifier, variable, year, **kwargs):
    """Each identifier's value of ``variable`` in ``year`` in ``sim``."""
    return dict(
        zip(
            np.asarray(sim.calculate(identifier, year)).tolist(),
            np.asarray(sim.calculate(variable, year, **kwargs)).tolist(),
        )
    )


def expected(frame, identifier, variable):
    """Each identifier's value of ``variable`` in the table ``frame``."""
    return dict(zip(frame[identifier].tolist(), frame[variable].tolist()))


@given(population=populations())
@example(
    population=(
        [10, 20],
        [7, 3],
        [101, 102, 103, 104],
        [0, 1],
        [0, 0, 1, 1],
        {
            2026: (
                {"person": (3, 2, 1, 0), "benunit": (1, 0), "household": (1, 0)},
                True,
            ),
            2027: (
                {"person": (1, 3, 0, 2), "benunit": (0, 1), "household": (0, 1)},
                False,
            ),
        },
    )
)
@settings(max_examples=15, deadline=None, suppress_health_check=[HealthCheck.too_slow])
def test_permuting_later_rows_changes_nothing_loaded(population):
    *records, layouts = population
    years = (FIRST_YEAR, *LATER_YEARS)
    tables = {year: year_tables(year, *records) for year in years}
    datasets = [UKSingleYearDataset(**tables[FIRST_YEAR], fiscal_year=FIRST_YEAR)]
    for year in LATER_YEARS:
        orders, keep_labels = layouts[year]
        permuted = {}
        for name, table in tables[year].items():
            rows = table.iloc[list(orders[name])]
            permuted[name] = rows if keep_labels else rows.reset_index(drop=True)
        datasets.append(UKSingleYearDataset(**permuted, fiscal_year=year))
    dataset = UKMultiYearDataset(datasets=datasets)

    sim = Simulation(dataset=dataset)

    for year, table in tables.items():
        person = table["person"]
        for variable in ("age", "person_benunit_id", "person_household_id"):
            assert values_by(sim, "person_id", variable, year) == expected(
                person, "person_id", variable
            ), f"each person's {variable} in {year}"
        for group, variable in (
            ("benunit", "benunit_reported_capital"),
            ("household", "household_weight"),
        ):
            identifier = f"{group}_id"
            assert values_by(sim, identifier, variable, year) == expected(
                table[group], identifier, variable
            ), f"each {NAMES[group]}'s {variable} in {year}"
        # The populations, which the first year's tables build, put each
        # person in their own benefit unit and household in every year.
        for group in ("benunit", "household"):
            assert values_by(
                sim, "person_id", f"{group}_id", year, map_to="person"
            ) == expected(person, "person_id", f"person_{group}_id"), (
                f"each person's {NAMES[group]} in {year}, as the populations hold it"
            )
        # Each person's household, as the populations hold it, carries that
        # household's own value for the year.
        weight = expected(table["household"], "household_id", "household_weight")
        household_of = expected(person, "person_id", "person_household_id")
        mapped = values_by(sim, "person_id", "household_weight", year, map_to="person")
        assert mapped == {
            person_id: weight[household_id]
            for person_id, household_id in household_of.items()
        }, f"each person's household_weight, from their household, in {year}"
