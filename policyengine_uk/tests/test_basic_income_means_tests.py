"""Basic income in the ordinary HB and CTR assessments, without UC or PC."""

import numpy as np
import pytest

from policyengine_uk import Simulation

SWITCH = "gov.contrib.ubi_center.basic_income.interactions."
AREAS = [("LONDON", "MERTON"), ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF")]


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("counted", [False, True])
@pytest.mark.parametrize("taxable", [False, True])
@pytest.mark.parametrize("year", [2024, 2026])
def test_basic_income_of_2000_for_a_worker_of_60(year, taxable, counted):
    """HB at 60 in 2024, CTR at 40 in 2026, and both at 70 alongside controls."""
    people, units, homes = {}, {}, {}
    expected = []
    expected_tax = []
    for age in (60 if year == 2024 else 40, 70):
        for region, council in AREAS:
            for amount in (0, 2_000):
                name = f"{region}_{age}_{amount}"
                people[name] = {
                    "age": {year: age},
                    "employment_income": {year: 17_570},
                    "state_pension": {year: 0},
                    "basic_income": {year: amount},
                }
                units[name] = {
                    "members": [name],
                    "would_claim_uc": {year: False},
                    "would_claim_pc": {year: False},
                }
                homes[name] = {
                    "members": [name],
                    "region": {year: region},
                    "local_authority": {year: council},
                }
                # £5,000 above the allowance and Class 1 threshold. Scotland
                # taxes its starter band at 19%. Single disregard £5 a week.
                starter = 2_306 if year == 2024 else 3_967
                tax = 1_000 - (starter * 0.01 if region == "SCOTLAND" else 0)
                ni = 400 if age < 70 else 0
                expected_tax.append(tax + (amount * 0.2 if taxable else 0))
                extra = amount * (0.8 if taxable else 1) if counted else 0
                expected.append(17_570 - tax - ni - 5 * 52 + extra)

    span = "2024-01-01.2026-12-31"
    simulation = Simulation(
        situation=dict(people=people, benunits=units, households=homes),
        reform={
            SWITCH + "include_in_means_tests": {span: counted},
            SWITCH + "include_in_taxable_income": {span: taxable},
        },
    )
    if year == 2024:
        income = simulation.calculate("housing_benefit_applicable_income", year)
    else:
        # Scotland and Wales use their own assessment at working age.
        devolved = simulation.calculate(
            "council_tax_reduction_devolved_working_age", year
        )
        np.testing.assert_array_equal(devolved, [False] * 2 + [True] * 4 + [False] * 6)
        income = np.where(
            devolved,
            simulation.calculate(
                "council_tax_reduction_working_age_applicable_income", year
            ),
            simulation.calculate("council_tax_reduction_applicable_income", year),
        )
    np.testing.assert_allclose(
        simulation.calculate("income_tax_before_winter_fuel_payment_charge", year),
        expected_tax,
        atol=0.005,
        rtol=0,
    )
    np.testing.assert_allclose(income, expected, atol=0.005, rtol=0)
    if not counted:
        np.testing.assert_array_equal(income[1::2], income[::2])
