"""Gate for the W6 mandates family: payments for shortfalls under the vehicle
emissions trading schemes (ZEV mandate and non-ZEV CO2 schemes), the
heavy-duty vehicle CO2 standards, the Clean Heat Market Mechanism, the RTFO
and the SAF mandate.

Each payment is a firm-supplied shortfall times a rate read from the law.
Every input defaults to 0, so with the inputs unset each payment is 0, even
under a reform to its rate. A reform to one rate moves only its own payment.
The payments reach the firm totals through the fee table's `variable` rows,
which the lead adds, so this file does not test the totals.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ALWAYS = "2015-01-01.2035-12-31"
YEARS = (2026, 2027)

VETS = "gov.dft.vehicle_emissions_trading"

# payment variable: (shortfall input, rate parameter)
PAYMENTS = {
    "firm_zev_mandate_car_payment": (
        "firm_zev_car_allowance_shortfall",
        f"{VETS}.crts.payment_per_unit",
    ),
    "firm_zev_mandate_van_payment": (
        "firm_zev_van_allowance_shortfall",
        f"{VETS}.vrts.payment_per_unit",
    ),
    "firm_non_zev_co2_car_payment": (
        "firm_non_zev_co2_car_shortfall",
        f"{VETS}.ccts.payment_per_unit",
    ),
    "firm_non_zev_co2_van_payment": (
        "firm_non_zev_co2_van_shortfall",
        f"{VETS}.vcts.payment_per_unit",
    ),
    "firm_hdv_co2_premium": (
        "firm_hdv_excess_co2_emissions",
        "gov.dft.hdv_co2_standards.excess_emissions_premium",
    ),
    "firm_clean_heat_payment_in_lieu": (
        "firm_clean_heat_unmet_target_units",
        "gov.desnz.clean_heat.payment_per_unmet_unit",
    ),
    "firm_rtfo_buy_out": (
        "firm_rtfo_main_obligation_shortfall_litres",
        "gov.dft.rtfo.main_obligation_buy_out_price",
    ),
    "firm_rtfo_development_fuel_buy_out": (
        "firm_rtfo_development_fuel_shortfall_litres",
        "gov.dft.rtfo.development_fuel_buy_out_price",
    ),
    "firm_saf_buy_out": (
        "firm_saf_main_obligation_shortfall_mj",
        "gov.dft.saf_mandate.main_obligation_buy_out_price",
    ),
    "firm_saf_ptl_buy_out": (
        "firm_saf_ptl_obligation_shortfall_mj",
        "gov.dft.saf_mandate.ptl_buy_out_price",
    ),
}

# Rates in force in 2026 and 2027, from the law.
RATES = {
    "firm_zev_mandate_car_payment": 12_000,  # SI 2023/1394 art 28(2)
    "firm_zev_mandate_van_payment": 15_000,  # art 60(2)
    "firm_non_zev_co2_car_payment": 86,  # art 39(2)
    "firm_non_zev_co2_van_payment": 86,  # art 71(2)
    "firm_hdv_co2_premium": 3_830,  # Reg (EU) 2019/1242 art 8(1)(a)
    "firm_clean_heat_payment_in_lieu": 500,  # SI 2025/81 reg 28(1)
    "firm_rtfo_buy_out": 0.50,  # SI 2007/3072 art 21(7) step 4
    "firm_rtfo_development_fuel_buy_out": 0.80,  # art 21(7) step 3
    "firm_saf_buy_out": 0.137,  # SI 2024/1187 art 21(9) step 4
    "firm_saf_ptl_buy_out": 0.145,  # art 21(9) step 3
}

SHORTFALL = 1_000


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def one_firm(year, **inputs):
    firm = {name: {year: value} for name, value in inputs.items()}
    return Simulation(situation={"firms": {"firm": firm}})


def all_shortfalls(years=YEARS):
    return {
        shortfall: {year: SHORTFALL for year in years}
        for shortfall, _ in PAYMENTS.values()
    }


@pytest.fixture(scope="module")
def baseline():
    return Simulation(
        situation={
            "firms": {
                "obligated": all_shortfalls(),
                "unset": {"firm_turnover": {year: 2_000_000 for year in YEARS}},
            }
        }
    )


# Hand-computed cases from the law


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("variable", sorted(PAYMENTS))
def test_payment_is_shortfall_times_rate(baseline, variable, year):
    assert values(baseline, variable, year) == pytest.approx(
        [SHORTFALL * RATES[variable], 0]
    )


def test_zev_car_2026_hand_case():
    # 250 cars short of allowances and credits x £12,000.
    simulation = one_firm(2026, firm_zev_car_allowance_shortfall=250)
    assert values(simulation, "firm_zev_mandate_car_payment", 2026) == [3_000_000]


@pytest.mark.parametrize(
    "variable, year, rate",
    [
        ("firm_zev_mandate_car_payment", 2024, 15_000),  # art 28(2A)
        ("firm_zev_mandate_car_payment", 2025, 12_000),
        ("firm_zev_mandate_van_payment", 2024, 9_000),  # art 60(3)
        ("firm_zev_mandate_van_payment", 2025, 15_000),
        ("firm_zev_mandate_car_payment", 2030, 12_000),
        # The trading period ends on 31 December 2030 (art 3(1)).
        ("firm_zev_mandate_car_payment", 2031, 0),
        ("firm_non_zev_co2_van_payment", 2031, 0),
        # HDV premium: nothing before 2025, £6,130 from 2030.
        ("firm_hdv_co2_premium", 2024, 0),
        ("firm_hdv_co2_premium", 2030, 6_130),
        # Clean heat scheme years 2025 to 2028 only.
        ("firm_clean_heat_payment_in_lieu", 2028, 500),
        ("firm_clean_heat_payment_in_lieu", 2029, 0),
        # RTFO main obligation: £0.30 for periods to 2020.
        ("firm_rtfo_buy_out", 2020, 0.30),
        ("firm_rtfo_buy_out", 2032, 0.50),
        ("firm_rtfo_development_fuel_buy_out", 2017, 0),
        # Nothing before each scheme starts.
        ("firm_zev_mandate_car_payment", 2023, 0),
        ("firm_clean_heat_payment_in_lieu", 2024, 0),
        # SAF mandate from 1 January 2025.
        ("firm_saf_buy_out", 2024, 0),
        ("firm_saf_buy_out", 2040, 0.137),
    ],
)
def test_rate_in_other_years(variable, year, rate):
    shortfall = PAYMENTS[variable][0]
    simulation = one_firm(year, **{shortfall: SHORTFALL})
    assert values(simulation, variable, year) == pytest.approx([SHORTFALL * rate])


def test_negative_shortfall_pays_nothing():
    simulation = one_firm(2026, firm_rtfo_main_obligation_shortfall_litres=-5_000)
    assert values(simulation, "firm_rtfo_buy_out", 2026) == [0]


def test_obligation_parameters_match_the_law():
    p = Simulation(situation={"firms": {"firm": {}}}).tax_benefit_system.parameters
    # ZEV targets: 1 - non-ZEV allowance share (SI 2023/1394 Sch 6).
    crts = p.gov.dft.vehicle_emissions_trading.crts.non_zev_allowance_share
    vrts = p.gov.dft.vehicle_emissions_trading.vrts.non_zev_allowance_share
    assert [1 - crts(f"{y}-04-30") for y in (2026, 2027, 2028)] == pytest.approx(
        [0.33, 0.38, 0.52]
    )
    assert [1 - vrts(f"{y}-04-30") for y in (2026, 2027, 2028)] == pytest.approx(
        [0.24, 0.34, 0.46]
    )
    clean_heat = p.gov.desnz.clean_heat.target_rate
    assert clean_heat("2025-04-30") == 0.06
    assert clean_heat("2026-04-30") == 0.08
    rtfo = p.gov.dft.rtfo
    assert rtfo.main_obligation_rate("2026-04-30") == pytest.approx(0.14552)
    assert rtfo.development_fuel_target_rate("2027-04-30") == pytest.approx(0.02109)
    saf = p.gov.dft.saf_mandate
    assert [saf.main_obligation_rate(f"{y}-04-30") for y in (2026, 2027, 2028)] == (
        pytest.approx([0.03734, 0.05485, 0.07082])
    )
    assert [saf.ptl_obligation_rate(f"{y}-04-30") for y in (2026, 2027, 2028)] == (
        pytest.approx([0, 0, 0.00215])
    )


# Zero with the inputs unset


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("variable", sorted(PAYMENTS))
def test_zero_with_inputs_unset(baseline, variable, year):
    assert values(baseline, variable, year)[1] == 0


@pytest.mark.parametrize("variable", sorted(PAYMENTS))
def test_zero_with_inputs_unset_under_rate_reform(variable):
    reform = {rate: {ALWAYS: 1_000_000} for _, rate in PAYMENTS.values()}
    simulation = Simulation(
        situation={"firms": {"firm": {"firm_turnover": {2026: 1}}}}, reform=reform
    )
    for year in YEARS:
        assert values(simulation, variable, year).tolist() == [0]


# A reform to each rate moves only its own variable


@pytest.mark.parametrize("variable", sorted(PAYMENTS))
def test_a_reform_moves_only_its_own_variable(variable):
    rate = PAYMENTS[variable][1]
    simulation = Simulation(
        situation={"firms": {"obligated": all_shortfalls((2026,))}},
        reform={rate: {ALWAYS: 2 * RATES[variable]}},
    )
    for other in PAYMENTS:
        change = values(simulation, other, 2026) - values(
            simulation.baseline, other, 2026
        )
        if other == variable:
            assert change == pytest.approx([SHORTFALL * RATES[variable]])
        else:
            assert not change.any(), other


@pytest.mark.parametrize("year", (2015, 2019, 2023, 2028, 2035))
def test_every_payment_resolves_in_other_years(year):
    simulation = Simulation(situation={"firms": {"obligated": all_shortfalls((year,))}})
    for variable in PAYMENTS:
        assert np.isfinite(values(simulation, variable, year)).all(), variable
