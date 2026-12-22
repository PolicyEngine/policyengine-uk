"""The taxes added after air passenger duty, in the firm totals.

The devolved landfill and aggregates taxes, the multinational top-up tax,
van duty, the stamp taxes on shares and Scottish air departure tax are terms
of ``firm_tax`` and ``firm_only_tax``, as are the land transaction taxes on dwellings, through
``firm_property_transaction_tax``. Gambling duties are in ``firm_tax`` only, since household
``gambling_duty`` taxes the same money. With the new inputs unset, every total
is what it was before these taxes were added.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2027
ALWAYS = "2015-01-01.2035-12-31"
TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")
BOTH_TOTALS = (
    "scottish_landfill_tax",
    "landfill_disposals_tax",
    "scottish_aggregates_tax",
    "firm_multinational_top_up_tax",
    "firm_vehicle_excise_duty",
    "firm_stamp_tax_on_shares",
    "scottish_air_departure_tax",
)
DWELLINGS = (
    "firm_residential_stamp_duty_land_tax",
    "firm_residential_land_and_buildings_transaction_tax",
    "firm_residential_land_transaction_tax",
)
NEW_TAXES = (*BOTH_TOTALS, *DWELLINGS, "firm_gambling_duty")

# Scotland, Wales, England; weights 5, 7 and 11.
WEIGHTS = np.array([5.0, 7.0, 11.0])
INPUTS = {
    "firm_region": ["SCOTLAND", "WALES", "LONDON"],
    "firm_landfill_tonnes_standard_rate": [1_000.0, 2_000.0, 0.0],
    "firm_landfill_tonnes_lower_rate": [100.0, 200.0, 0.0],
    "firm_aggregates_levy_tonnes": [500.0, 0.0, 0.0],
    "firm_light_goods_vehicles": [0.0, 0.0, 40.0],
    "firm_chargeable_share_purchases": [0.0, 0.0, 20_000_000.0],
    "firm_pillar_two_in_scope": [False, False, True],
    "firm_pillar_two_multinational_excess_profit": [0.0, 0.0, 30_000_000.0],
    "firm_pillar_two_multinational_effective_tax_rate": [np.nan, np.nan, 0.05],
    "firm_adt_passengers_band_a_standard": [0.0, 0.0, 1_000.0],
}
# 1,000 x 136.70 + 100 x 14.60 = 138,160; Wales twice that; 500 x 2.26 = 1,130.
# Air departure tax: 1,000 band A standard passengers x £15.49, announced.
EXPECTED = {
    "scottish_landfill_tax": [138_160, 0, 0],
    "landfill_disposals_tax": [0, 276_320, 0],
    "scottish_aggregates_tax": [1_130, 0, 0],
    "firm_multinational_top_up_tax": [0, 0, 3_000_000],
    "firm_vehicle_excise_duty": [0, 0, 15_000],
    "firm_stamp_tax_on_shares": [0, 0, 100_000],
    "scottish_air_departure_tax": [0, 0, 15_490],
}


class NeutraliseNewTaxes(Reform):
    def apply(self):
        for variable in NEW_TAXES:
            self.neutralize_variable(variable)


def dataset(columns) -> UKSingleYearDataset:
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [30],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [100.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
        firm=pd.DataFrame({"firm_id": [1, 2, 3], "firm_weight": WEIGHTS, **columns}),
        fiscal_year=YEAR,
    )


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


@pytest.fixture(scope="module")
def supplied():
    return Microsimulation(dataset=dataset(INPUTS))


@pytest.fixture(scope="module")
def unset():
    return Microsimulation(dataset=dataset({"firm_region": INPUTS["firm_region"]}))


def test_each_tax_is_a_term_of_the_right_totals(unset):
    variables = unset.tax_benefit_system.variables
    for tax in BOTH_TOTALS:
        assert tax in variables["firm_tax"].adds
        assert tax in variables["firm_only_tax"].adds
        assert tax not in variables["firm_borne_tax"].adds
    for tax in DWELLINGS:
        assert tax in variables["firm_property_transaction_tax"].adds
    assert "firm_gambling_duty" in variables["firm_tax"].adds
    assert "firm_gambling_duty" not in variables["firm_only_tax"].adds


def test_the_taxes_reach_both_totals(supplied, unset):
    """This includes the change for existing Scottish and Welsh tonnes, which
    paid nothing before."""
    for tax, expected in EXPECTED.items():
        assert values(supplied, tax) == pytest.approx(expected, abs=0.5), tax
        assert values(unset, tax).tolist() == [0, 0, 0], tax
    expected = np.sum(list(EXPECTED.values()), axis=0)
    for total in ("firm_tax", "firm_only_tax"):
        change = values(supplied, total) - values(unset, total)
        assert change == pytest.approx(expected, abs=1), total
    assert values(supplied, "firm_borne_tax").tolist() == [0, 0, 0]


@pytest.mark.parametrize(
    "parameter, value, expected",
    [
        # £10 a tonne more: 5 x 1,000, and £10 more at the lower rate 5 x 100.
        ("gov.revenue_scotland.landfill_tax.rate.standard", 146.70, 50_000),
        ("gov.revenue_scotland.landfill_tax.rate.lower", 24.60, 5_000),
        ("gov.wra.landfill_disposals_tax.rate.standard", 146.70, 140_000),
        ("gov.wra.landfill_disposals_tax.rate.lower", 24.60, 14_000),
        # £1 more on 500 tonnes, weight 5.
        ("gov.revenue_scotland.aggregates_tax.rate", 3.26, 2_500),
        # £25 more on 40 vans, weight 11.
        ("gov.dft.vehicle_excise_duty.light_goods_vehicle_rate", 400, 11_000),
        # 0.5 points more on £20m, then abolition.
        ("gov.hmrc.stamp_taxes_on_shares.rate", 0.01, 1_100_000),
        ("gov.hmrc.stamp_taxes_on_shares.rate", 0, -1_100_000),
        # One point more on £30m.
        ("gov.hmrc.pillar_two.minimum_rate", 0.16, 3_300_000),
        # £10 more on 1,000 band A standard passengers, weight 11.
        ("gov.revenue_scotland.air_departure_tax.rate.band_a.standard", 25.49, 110_000),
        (
            "gov.hmrc.pillar_two.in_effect.multinational_top_up_tax",
            False,
            -33_000_000,
        ),
    ],
)
def test_a_reform_reaches_firm_tax_change_total(parameter, value, expected):
    simulation = Microsimulation(
        dataset=dataset(INPUTS), reform={parameter: {ALWAYS: value}}
    )
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [expected], abs=50
    )
    assert values(simulation, "gov_tax") == pytest.approx(
        values(simulation.baseline, "gov_tax"), abs=0.01
    )


@pytest.mark.parametrize("year", (2025, 2026, 2027))
def test_nothing_moves_when_the_new_inputs_are_unset(year):
    """Tonnes are not a new input: an English or Northern Irish firm with
    tonnes pays only the UK taxes, as before."""
    tonnes = {
        "firm_landfill_tonnes_standard_rate": {year: 1_000},
        "firm_landfill_tonnes_lower_rate": {year: 100},
        "firm_aggregates_levy_tonnes": {year: 500},
    }
    profit = {"firm_taxable_trading_profit": {year: 1_000_000}}
    firms = {
        "england": {"firm_region": {year: "LONDON"}, **profit, **tonnes},
        "northern_ireland": {"firm_region": {year: "NORTHERN_IRELAND"}, **tonnes},
        "scotland": {"firm_region": {year: "SCOTLAND"}, **profit},
        "wales": {"firm_region": {year: "WALES"}, **profit},
        "sole_trader": {"firm_legal_form": {year: "SOLE_TRADER"}},
    }
    with_taxes = Simulation(situation={"firms": firms})
    without = Simulation(situation={"firms": firms}, reform=NeutraliseNewTaxes)
    for tax in NEW_TAXES:
        assert not np.any(with_taxes.calculate(tax, year)), tax
    for total in TOTALS:
        assert np.array_equal(
            with_taxes.calculate(total, year), without.calculate(total, year)
        ), total
