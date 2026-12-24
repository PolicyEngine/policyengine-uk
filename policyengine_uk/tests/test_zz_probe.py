import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.filter_dataset import filter_dataset
from policyengine_uk.tests.test_growth_index_first_year import (
    COLUMNS,
    SHARES,
    assert_uk_totals_match,
    projected_households,
    whole_uk_dataset,
)
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.utils.uk_totals import add_uk_totals, uk_total_columns


def one(weight, year):
    d = whole_uk_dataset(None, year)
    h = d.household[d.household.household_id == 1].drop(columns=uk_total_columns())
    if weight is not None:
        h = h.assign(household_weight=weight)
    return add_uk_totals(
        UKSingleYearDataset(
            person=d.person[d.person.person_id == 1],
            benunit=d.benunit[d.benunit.benunit_id == 1],
            household=h,
            fiscal_year=year,
        )
    )


def test_one_household_without_a_weight():
    sim = Simulation(dataset=one(None, 2019))
    for year, amount in [(2020, 100.60), (2032, 153.06)]:
        for name in ("health_consumption", "uk_total_health_consumption"):
            assert float(sim.calculate(name, year)[0]) == pytest.approx(
                amount, abs=0.005
            )
        for share in SHARES:
            assert float(sim.calculate(share, year)[0]) == pytest.approx(1, rel=1e-6)


@pytest.mark.parametrize("weights", [None, [600.0, 400.0]])
def test_no_economic_assumptions_and_copies(weights):
    flat = Simulation(
        dataset=whole_uk_dataset(weights, 2023), scenario=no_economic_assumptions
    )
    assert_uk_totals_match(flat, range(2023, 2036), rel=6e-5)
    sim = Simulation(dataset=whole_uk_dataset(weights, 2023))
    assert_uk_totals_match(sim.clone(), range(2030, 2036), rel=6e-5)
    assert_uk_totals_match(sim.get_branch("other"), range(2030, 2036), rel=6e-5)
    # Read in another order.
    assert_uk_totals_match(sim, range(2040, 2030, -1), rel=6e-5)


@pytest.mark.parametrize("weights", [None, [600.0, 400.0]])
def test_extract_keeps_its_share(weights):
    d = whole_uk_dataset(weights, 2024)
    d.household = d.household.drop(columns=uk_total_columns())
    whole = Simulation(dataset=add_uk_totals(d))
    bare = Simulation(dataset=d)
    extract = Simulation(dataset=filter_dataset(bare, household_id=2, year=2024))
    for year in (2024, 2028, 2032, 2035):
        for share in SHARES:
            a = whole.calculate(share, year)[1]
            assert extract.calculate(share, year)[0] == pytest.approx(a, rel=1e-5)
            assert bare.calculate(share, year)[1] == pytest.approx(a, rel=6e-5)
