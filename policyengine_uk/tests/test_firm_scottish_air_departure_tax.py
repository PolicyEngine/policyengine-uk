"""Gate for Scottish air departure tax, paid by the aircraft operator.

scottish_air_departure_tax is chargeable passengers by destination band and
rate times the rate per passenger (Air Departure Tax (Scotland) Act 2017
s.16), from 2027-28. Its 12 inputs default to 0, so with them unset the tax is
0 and nothing else may move, even under a reform to every rate. Its rates are
its own parameters: a reform to air passenger duty does not move it, and a
reform to its rates moves only it.

These tests hold whether or not the tax has been added to firm_tax and
firm_only_tax: they compare the totals only where no firm supplies a
passenger.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2027
ALWAYS = "2015-01-01.2035-12-31"
BANDS = ("domestic", "band_a", "band_b", "band_c")
RATES = ("standard", "premium", "special")
APD_CLASSES = ("reduced", "standard", "higher")
CELLS = [(band, rate) for band in BANDS for rate in RATES]
OTHER_LEVIES = (
    "air_passenger_duty",
    "bank_levy",
    "landfill_tax",
    "scottish_landfill_tax",
)
TOTALS = ("firm_tax", "firm_only_tax")

# 2027-28 rates, announced, not yet law (Revenue Scotland, rates and bands).
RATES_2027 = {
    ("domestic", "standard"): 8.26,
    ("domestic", "premium"): 16.52,
    ("domestic", "special"): 146.63,
    ("band_a", "standard"): 15.49,
    ("band_a", "premium"): 33.04,
    ("band_a", "special"): 146.63,
    ("band_b", "standard"): 105.33,
    ("band_b", "premium"): 251.95,
    ("band_b", "special"): 1_132.76,
    ("band_c", "standard"): 109.46,
    ("band_c", "premium"): 261.25,
    ("band_c", "special"): 1_178.2,
}


def input_name(band, rate):
    return f"firm_adt_passengers_{band}_{rate}"


def rate_path(band, rate):
    return f"gov.revenue_scotland.air_departure_tax.rate.{band}.{rate}"


def firm_name(band, rate):
    return f"airline_{band}_{rate}"


# One firm per cell, each with a distinct passenger count, so a rate read
# for the wrong cell cannot give the right answer.
PASSENGERS = {cell: 100 * (index + 1) for index, cell in enumerate(CELLS)}
# A distinct increase per cell for the one rate reform.
INCREASE = {cell: index + 1 for index, cell in enumerate(CELLS)}

FIRMS_WITH_INPUTS = {
    firm_name(*cell): {
        input_name(*cell): {2026: passengers, YEAR: passengers},
        # Each airline also carries air passenger duty passengers elsewhere.
        "firm_apd_passengers_band_a_reduced": {2026: 1_000, YEAR: 1_000},
    }
    for cell, passengers in PASSENGERS.items()
}
FIRMS_WITH_INPUTS["landfill_operator"] = {
    "firm_landfill_tonnes_standard_rate": {YEAR: 1_000},
}
FIRMS_WITH_INPUTS["scottish_landfill_operator"] = {
    "firm_region": {YEAR: "SCOTLAND"},
    "firm_landfill_tonnes_standard_rate": {YEAR: 1_000},
}

FIRMS_WITHOUT_INPUTS = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "apd_airline": {
        "firm_apd_passengers_band_b_standard": {YEAR: 1_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}

ADT_RATES_REFORM = {
    rate_path(*cell): {ALWAYS: RATES_2027[cell] + INCREASE[cell]} for cell in CELLS
}
APD_RATES_REFORM = {
    f"gov.hmrc.air_passenger_duty.rate.{band}.{travel_class}": {ALWAYS: 2_000}
    for band in BANDS
    for travel_class in APD_CLASSES
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def airline_rows():
    names = list(FIRMS_WITH_INPUTS)
    return [names.index(firm_name(*cell)) for cell in CELLS]


# With the inputs unset


@pytest.fixture(scope="module")
def unset_rate_reform():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=ADT_RATES_REFORM
    )


def test_tax_is_zero_with_inputs_unset(unset_rate_reform):
    for simulation in (unset_rate_reform, unset_rate_reform.baseline):
        assert values(simulation, "scottish_air_departure_tax").tolist() == [0, 0, 0]


@pytest.mark.parametrize("variable", (*TOTALS, "scottish_air_departure_tax"))
def test_rate_reform_leaves_everything_unchanged_with_inputs_unset(
    unset_rate_reform, variable
):
    assert np.array_equal(
        values(unset_rate_reform, variable),
        values(unset_rate_reform.baseline, variable),
    )


def test_rate_reform_leaves_weighted_change_at_zero_with_inputs_unset(
    unset_rate_reform,
):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(unset_rate_reform)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_INPUTS)
    for variable in ("firm_only_tax", "scottish_air_departure_tax"):
        change = _weighted_change(
            firms, _firms(unset_rate_reform.baseline), variable, YEAR
        )
        assert change == 0, variable


# With passengers supplied


@pytest.fixture(scope="module")
def adt_rate_reform():
    return Simulation(situation={"firms": FIRMS_WITH_INPUTS}, reform=ADT_RATES_REFORM)


@pytest.fixture(scope="module")
def apd_rate_reform():
    return Simulation(situation={"firms": FIRMS_WITH_INPUTS}, reform=APD_RATES_REFORM)


def test_tax_is_passengers_times_rates(adt_rate_reform):
    tax = values(adt_rate_reform.baseline, "scottish_air_departure_tax")
    expected = [PASSENGERS[cell] * RATES_2027[cell] for cell in CELLS]
    assert tax[airline_rows()] == pytest.approx(expected, rel=1e-6)
    assert tax[-2:].tolist() == [0, 0]


def test_a_rate_reform_moves_each_cell_by_its_own_increase(adt_rate_reform):
    change = values(adt_rate_reform, "scottish_air_departure_tax") - values(
        adt_rate_reform.baseline, "scottish_air_departure_tax"
    )
    expected = [PASSENGERS[cell] * INCREASE[cell] for cell in CELLS]
    # Amounts are float32, so a difference of two large amounts carries a
    # rounding error of a few pence.
    assert change[airline_rows()] == pytest.approx(expected, abs=0.1)
    assert change[-2:].tolist() == [0, 0]


@pytest.mark.parametrize("variable", OTHER_LEVIES)
def test_a_rate_reform_moves_no_other_levy(adt_rate_reform, variable):
    assert np.array_equal(
        values(adt_rate_reform, variable),
        values(adt_rate_reform.baseline, variable),
    )


def test_a_rate_reform_does_not_reach_2026_27(adt_rate_reform):
    """The reform sets every rate in 2026 too, so only formula_2027 keeps
    the tax at 0 before 1 April 2027."""
    assert values(adt_rate_reform, "scottish_air_departure_tax", 2026).tolist() == [
        0
    ] * len(FIRMS_WITH_INPUTS)


def test_air_passenger_duty_reform_does_not_move_the_tax(apd_rate_reform):
    reformed = values(apd_rate_reform, "air_passenger_duty")
    baseline = values(apd_rate_reform.baseline, "air_passenger_duty")
    # 1,000 band A reduced passengers per airline: (2,000 - 15.49) x 1,000.
    assert (reformed - baseline)[airline_rows()] == pytest.approx(
        [1_984_510] * len(CELLS), rel=1e-6
    )
    assert np.array_equal(
        values(apd_rate_reform, "scottish_air_departure_tax"),
        values(apd_rate_reform.baseline, "scottish_air_departure_tax"),
    )


def test_air_passenger_duty_ignores_the_new_inputs(apd_rate_reform):
    # Every airline carries the same 1,000 band A reduced passengers for air
    # passenger duty and a different set for air departure tax.
    duty = values(apd_rate_reform.baseline, "air_passenger_duty")
    assert duty[airline_rows()] == pytest.approx([15_490] * len(CELLS), rel=1e-6)


# Parameters


@pytest.fixture(scope="module")
def rate():
    return (
        CountryTaxBenefitSystem().parameters.gov.revenue_scotland.air_departure_tax.rate
    )


@pytest.mark.parametrize("cell", CELLS, ids=["_".join(cell) for cell in CELLS])
def test_rates_are_zero_before_2027_28(rate, cell):
    # The tree is read by year: the 2027-01-01 value is the rate for 2027-28.
    band, rate_name = cell
    parameter = rate.get_child(f"{band}.{rate_name}")
    assert parameter("2026-01-01") == 0
    assert parameter("2027-01-01") == pytest.approx(RATES_2027[cell])


def test_2028_special_rates_carry_the_private_jet_supplement(rate):
    assert rate.domestic.special("2028-01-01") == pytest.approx(737.7)
    assert rate.band_a.special("2028-01-01") == pytest.approx(737.7)
    assert rate.band_b.special("2028-01-01") == pytest.approx(5_698.97)
    assert rate.band_c.special("2028-01-01") == pytest.approx(5_927.58)


def test_documentation_states_the_appointed_day():
    variable = CountryTaxBenefitSystem().variables["scottish_air_departure_tax"]
    assert "1 April 2027" in variable.documentation
    assert "s.17(7)" in variable.documentation
    assert "not yet law" in variable.documentation
