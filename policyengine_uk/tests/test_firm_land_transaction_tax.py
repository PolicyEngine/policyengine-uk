"""Land transaction taxes paid by firms on non-residential land.

``firm_stamp_duty_land_tax``, ``firm_land_and_buildings_transaction_tax`` and
``firm_land_transaction_tax`` sum to ``firm_property_transaction_tax``, a term
of ``firm_tax`` and ``firm_only_tax``. The household side keeps its own
levers: ``corporate_sdlt`` spreads HMRC's non-residential receipts from
non-natural persons over households by shareholding, so a reform must not move
both it and the firm Stamp Duty Land Tax.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
FAR_FUTURE = "2020-01-01.2035-12-31"
HOUSEHOLD_WEIGHTS = [100.0, 200.0]
FIRM_WEIGHTS = [5.0, 7.0, 11.0]


def dataset(consideration=(0.0, 0.0, 0.0)) -> UKSingleYearDataset:
    firm = {
        "firm_id": [1, 2, 3],
        "firm_weight": FIRM_WEIGHTS,
        "firm_taxable_trading_profit": [1_000_000.0, 100_000.0, 40_000.0],
        "firm_paybill": [2_000_000.0, 300_000.0, 0.0],
        "firm_employees": [40.0, 8.0, 0.0],
        "firm_rateable_value": [150_000.0, 20_000.0, 0.0],
        "firm_region": ["LONDON", "SCOTLAND", "WALES"],
    }
    if any(consideration):
        firm["firm_non_residential_consideration"] = list(consideration)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": HOUSEHOLD_WEIGHTS,
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=pd.DataFrame(firm),
        fiscal_year=YEAR,
    )


# Raise the 5% Stamp Duty Land Tax band on non-residential purchases to 6%.
SDLT_RATE_REFORM = {
    "gov.hmrc.stamp_duty.non_residential.purchase[2].rate": {FAR_FUTURE: 0.06}
}
SDLT_OUTTURN_REFORM = {
    "gov.hmrc.stamp_duty.statistics.non_residential.corporate.revenue": {
        FAR_FUTURE: 1e9
    }
}
SDLT_ABOLITION = {"gov.hmrc.stamp_duty.abolish": {FAR_FUTURE: True}}
# A London firm buying for £1,000,000 pays 2% x 100,000 + 5% x 750,000 =
# 39,500, and 47,000 at 6%: 7,500 more, 5 x 7,500 = 37,500 weighted.
LONDON_PURCHASE = (1_000_000.0, 0.0, 0.0)


def test_no_inputs_change_nothing():
    """With the new inputs unset, the firm land transaction taxes are 0 and
    firm_tax and firm_only_tax equal their values at 4d50d2afb, before these
    taxes were added; an SDLT rate reform then moves no firm total."""
    simulation = Microsimulation(dataset=dataset(), reform=SDLT_RATE_REFORM)
    for variable in (
        "firm_stamp_duty_land_tax",
        "firm_land_and_buildings_transaction_tax",
        "firm_land_transaction_tax",
        "firm_property_transaction_tax",
        "firm_borne_tax",
    ):
        assert np.asarray(simulation.calculate(variable, YEAR)).tolist() == [0, 0, 0]
    for sim in (simulation, simulation.baseline):
        assert np.asarray(sim.calculate("firm_tax", YEAR)) == pytest.approx(
            [581_500, 60_870, 7_600], abs=0.01
        )
        assert np.asarray(sim.calculate("firm_only_tax", YEAR)) == pytest.approx(
            [322_000, 32_370, 7_600], abs=0.01
        )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total.tolist() == [0, 0]
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence.tolist() == [0, 0]


def test_an_sdlt_rate_reform_reaches_households_through_firms():
    simulation = Microsimulation(
        dataset=dataset(LONDON_PURCHASE), reform=SDLT_RATE_REFORM
    )
    change = np.asarray(
        simulation.calculate("firm_stamp_duty_land_tax", YEAR)
    ) - np.asarray(simulation.baseline.calculate("firm_stamp_duty_land_tax", YEAR))
    assert change == pytest.approx([7_500, 0, 0], abs=0.01)
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([37_500, 37_500], abs=0.01)
    # Capital share 1 by shareholding (0.002 and 0.004): 75 and 150.
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx([75, 150], abs=0.01)


@pytest.mark.parametrize(
    "household_lever, message",
    [
        (SDLT_OUTTURN_REFORM, "statistics.non_residential"),
        (SDLT_ABOLITION, "stamp_duty.abolish"),
    ],
    ids=["outturn", "abolition"],
)
def test_moving_both_sdlt_levers_raises(household_lever, message):
    """Household corporate_sdlt reads the non-residential outturn and the
    abolition switch; the firm rules read the rates. Moving both would count
    one reform twice. Abolition moves both on its own."""
    simulation = Microsimulation(
        dataset=dataset(LONDON_PURCHASE),
        reform={**SDLT_RATE_REFORM, **household_lever},
    )
    assert np.any(np.asarray(simulation.calculate("firm_tax_change_total", YEAR)))
    with pytest.raises(ValueError, match=message):
        simulation.calculate("firm_tax_incidence", YEAR)


OBR_SDLT_GROWTH = {
    "gov.economic_assumptions.yoy_growth.obr.stamp_duty_land_tax.non_residential": {
        FAR_FUTURE: 0.10
    }
}


def test_an_obr_sdlt_forecast_with_a_rate_reform_raises():
    """The non-residential outturn is projected with the OBR forecast, so a
    forecast change moves corporate_sdlt as an outturn change does."""
    simulation = Microsimulation(
        dataset=dataset(LONDON_PURCHASE),
        reform={**SDLT_RATE_REFORM, **OBR_SDLT_GROWTH},
    )
    with pytest.raises(ValueError, match="statistics.non_residential"):
        simulation.calculate("firm_tax_incidence", YEAR)


def test_abolition_alone_raises_with_firm_purchases():
    simulation = Microsimulation(
        dataset=dataset(LONDON_PURCHASE), reform=SDLT_ABOLITION
    )
    with pytest.raises(ValueError, match="stamp_duty.abolish"):
        simulation.calculate("firm_tax_incidence", YEAR)


@pytest.mark.parametrize(
    "reform", [SDLT_RATE_REFORM, SDLT_OUTTURN_REFORM], ids=["rates", "outturn"]
)
def test_either_sdlt_lever_alone_does_not_raise(reform):
    simulation = Microsimulation(dataset=dataset(LONDON_PURCHASE), reform=reform)
    simulation.calculate("firm_tax_incidence", YEAR)


def test_an_lbtt_reform_with_the_sdlt_outturn_does_not_raise():
    """The HMRC outturn covers England and Northern Ireland only, so a
    Scottish firm's LBTT can move beside it."""
    simulation = Microsimulation(
        dataset=dataset((0.0, 1_000_000.0, 0.0)),
        reform={
            "gov.revenue_scotland.lbtt.non_residential[2].rate": {FAR_FUTURE: 0.06},
            **SDLT_OUTTURN_REFORM,
        },
    )
    # 1% x 750,000 more for the Scottish firm, weighted by 7.
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([52_500, 52_500], abs=0.01)
    simulation.calculate("firm_tax_incidence", YEAR)


# Household values computed at 4d50d2afb, before the whole-price helper moved
# to policyengine_uk.utils.land_transaction_tax.
HOUSEHOLD_VARIABLES = (
    "stamp_duty_land_tax",
    "sdlt_on_non_residential_property_transactions",
    "corporate_sdlt",
    "land_and_buildings_transaction_tax",
    "land_transaction_tax",
)
HOUSEHOLD_CASES = [
    (
        2026,
        {"region": "LONDON", "non_residential_property_purchased": 1_000_000},
        [39_500, 39_500, 0, 0, 0],
    ),
    (
        2015,
        {"region": "LONDON", "non_residential_property_purchased": 1_000_000},
        [40_000, 40_000, 0, 0, 0],
    ),
    (
        2015,
        {"region": "LONDON", "non_residential_property_purchased": 150_000},
        [0, 0, 0, 0, 0],
    ),
    (
        2015,
        {"region": "LONDON", "non_residential_property_purchased": 250_000},
        [2_500, 2_500, 0, 0, 0],
    ),
    (
        2015,
        {"region": "LONDON", "non_residential_property_purchased": 600_000},
        [24_000, 24_000, 0, 0, 0],
    ),
    (
        2026,
        {
            "region": "NORTH_WEST",
            "non_residential_rent": 1_000_000,
            "cumulative_non_residential_rent": 5_000_000,
        },
        [20_000, 0, 0, 0, 0],
    ),
    (2026, {"region": "LONDON", "shareholding": 0.000001}, [0, 0, 4_573.26, 0, 0]),
    (
        2026,
        {"region": "SCOTLAND", "non_residential_property_purchased": 1_000_000},
        [0, 39_500, 0, 38_500, 0],
    ),
    (
        2026,
        {"region": "WALES", "non_residential_property_purchased": 1_500_000},
        [0, 64_500, 0, 0, 67_750],
    ),
]


@pytest.mark.parametrize("year, household, expected", HOUSEHOLD_CASES)
def test_household_results_are_unchanged(year, household, expected):
    situation = {
        "people": {"person": {"age": 40}},
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {
            "household": {
                "members": ["person"],
                **{name: {year: value} for name, value in household.items()},
            }
        },
    }
    simulation = Simulation(situation=situation)
    actual = [
        float(simulation.calculate(variable, year)[0])
        for variable in HOUSEHOLD_VARIABLES
    ]
    assert actual == pytest.approx(expected, abs=0.01)
