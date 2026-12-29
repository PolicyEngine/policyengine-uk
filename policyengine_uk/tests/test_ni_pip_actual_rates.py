"""Every pair of actual weekly awards under SR 2016/250, Part 3, to the penny."""

from itertools import product

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_ni_disability_mitigation import PAYMENT, WEEKS, home

# The most weekly award dates in each tax year, counted from the regulations.
MOST_WEEKS = {2016: 38, 2017: 53, 2018: 53, 2019: 52, 2020: 0, 2021: 10}
MOST_WEEKS |= {year: 53 for year in range(2022, 2027)} | {2027: 52}


def pence(rate):
    return round(float(rate) * 100)


def award_pairs(year):
    """Combined weekly DLA and PIP in pence, for every pair of awards."""
    rates = parameters(f"{year}-05-01").gov.dwp
    care, mobility, pip = rates.dla.self_care, rates.dla.mobility, rates.pip
    dla = product(
        [0, care.lower, care.middle, care.higher],
        [0, mobility.lower, mobility.higher],
    )
    pips = product(
        [0, pip.daily_living.standard, pip.daily_living.enhanced],
        [0, pip.mobility.standard, pip.mobility.enhanced],
    )
    totals = [
        {pence(a) + pence(b) for a, b in combinations} - {0}
        for combinations in (dla, pips)
    ]
    return [(d, p) for d, p in product(*map(sorted, totals))]


def dataset(pairs, year, weeks):
    ids = list(range(len(pairs)))
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 40,
                "pre_transfer_dla_weekly": [dla / 100 for dla, _ in pairs],
                "pip_at_reassessment_weekly": [pip / 100 for _, pip in pairs],
                WEEKS: weeks,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "NORTHERN_IRELAND",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=year,
    )


@pytest.mark.parametrize("year", MOST_WEEKS)
def test_every_pair_of_actual_awards(year, tmp_path):
    pairs = award_pairs(year)
    # Regs 8 and 10: a loss of £10 or more, 75% of it, no fraction of a penny.
    weekly = [(d - p) * 3 // 4 if d - p >= 1_000 else 0 for d, p in pairs]
    assert any(weekly) and not all(weekly)
    for weeks in (1, 54):
        due = np.array(weekly) * min(weeks, MOST_WEEKS[year]) / 100
        simulation = Simulation(dataset=dataset(pairs, year, weeks))
        np.testing.assert_allclose(simulation.calculate(PAYMENT, year), due, atol=1e-3)
    # The same after an export and a reload, in both forms.
    path = str(tmp_path / "awards.h5")
    UKSingleYearDataset.from_simulation(simulation, year).save(path)
    for exported in (simulation.to_input_dataframe(), UKSingleYearDataset(path)):
        reloaded = Simulation(dataset=exported)
        np.testing.assert_allclose(reloaded.calculate(PAYMENT, year), due, atol=1e-3)


def test_the_first_four_weeks_of_a_stay_count():
    # £140 of DLA and £80 of PIP: £45 a week. Eight weeks at home, then 44 in
    # custody. Regs 28 and 29: the first 28 days still count, so 12 weeks are due.
    assert home(dla=140, pip=80, weeks=12).calculate(PAYMENT, 2025)[0] == 540
    # Leaving out the whole stay gives four weeks too little.
    assert home(dla=140, pip=80, weeks=8).calculate(PAYMENT, 2025)[0] == 360
