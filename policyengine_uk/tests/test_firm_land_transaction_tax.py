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
    taxes were added, plus the Crossrail business rate supplement added
    since (2% of the London firm's 150,000 of rateable value, 3,000); an SDLT
    rate reform then moves no firm total."""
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
            [584_500, 60_870, 7_600], abs=0.01
        )
        assert np.asarray(sim.calculate("firm_only_tax", YEAR)) == pytest.approx(
            [325_000, 32_370, 7_600], abs=0.01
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


# Dwellings. firm_residential_stamp_duty_land_tax pairs with the residential
# receipts series, and the higher rates are shared with households.


def dwelling_dataset(
    residential=(0.0, 0.0, 0.0),
    non_residential=(0.0, 0.0, 0.0),
    flat_rate=(0.0, 0.0, 0.0),
    non_resident=(False, False, False),
) -> UKSingleYearDataset:
    data = dataset(non_residential)
    data.firm = data.firm.assign(
        firm_residential_consideration=list(residential),
        firm_residential_flat_rate_consideration=list(flat_rate),
        firm_is_non_resident_dwelling_buyer=list(non_resident),
    )
    return data


# Raise the 10% higher rate (£250,000 to £925,000) to 11%.
HIGHER_RATES_REFORM = {
    "gov.hmrc.stamp_duty.residential.purchase.additional.rate[2].rate": {
        FAR_FUTURE: 0.11
    }
}
FLAT_RATE_REFORM = {
    "gov.hmrc.stamp_duty.residential.purchase.company_flat_rate": {FAR_FUTURE: 0.18}
}
SURCHARGE_REFORM = {
    "gov.hmrc.stamp_duty.residential.non_resident_surcharge.rate": {FAR_FUTURE: 0.03}
}
RESIDENTIAL_OUTTURN_REFORM = {
    "gov.hmrc.stamp_duty.statistics.residential.corporate.revenue": {FAR_FUTURE: 1e9}
}
OBR_RESIDENTIAL_GROWTH = {
    "gov.economic_assumptions.yoy_growth.obr.stamp_duty_land_tax.residential": {
        FAR_FUTURE: 0.10
    }
}
# A London firm buying a dwelling for £300,000 pays 6,250 + 8,750 + 5,000 =
# 20,000, and 500 more at 11%: 2,500 weighted.
LONDON_DWELLING = (300_000.0, 0.0, 0.0)
# A £1,000,000 dwelling at the flat rate: 1% is 10,000, 50,000 weighted.
LONDON_FLAT_RATE = (1_000_000.0, 0.0, 0.0)


def weighted_change(simulation):
    return np.asarray(simulation.calculate("firm_tax_change_total", YEAR))


def test_dwelling_taxes_are_in_the_firm_totals():
    data = dwelling_dataset(residential=(300_000.0, 300_000.0, 300_000.0))
    with_purchases = Microsimulation(dataset=data)
    without = Microsimulation(dataset=dataset())
    # SDLT 20,000; LBTT 4,600 + 8% x 300,000; LTT 9,000 + 5,950 + 5,000.
    expected = [20_000, 28_600, 19_950]
    assert np.asarray(
        with_purchases.calculate("firm_property_transaction_tax", YEAR)
    ) == pytest.approx(expected, abs=0.01)
    for total in ("firm_tax", "firm_only_tax"):
        change = np.asarray(with_purchases.calculate(total, YEAR)) - np.asarray(
            without.calculate(total, YEAR)
        )
        assert change == pytest.approx(expected, abs=0.01), total


def test_a_higher_rates_reform_reaches_households_through_firms():
    """It also moves household SDLT on additional dwellings. The buyers
    differ, so it does not raise."""
    simulation = Microsimulation(
        dataset=dwelling_dataset(LONDON_DWELLING), reform=HIGHER_RATES_REFORM
    )
    assert weighted_change(simulation) == pytest.approx([2_500, 2_500], abs=0.01)
    # Capital share 1 by shareholding (0.002 and 0.004).
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx([5, 10], abs=0.01)


@pytest.mark.parametrize(
    "household_lever",
    [RESIDENTIAL_OUTTURN_REFORM, OBR_RESIDENTIAL_GROWTH],
    ids=["outturn", "obr_forecast"],
)
@pytest.mark.parametrize(
    "firm_lever, purchases, change",
    [
        (HIGHER_RATES_REFORM, {"residential": LONDON_DWELLING}, 2_500),
        (FLAT_RATE_REFORM, {"flat_rate": LONDON_FLAT_RATE}, 50_000),
        # One point more on £300,000, weight 5.
        (
            SURCHARGE_REFORM,
            {"residential": LONDON_DWELLING, "non_resident": (True, False, False)},
            15_000,
        ),
    ],
    ids=["higher_rates", "flat_rate", "surcharge"],
)
def test_moving_both_residential_levers_raises(
    firm_lever, purchases, change, household_lever
):
    simulation = Microsimulation(
        dataset=dwelling_dataset(**purchases),
        reform={**firm_lever, **household_lever},
    )
    assert weighted_change(simulation) == pytest.approx([change, change], abs=0.01)
    with pytest.raises(ValueError, match=r"statistics\.residential\.corporate"):
        simulation.calculate("firm_tax_incidence", YEAR)


@pytest.mark.parametrize(
    "purchases",
    [{"residential": LONDON_DWELLING}, {"flat_rate": LONDON_FLAT_RATE}],
    ids=["ordinary", "flat_rate"],
)
def test_abolition_raises_with_dwelling_purchases_alone(purchases):
    """The message names the rates only firms pay (non-residential land, the
    company flat rate and the non-resident surcharge), and says that the
    higher rates on dwellings have no firm-only lever."""
    simulation = Microsimulation(
        dataset=dwelling_dataset(**purchases), reform=SDLT_ABOLITION
    )
    with pytest.raises(ValueError, match="stamp_duty.abolish") as error:
        simulation.calculate("firm_tax_incidence", YEAR)
    message = str(error.value)
    assert "gov.hmrc.stamp_duty.non_residential.purchase" in message
    assert "no firm-only lever" in message
    assert "residential.purchase.company_flat_rate" in message
    assert "residential.non_resident_surcharge.rate" in message


@pytest.mark.parametrize(
    "reform, purchases, change",
    [
        # One receipts series with the other firm tax counts nothing twice.
        (
            {**HIGHER_RATES_REFORM, **SDLT_OUTTURN_REFORM},
            {"residential": LONDON_DWELLING},
            2_500,
        ),
        (
            {**SDLT_RATE_REFORM, **RESIDENTIAL_OUTTURN_REFORM},
            {"non_residential": LONDON_PURCHASE},
            37_500,
        ),
        # The receipts cover England and Northern Ireland only. Supplement
        # 8% to 10% for the Scottish firm (weight 7), and the Welsh 10% band
        # to 11% (weight 11).
        (
            {
                "gov.revenue_scotland.lbtt.residential."
                "additional_residence_surcharge": {FAR_FUTURE: 0.10},
                **RESIDENTIAL_OUTTURN_REFORM,
            },
            {"residential": (0.0, 300_000.0, 0.0)},
            42_000,
        ),
        (
            {
                "gov.wra.land_transaction_tax.residential.higher_rate[2].rate": {
                    FAR_FUTURE: 0.11
                },
                **RESIDENTIAL_OUTTURN_REFORM,
            },
            {"residential": (0.0, 0.0, 300_000.0)},
            5_500,
        ),
        # The receipts series alone leaves the firm rules alone.
        (RESIDENTIAL_OUTTURN_REFORM, {"residential": LONDON_DWELLING}, 0),
        # Abolition changes no tax of a Scottish or Welsh buyer.
        (SDLT_ABOLITION, {"residential": (0.0, 300_000.0, 300_000.0)}, 0),
        # Abolition beside a Scottish change: the total moves, so the check
        # runs, but no firm Stamp Duty Land Tax changes.
        (
            {
                "gov.revenue_scotland.lbtt.residential."
                "additional_residence_surcharge": {FAR_FUTURE: 0.10},
                **SDLT_ABOLITION,
            },
            {"residential": (0.0, 300_000.0, 0.0)},
            42_000,
        ),
    ],
    ids=[
        "higher_rates_with_non_residential_outturn",
        "non_residential_rates_with_residential_outturn",
        "scotland",
        "wales",
        "outturn_alone",
        "abolition_outside_england",
        "abolition_with_a_scottish_change",
    ],
)
def test_dwelling_reforms_that_must_not_raise(reform, purchases, change):
    simulation = Microsimulation(dataset=dwelling_dataset(**purchases), reform=reform)
    assert weighted_change(simulation) == pytest.approx([change, change], abs=0.01)
    simulation.calculate("firm_tax_incidence", YEAR)
