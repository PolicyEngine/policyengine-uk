"""Gate for air passenger duty, paid by the aircraft operator.

air_passenger_duty is chargeable passengers by destination band and class
times the rate per passenger (Finance Act 1994 s.30). Its 12 inputs default
to 0, so with them unset the duty is 0 and nothing else may move, even under
a reform to every rate. A reform to one rate moves only air passenger duty,
by exactly the passengers in its cell times the change in the rate.

These tests hold whether or not air_passenger_duty has been added to
firm_tax and firm_only_tax: they compare the totals only where no firm
supplies a passenger.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
BANDS = ("domestic", "band_a", "band_b", "band_c")
CLASSES = ("reduced", "standard", "higher")
CELLS = [(band, travel_class) for band in BANDS for travel_class in CLASSES]
OTHER_LEVIES = (
    "bank_levy",
    "electricity_generator_levy",
    "landfill_tax",
    "aggregates_levy",
)
TOTALS = ("firm_tax", "firm_only_tax")

# 2026-27 rates (Finance Act 2025 s.74).
RATES_2026 = {
    ("domestic", "reduced"): 8,
    ("domestic", "standard"): 16,
    ("domestic", "higher"): 142,
    ("band_a", "reduced"): 15,
    ("band_a", "standard"): 32,
    ("band_a", "higher"): 142,
    ("band_b", "reduced"): 102,
    ("band_b", "standard"): 244,
    ("band_b", "higher"): 1_097,
    ("band_c", "reduced"): 106,
    ("band_c", "standard"): 253,
    ("band_c", "higher"): 1_141,
}


def input_name(band, travel_class):
    return f"firm_apd_passengers_{band}_{travel_class}"


def rate_path(band, travel_class):
    return f"gov.hmrc.air_passenger_duty.rate.{band}.{travel_class}"


# A distinct passenger count in every cell, so a rate read for the wrong
# cell cannot give the right answer.
PASSENGERS = {cell: 1_000 * (index + 1) for index, cell in enumerate(CELLS)}

# Firms that pay other firm taxes but carry no passengers.
FIRMS_WITHOUT_INPUTS = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "landfill_operator": {
        "firm_landfill_tonnes_standard_rate": {YEAR: 1_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}

FIRMS_WITH_INPUTS = {
    "airline": {
        input_name(*cell): {YEAR: passengers} for cell, passengers in PASSENGERS.items()
    },
    "landfill_operator": {
        "firm_landfill_tonnes_standard_rate": {YEAR: 1_000},
    },
}

ALL_RATES_REFORM = {rate_path(*cell): {ALWAYS: 2_000} for cell in CELLS}


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


# With the inputs unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS})


@pytest.fixture(scope="module")
def unset_rate_reform():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=ALL_RATES_REFORM
    )


def test_duty_is_zero_with_inputs_unset(unset):
    assert values(unset, "air_passenger_duty").tolist() == [0, 0, 0]


@pytest.mark.parametrize("variable", (*TOTALS, "air_passenger_duty"))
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
    for variable in ("firm_only_tax", "air_passenger_duty"):
        change = _weighted_change(
            firms, _firms(unset_rate_reform.baseline), variable, YEAR
        )
        assert change == 0, variable


# With passengers supplied


@pytest.fixture(scope="module")
def baseline_with_inputs():
    return Simulation(situation={"firms": FIRMS_WITH_INPUTS})


def test_duty_is_passengers_times_rates(baseline_with_inputs):
    expected = sum(PASSENGERS[cell] * RATES_2026[cell] for cell in CELLS)
    assert values(baseline_with_inputs, "air_passenger_duty") == pytest.approx(
        [expected, 0], rel=1e-9
    )


@pytest.mark.parametrize("cell", CELLS, ids=["_".join(cell) for cell in CELLS])
def test_a_rate_reform_moves_only_air_passenger_duty(cell):
    increase = 10
    reform = {rate_path(*cell): {ALWAYS: RATES_2026[cell] + increase}}
    simulation = Simulation(situation={"firms": FIRMS_WITH_INPUTS}, reform=reform)
    baseline = simulation.baseline
    change = values(simulation, "air_passenger_duty") - values(
        baseline, "air_passenger_duty"
    )
    assert change == pytest.approx([PASSENGERS[cell] * increase, 0], rel=1e-9)
    for variable in OTHER_LEVIES:
        assert np.array_equal(
            values(simulation, variable), values(baseline, variable)
        ), variable


@pytest.mark.parametrize("cell", CELLS, ids=["_".join(cell) for cell in CELLS])
def test_negative_passengers_count_as_zero(cell):
    simulation = Simulation(
        situation={"firms": {"airline": {input_name(*cell): {YEAR: -1_000}}}}
    )
    assert values(simulation, "air_passenger_duty").tolist() == [0]


# Parameters


@pytest.fixture(scope="module")
def rate():
    return CountryTaxBenefitSystem().parameters.gov.hmrc.air_passenger_duty.rate


@pytest.mark.parametrize("year", range(2015, 2023))
@pytest.mark.parametrize("travel_class", CLASSES)
def test_two_band_years_map_onto_four_bands(rate, year, travel_class):
    """Until 31 March 2023 a domestic journey paid the band A rate and a
    band C journey the band B rate."""
    instant = f"{year}-01-01"
    assert rate.domestic.get_child(travel_class)(instant) == rate.band_a.get_child(
        travel_class
    )(instant)
    assert rate.band_c.get_child(travel_class)(instant) == rate.band_b.get_child(
        travel_class
    )(instant)


def test_four_bands_from_2023(rate):
    # Finance (No. 2) Act 2023 s.322: domestic reduced £6.50, band C reduced
    # £91 against band B £87.
    assert rate.domestic.reduced("2023-01-01") == 6.5
    assert rate.band_c.reduced("2023-01-01") == 91
    assert rate.band_b.reduced("2023-01-01") == 87


@pytest.mark.parametrize("year", (2019, 2020, 2021, 2022))
def test_pre_2023_band_b_higher_rate_is_6_6_times_reduced(rate, year):
    """s.30(4E)(d) as amended by Finance Act 2018 s.43(3), from 1 April
    2019."""
    instant = f"{year}-01-01"
    assert rate.band_b.higher(instant) == pytest.approx(
        6.6 * rate.band_b.reduced(instant)
    )


def test_enacted_2027_rates(rate):
    # Finance Act 2026 s.99.
    assert rate.domestic.reduced("2027-01-01") == pytest.approx(8.26)
    assert rate.band_b.higher("2027-01-01") == pytest.approx(1_132.76)
    assert rate.band_c.higher("2027-01-01") == pytest.approx(1_178.2)


@pytest.mark.parametrize("cell", CELLS, ids=["_".join(cell) for cell in CELLS])
def test_rates_are_zero_before_2015(rate, cell):
    band, travel_class = cell
    assert rate.get_child(f"{band}.{travel_class}")("2014-01-01") == 0


def test_receipts_are_outturn_statistics_outside_the_economy():
    parameter = CountryTaxBenefitSystem().parameters.get_child(
        "gov.hmrc.air_passenger_duty.statistics.receipts"
    )
    assert parameter.metadata["economy"] is False
    assert parameter.metadata["reference"]
    assert parameter("2025-01-01") == 4_618_000_000


SCOTTISH_EXCLUSION_DOCUMENTED = ("air_passenger_duty",) + tuple(
    f"firm_apd_passengers_{band}_{travel_class}" for band, travel_class in CELLS
)


@pytest.mark.parametrize("name", SCOTTISH_EXCLUSION_DOCUMENTED)
def test_documentation_leaves_out_scottish_departures_from_2027(name):
    # Scottish air departure tax is not modelled: from 2027-28 the inputs
    # leave out passengers departing airports in Scotland, so the
    # documentation is the only place the exclusion lives.
    variable = CountryTaxBenefitSystem().variables[name]
    assert "airports in Scotland" in variable.documentation
    assert "2027-28" in variable.documentation
    assert "s.17(7)" in variable.documentation
