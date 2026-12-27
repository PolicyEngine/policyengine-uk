"""Taxes firms bear through prices: fuel duty and insurance premium tax.

``firm_borne_tax`` sums them and stays out of ``firm_tax`` and
``firm_only_tax``. ``firm_tax_change_total`` adds its weighted change, and the
consumer lump-sum guard in ``firm_tax_incidence`` watches it. A
``firm_tax_change_total`` needs a dataset, so these tests build one.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
FAR_FUTURE = "2020-01-01.2035-12-31"
FIRM_WEIGHTS = [5.0, 7.0]

# 2026-27: petrol and diesel 52.95p a litre; standard rate IPT 12%.
FUEL_DUTY_REFORM = {"gov.hmrc.fuel_duty.petrol_and_diesel": {"2026": 0.5795}}
IPT_REFORM = {"gov.hmrc.insurance_premium_tax.rate.standard": {FAR_FUTURE: 0.15}}
CT_REFORM = {"gov.hmrc.corporation_tax.main_rate": {FAR_FUTURE: 0.3}}
CONSUMER_LUMP_SUM = {
    "gov.contrib.policyengine.budget.consumer_incident_tax_change": {FAR_FUTURE: 1}
}
CONSUMER_HALF = {
    "gov.contrib.policyengine.firm_incidence.capital": {FAR_FUTURE: 0.5},
    "gov.contrib.policyengine.firm_incidence.consumer": {FAR_FUTURE: 0.5},
}

BORNE_INPUTS = (
    "firm_petrol_diesel_litres",
    "firm_rebated_gas_oil_litres",
    "firm_lpg_kg",
    "firm_natural_gas_kg",
    "firm_fuel_duty_heating_kerosene_litres",
    "firm_fuel_duty_aviation_turbine_fuel_litres",
    "firm_fuel_duty_aviation_gasoline_litres",
    "firm_fuel_duty_aqua_methanol_litres",
    "firm_fuel_duty_rural_relief_litres",
    "firm_fuel_duty_horticultural_relief_litres",
    "firm_fuel_duty_marine_voyage_litres",
    "firm_ipt_standard_rate_premiums",
    "firm_ipt_higher_rate_premiums",
)


def dataset(firm_columns=None, firms=True) -> UKSingleYearDataset:
    """Two households that buy petrol, and two companies: one with 1,000,000
    of profits and 10,000 litres and 20,000 of standard rate premiums, if
    ``firm_columns`` supplies them, and one with 40,000 of profits."""
    firm = pd.DataFrame(
        {
            "firm_id": [1, 2],
            "firm_weight": FIRM_WEIGHTS,
            "firm_taxable_trading_profit": [1_000_000.0, 40_000.0],
            **(firm_columns or {}),
        }
    )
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
                "household_weight": [100.0, 200.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
                "petrol_spending": [1_000.0, 2_000.0],
                "diesel_spending": [500.0, 0.0],
            }
        ),
        firm=firm if firms else None,
        fiscal_year=YEAR,
    )


FUEL_AND_INSURANCE = {
    "firm_petrol_diesel_litres": [10_000.0, 0.0],
    "firm_ipt_standard_rate_premiums": [20_000.0, 0.0],
}


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


# No change by default


@pytest.mark.parametrize(
    "reform",
    [None, FUEL_DUTY_REFORM, IPT_REFORM, {**FUEL_DUTY_REFORM, **IPT_REFORM}],
    ids=["no_reform", "fuel_duty", "ipt", "both"],
)
def test_without_borne_inputs_nothing_changes(reform):
    """With every new input unset, a reform to the borne tax rates moves
    neither firm total nor the weighted change, and firm_borne_tax is 0."""
    simulation = Microsimulation(dataset=dataset(), reform=reform)
    for sim in (simulation, simulation.baseline):
        assert values(sim, "firm_borne_tax").tolist() == [0, 0]
    for variable in ("firm_tax", "firm_only_tax"):
        assert (
            values(simulation, variable).tolist()
            == values(simulation.baseline, variable).tolist()
        )
    assert values(simulation, "firm_tax_change_total").tolist() == [0, 0]


def test_zero_borne_inputs_leave_the_firm_totals_as_unset_inputs_do():
    unset = Microsimulation(dataset=dataset())
    zeros = Microsimulation(
        dataset=dataset({name: [0.0, 0.0] for name in BORNE_INPUTS})
    )
    for variable in ("firm_tax", "firm_only_tax", "firm_borne_tax"):
        assert values(zeros, variable).tolist() == values(unset, variable).tolist()


def test_without_borne_inputs_a_ct_reform_changes_the_total_as_before():
    """The corporation tax rise alone: 5% x 1,000,000 = 50,000 for the large
    company and 0 for the small one at 19%, weighted 5 x 50,000 = 250,000."""
    simulation = Microsimulation(dataset=dataset(), reform=CT_REFORM)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [250_000, 250_000], abs=0.01
    )


def test_borne_inputs_stay_out_of_firm_tax_and_firm_only_tax():
    with_inputs = Microsimulation(dataset=dataset(FUEL_AND_INSURANCE))
    without = Microsimulation(dataset=dataset())
    for variable in ("firm_tax", "firm_only_tax"):
        assert (
            values(with_inputs, variable).tolist() == values(without, variable).tolist()
        )
    # 10,000 x 52.95p + 20,000 x 12% = 5,295 + 2,400 = 7,695.
    assert values(with_inputs, "firm_borne_tax") == pytest.approx([7_695, 0], abs=0.01)


# Fuel duty rate reform


@pytest.fixture(scope="module")
def fuel_duty_reform():
    return Microsimulation(dataset=dataset(FUEL_AND_INSURANCE), reform=FUEL_DUTY_REFORM)


def test_a_fuel_duty_rise_raises_firm_borne_tax(fuel_duty_reform):
    # 10,000 litres x 5p = 500 more for the large company.
    change = values(fuel_duty_reform, "firm_borne_tax") - values(
        fuel_duty_reform.baseline, "firm_borne_tax"
    )
    assert change == pytest.approx([500, 0], abs=0.01)


def test_a_fuel_duty_rise_reaches_the_change_total(fuel_duty_reform):
    # Weighted: 5 x 500 = 2,500. Nothing in firm_only_tax moves.
    assert values(fuel_duty_reform, "firm_tax_change_total") == pytest.approx(
        [2_500, 2_500], abs=0.01
    )


def test_household_fuel_duty_moves_as_it_does_without_firms(fuel_duty_reform):
    without_firms = Microsimulation(
        dataset=dataset(firms=False), reform=FUEL_DUTY_REFORM
    )
    assert without_firms.populations["firm"].count == 0
    for with_firms, alone in (
        (fuel_duty_reform, without_firms),
        (fuel_duty_reform.baseline, without_firms.baseline),
    ):
        assert (
            values(with_firms, "fuel_duty").tolist()
            == values(alone, "fuel_duty").tolist()
        )
    rise = values(fuel_duty_reform, "fuel_duty") - values(
        fuel_duty_reform.baseline, "fuel_duty"
    )
    assert (rise > 0).all()


def test_an_ipt_rise_reaches_the_change_total():
    # 20,000 x 3 points = 600 for the large company; weighted 5 x 600 = 3,000.
    simulation = Microsimulation(dataset=dataset(FUEL_AND_INSURANCE), reform=IPT_REFORM)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [3_000, 3_000], abs=0.01
    )


# Double-counting guard


@pytest.mark.parametrize(
    "reform", [FUEL_DUTY_REFORM, IPT_REFORM], ids=["fuel_duty", "ipt"]
)
def test_a_borne_tax_reform_with_the_consumer_lump_sum_raises(reform):
    simulation = Microsimulation(
        dataset=dataset(FUEL_AND_INSURANCE),
        reform={**reform, **CONSUMER_LUMP_SUM, **CONSUMER_HALF},
    )
    with pytest.raises(ValueError, match="consumer_incident_tax_change"):
        simulation.calculate("firm_tax_incidence", YEAR)


def test_a_borne_tax_reform_with_the_consumer_lump_sum_and_no_consumer_share_does_not_raise():
    simulation = Microsimulation(
        dataset=dataset(FUEL_AND_INSURANCE),
        reform={**FUEL_DUTY_REFORM, **CONSUMER_LUMP_SUM},
    )
    simulation.calculate("firm_tax_incidence", YEAR)
