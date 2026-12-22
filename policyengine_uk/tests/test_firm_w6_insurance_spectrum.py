"""Gate for the W6 insurance and spectrum family: Flood Re Levy 1, the Motor
Insurers' Bureau levy and Ofcom's mobile spectrum annual licence fees.

Every new input defaults to 0, so with the inputs unset each charge is 0, even
under a reform to its parameters. A reform to one parameter moves only its own
charge. The charges reach the firm totals through the fee table's `variable`
rows, which the lead adds, so this file does not test the totals.
"""

import math

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

ALWAYS = "2015-01-01.2035-12-31"
CHARGES = ("firm_flood_re_levy", "firm_mib_levy", "firm_spectrum_licence_fees")

CPI_SEP_2024 = 134.2
CPI_AUG_2025 = 139.3
CPI_AUG_2026 = 143.6

# One reform per parameter, and the charge it should move.
REFORMS = {
    "gov.flood_re.levy_1.total": (200_000_000, "firm_flood_re_levy"),
    "gov.ofcom.spectrum.annual_licence_fee.rate.mhz_900": (
        1_100,
        "firm_spectrum_licence_fees",
    ),
    "gov.ofcom.spectrum.annual_licence_fee.rate.mhz_1800": (
        800,
        "firm_spectrum_licence_fees",
    ),
    "gov.ofcom.spectrum.annual_licence_fee.rate.mhz_2100": (
        800,
        "firm_spectrum_licence_fees",
    ),
    "gov.ofcom.spectrum.annual_licence_fee.cpi_latest": (
        150,
        "firm_spectrum_licence_fees",
    ),
}

FIRMS_WITHOUT_INPUTS = {
    "insurer": {"firm_turnover": {2026: 50_000_000}},
    "operator": {"firm_paybill": {2026: 1_000_000}},
}


def firms_with_inputs(year):
    return {
        "home_insurer": {
            "firm_flood_re_levy_share": {year: 0.05},
            "firm_home_insurance_premium": {year: 400_000_000},
        },
        "motor_insurer": {"firm_mib_levy_amount": {year: 12_345_678}},
        "operator": {
            "firm_mobile_spectrum_mhz_900": {year: 2 * 17.4},
            "firm_mobile_spectrum_mhz_1800": {year: 2 * 30},
            "firm_mobile_spectrum_mhz_2100": {year: 2 * 14.8},
        },
    }


# Variables are stored as float32, so sums of about £100m are held to the
# nearest £8: the spectrum cases compare to 2 parts in 10 million.


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def fee(rate, mhz, cpi):
    return math.floor(rate * mhz * 1_000 * cpi / CPI_SEP_2024)


# Hand-computed cases from the law


@pytest.mark.parametrize(
    "year, total",
    [
        (2015, 0),
        (2016, 180_000_000),
        (2021, 180_000_000),
        (2022, 135_000_000),
        (2024, 135_000_000),
        (2025, 160_000_000),
        (2026, 160_000_000),
        (2027, 160_000_000),
    ],
)
def test_flood_re_levy_is_total_times_share(year, total):
    # SI 2015/1902 reg 8: TL x X / Y, with X / Y supplied as 5%.
    simulation = Simulation(situation={"firms": firms_with_inputs(year)})
    assert values(simulation, "firm_flood_re_levy", year) == pytest.approx(
        [0.05 * total, 0, 0]
    )


def test_flood_re_levy_share_is_clipped():
    simulation = Simulation(
        situation={
            "firms": {
                "a": {"firm_flood_re_levy_share": {2026: 1.5}},
                "b": {"firm_flood_re_levy_share": {2026: -0.2}},
            }
        }
    )
    assert values(simulation, "firm_flood_re_levy", 2026).tolist() == [
        160_000_000,
        0,
    ]


def test_mib_levy_is_the_supplied_amount():
    simulation = Simulation(situation={"firms": firms_with_inputs(2026)})
    assert values(simulation, "firm_mib_levy", 2026).tolist() == [
        0,
        12_345_678,
        0,
    ]


def test_spectrum_fees_2026():
    # Payment of 31 October 2026: 900 MHz £1,032, 1800 MHz £760 and 2100 MHz
    # £722 per kHz, each x CPI Aug 2026 / CPI Sep 2024, rounded down.
    expected = (
        fee(1_032, 34.8, CPI_AUG_2026)
        + fee(760, 60, CPI_AUG_2026)
        + fee(722, 29.6, CPI_AUG_2026)
    )
    # 34,800 kHz x £1,032 x 143.6 / 134.2 = £38,429,157 (rounded down).
    assert fee(1_032, 34.8, CPI_AUG_2026) == 38_429_157
    simulation = Simulation(situation={"firms": firms_with_inputs(2026)})
    assert values(simulation, "firm_spectrum_licence_fees", 2026) == (
        pytest.approx([0, 0, expected], rel=2e-7)
    )


def test_spectrum_fees_2025_have_no_2100_annual_fee():
    # Payment of 31 October 2025: 900 and 1800 MHz only; the 2100 MHz annual
    # fee starts on 31 October 2026.
    expected = fee(1_032, 34.8, CPI_AUG_2025) + fee(760, 60, CPI_AUG_2025)
    simulation = Simulation(situation={"firms": firms_with_inputs(2025)})
    assert values(simulation, "firm_spectrum_licence_fees", 2025) == (
        pytest.approx([0, 0, expected], rel=2e-7)
    )


def test_spectrum_fees_2027_carry_the_2026_cpi():
    # The rates per kHz stand for 31 October 2027, but the CPI for that
    # payment is not yet published: the August 2026 value is carried forward.
    expected = (
        fee(1_032, 34.8, CPI_AUG_2026)
        + fee(760, 60, CPI_AUG_2026)
        + fee(722, 29.6, CPI_AUG_2026)
    )
    simulation = Simulation(situation={"firms": firms_with_inputs(2027)})
    assert values(simulation, "firm_spectrum_licence_fees", 2027) == (
        pytest.approx([0, 0, expected], rel=2e-7)
    )


def test_spectrum_fee_rounds_down_to_a_whole_pound():
    simulation = Simulation(
        situation={"firms": {"a": {"firm_mobile_spectrum_mhz_1800": {2026: 0.001}}}}
    )
    # 1 kHz x £760 x 143.6 / 134.2 = £813.24, rounded down to £813.
    assert values(simulation, "firm_spectrum_licence_fees", 2026).tolist() == [813]


def test_spectrum_fees_are_zero_before_2025():
    simulation = Simulation(situation={"firms": firms_with_inputs(2024)})
    assert values(simulation, "firm_spectrum_licence_fees", 2024).tolist() == [
        0,
        0,
        0,
    ]


# With the inputs unset


@pytest.mark.parametrize("variable", CHARGES)
@pytest.mark.parametrize("year", [2025, 2026, 2027])
def test_charges_are_zero_with_inputs_unset(variable, year):
    simulation = Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS})
    assert values(simulation, variable, year).tolist() == [0, 0]


@pytest.mark.parametrize("variable", CHARGES)
def test_reforms_leave_charges_at_zero_with_inputs_unset(variable):
    reform = {path: {ALWAYS: value} for path, (value, _) in REFORMS.items()}
    simulation = Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=reform)
    assert values(simulation, variable, 2026).tolist() == [0, 0]


# A reform to each parameter moves only its own charge


@pytest.mark.parametrize("path", sorted(REFORMS))
def test_a_reform_moves_only_its_own_charge(path):
    value, target = REFORMS[path]
    simulation = Simulation(
        situation={"firms": firms_with_inputs(2026)},
        reform={path: {ALWAYS: value}},
    )
    baseline = simulation.baseline
    changes = {
        variable: values(simulation, variable, 2026)
        - values(baseline, variable, 2026)
        for variable in CHARGES
    }
    assert changes[target].any(), target
    for variable, change in changes.items():
        if variable != target:
            assert not change.any(), variable


# Parameters


@pytest.mark.parametrize(
    "path",
    [
        "gov.flood_re.levy_1.total",
        "gov.ofcom.spectrum.annual_licence_fee.in_force",
        "gov.ofcom.spectrum.annual_licence_fee.rate.mhz_900",
        "gov.ofcom.spectrum.annual_licence_fee.rate.mhz_1800",
        "gov.ofcom.spectrum.annual_licence_fee.rate.mhz_2100",
        "gov.ofcom.spectrum.annual_licence_fee.cpi_base",
        "gov.ofcom.spectrum.annual_licence_fee.cpi_latest",
    ],
)
def test_parameters_have_metadata(path):
    parameter = CountryTaxBenefitSystem().parameters.get_child(path)
    assert parameter.description
    for key in ("unit", "label", "reference"):
        assert parameter.metadata.get(key), key
    for reference in parameter.metadata["reference"]:
        assert reference["title"] and reference["href"].startswith("https://")
