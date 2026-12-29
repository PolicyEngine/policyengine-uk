"""Gate for vaping products duty on the firm.

firm_vaping_products_duty is firm_vaping_liquid_ml divided by the 10 ml
volume unit, times £2.20 (Finance Act 2026 s.115(2)), from 1 October 2026,
day-weighted over the year. The volume defaults to 0, so with it unset
nothing may move, even under a reform to the rate. No household vaping duty
exists, so a reform to the rate may not move any household variable.

These tests hold whether or not firm_vaping_products_duty has been added to
firm_tax and firm_only_tax: they compare the totals only where no firm
supplies a volume.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2027
ALWAYS = "2020-01-01.2035-12-31"
RATE = "gov.hmrc.vaping_products_duty.rate"
UNIT = "gov.hmrc.vaping_products_duty.volume_unit"
REFORM_RATE = 3
REFORM = {RATE: {ALWAYS: REFORM_RATE}}
VOLUMES = [5_000_000, 0, -1_000_000]
YEARS = (2025, 2026, 2027)
TOTALS = ("firm_tax", "firm_only_tax")
# 1 October 2026 to 5 April 2027, of 6 April 2026 to 5 April 2027.
SHARE_2026 = 187 / 365

FIRMS_WITHOUT_VOLUME = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}
FIRMS_WITH_VOLUME = {
    f"firm_{index}": {"firm_vaping_liquid_ml": {year: volume for year in YEARS}}
    for index, volume in enumerate(VOLUMES)
}
ADULT = {"age": {YEAR: 40}, "employment_income": {YEAR: 30_000}}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# With the volume unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_VOLUME}, reform=REFORM)


def test_duty_is_zero_with_the_volume_unset(unset):
    assert values(unset.baseline, "firm_vaping_products_duty").tolist() == [0, 0]
    assert values(unset, "firm_vaping_products_duty").tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_a_rate_reform_leaves_totals_unchanged_with_the_volume_unset(unset, variable):
    baseline = values(unset.baseline, variable)
    assert baseline.sum() > 0
    assert np.array_equal(values(unset, variable), baseline)


def test_a_rate_reform_leaves_the_weighted_change_at_zero_with_the_volume_unset(
    unset,
):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(unset)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_VOLUME)
    for variable in ("firm_only_tax", "firm_vaping_products_duty"):
        change = _weighted_change(firms, _firms(unset.baseline), variable, YEAR)
        assert change == 0, variable


# With volumes, beside a household


@pytest.fixture(scope="module")
def volumes():
    return Simulation(
        situation={
            "people": {"adult": ADULT},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {"household": {"members": ["adult"]}},
            "firms": FIRMS_WITH_VOLUME,
        },
        reform=REFORM,
    )


def test_a_full_year_is_volume_over_10_ml_times_the_rate(volumes):
    assert values(volumes.baseline, "firm_vaping_products_duty") == pytest.approx(
        [5_000_000 / 10 * 2.2, 0, 0]
    )


def test_2026_charges_187_of_365_days(volumes):
    assert values(volumes.baseline, "firm_vaping_products_duty", 2026) == pytest.approx(
        [5_000_000 / 10 * 2.2 * SHARE_2026, 0, 0]
    )


def test_years_before_2026_are_not_modelled(volumes):
    assert values(volumes.baseline, "firm_vaping_products_duty", 2025).tolist() == [
        0
    ] * len(VOLUMES)
    assert values(volumes, "firm_vaping_products_duty", 2025).tolist() == [0] * len(
        VOLUMES
    )


def test_a_rate_reform_moves_the_duty(volumes):
    change = values(volumes, "firm_vaping_products_duty") - values(
        volumes.baseline, "firm_vaping_products_duty"
    )
    assert change == pytest.approx([5_000_000 / 10 * (REFORM_RATE - 2.2), 0, 0])


@pytest.mark.parametrize(
    "variable",
    ("tobacco_duty", "gov_tax", "household_tax", "household_net_income"),
)
def test_a_rate_reform_moves_no_household_variable(volumes, variable):
    assert np.array_equal(values(volumes, variable), values(volumes.baseline, variable))


def test_the_household_pays_tax(volumes):
    """So the comparison above is not of zero with zero."""
    assert values(volumes.baseline, "gov_tax").sum() > 0


# Parameters


def test_rate_starts_on_1_october_2026_at_the_calendar_date():
    parameter = CountryTaxBenefitSystem().parameters.get_child(RATE)
    assert parameter.metadata["preserve_calendar_dates"] is True
    assert parameter("2026-09-30") == 0
    assert parameter("2026-10-01") == pytest.approx(2.2)
    assert parameter("2027-04-30") == pytest.approx(2.2)


@pytest.mark.parametrize("year", range(2016, 2029))
def test_volume_unit_is_10_ml_in_every_year(year):
    parameter = CountryTaxBenefitSystem().parameters.get_child(UNIT)
    assert parameter(f"{year}-01-01") == 10
