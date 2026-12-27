"""
The default tariff cap's Direct Debit rates, averaged across Great Britain.

The parameters exclude VAT. With VAT added at the rate on each date, they should
give the pence rates Ofgem publishes, and the typical annual bill it publishes
when multiplied by its Typical Domestic Consumption Values.

VAT rates are read from the parameter files as written. The tax-benefit system
day-weights them over the fiscal year, so on 1 October 2026 it holds an average
of 5% and 0% for electricity.
"""

from pathlib import Path

import pytest
from policyengine_core.parameters import ParameterNode

import policyengine_uk
from policyengine_uk.system import system

DAYS = 365

# Pence, including VAT where it applies, from Ofgem's "Changes to energy price
# cap" page for each quarter: electricity standing charge and unit rate, then
# gas standing charge and unit rate.
PUBLISHED_PENCE = {
    "2026-01-01": (54.75, 27.69, 35.09, 5.93),
    "2026-04-01": (57.21, 24.67, 29.09, 5.74),
    "2026-07-01": (57.19, 26.11, 29.04, 7.33),
    "2026-10-01": (54.83, 26.32, 29.68, 7.97),
    "2027-01-01": (54.77, 32.69, 29.65, 10.96),
}

# Medium Typical Domestic Consumption Values in kWh, electricity then gas.
# Ofgem lowered them in July 2026.
TYPICAL_KWH = {
    "2026-01-01": (2_700, 11_500),
    "2026-04-01": (2_700, 11_500),
    "2026-07-01": (2_500, 9_500),
    "2026-10-01": (2_500, 9_500),
    "2027-01-01": (2_500, 9_500),
}

# gov.ofgem.energy_price_cap has no value for January to March 2027 yet.
# https://www.ofgem.gov.uk/press-release/energy-price-cap-rise-26-january-2027
JANUARY_2027_BILL = 2_166


@pytest.fixture(scope="module")
def written():
    directory = Path(policyengine_uk.__file__).parent / "parameters" / "gov"
    return ParameterNode(directory_path=str(directory))


def rates_with_vat(written, date):
    """Pounds a day and pounds per kWh, for electricity and then gas."""
    cap = written.ofgem.default_tariff_cap.direct_debit
    vat = written.hmrc.vat
    electricity = 1 + vat.domestic_electricity_rate.great_britain(date)
    gas = 1 + vat.domestic_gas_rate.great_britain(date)
    return (
        cap.electricity.standing_charge(date) * electricity,
        cap.electricity.unit_rate(date) * electricity,
        cap.gas.standing_charge(date) * gas,
        cap.gas.unit_rate(date) * gas,
    )


@pytest.mark.parametrize("date", PUBLISHED_PENCE)
def test_rates_with_vat_match_the_published_pence(written, date):
    pence = tuple(round(rate * 100, 2) for rate in rates_with_vat(written, date))

    assert pence == PUBLISHED_PENCE[date]


@pytest.mark.parametrize("date", TYPICAL_KWH)
def test_rates_give_the_published_typical_bill(written, date):
    day_e, kwh_e, day_g, kwh_g = rates_with_vat(written, date)
    electricity, gas = TYPICAL_KWH[date]
    bill = (day_e + day_g) * DAYS + kwh_e * electricity + kwh_g * gas

    if date == "2027-01-01":
        published = JANUARY_2027_BILL
    else:
        published = written.ofgem.energy_price_cap(date)

    assert round(bill) == published


@pytest.mark.parametrize("fuel", ["electricity", "gas"])
@pytest.mark.parametrize("rate", ["standing_charge", "unit_rate"])
def test_each_quarter_keeps_its_own_value_in_the_system(written, fuel, rate):
    path = f"ofgem.default_tariff_cap.direct_debit.{fuel}.{rate}"
    as_written = written.get_child(path)
    in_system = system.parameters.gov.get_child(path)

    for date in PUBLISHED_PENCE:
        assert in_system(date) == as_written(date)
    assert in_system("2026-12-31") == as_written("2026-10-01")
