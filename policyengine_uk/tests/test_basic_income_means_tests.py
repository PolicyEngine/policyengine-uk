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


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("weekly", [False, True])
def test_excluded_taxable_payment_in_merton(weekly):
    # £5 x 52 exhausts the wages. Only maintenance counts. The pension
    # bears (£13,570 - £12,570) x 20% even though rent reaches the 40% band.
    span = "2026-01-01.2026-12-31"
    reform = {
        SWITCH + "include_in_means_tests": {span: False},
        SWITCH + "include_in_taxable_income": {span: True},
    }
    if weekly:
        reform["gov.contrib.ubi_center.basic_income.amount.flat"] = {span: 300}
    simulation = merton_simulation(
        reform,
        [
            dict(age=60, employment_income=260, spousal_maintenance_income=10_000),
            dict(age=60, employment_income=260),
            dict(age=70, private_pension_income=13_570, property_income=40_000),
        ],
        None if weekly else [14_000, 14_000, 2_000],
    )
    # Annual maxima less 65% and 20% of excess over £95.55 or £238 a week.
    expected = {
        "basic_income": [15_600] * 3 if weekly else [14_000, 14_000, 2_000],
        "housing_benefit_applicable_income": [10_000, 0, 13_370],
        "council_tax_reduction_applicable_income": [10_000, 0, 13_370],
        "council_tax_reduction_tax_deduction": [0, 0, 200],
        # The working-age awards end on 30 June 2026: 86 of 365 days.
        "housing_benefit_pre_benefit_cap": [
            9729.59 * 86 / 365,
            13_000 * 86 / 365,
            12353.90,
        ],
        "council_tax_benefit": [1993.72, 3000, 2801.20],
    }
    actual = [simulation.calculate(name, 2026) for name in expected]
    np.testing.assert_allclose(actual, list(expected.values()), atol=0.005, rtol=0)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_counted_payment_is_other_income_without_wages():
    span = "2026-01-01.2026-12-31"
    simulation = merton_simulation(
        {
            SWITCH + "include_in_means_tests": {span: True},
            SWITCH + "include_in_taxable_income": {span: False},
        },
        [dict(age=60)],
        [2_000],
    )
    for scheme in ("housing_benefit", "council_tax_reduction"):
        np.testing.assert_array_equal(
            simulation.calculate(scheme + "_applicable_income", 2026), [2_000]
        )
    bi = simulation.tax_benefit_system.parameters.gov.contrib.ubi_center.basic_income
    assert "other income" in bi.interactions.include_in_means_tests.description


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_counted_taxable_payment_preserves_disregard_on_low_wages():
    span = "2026-01-01.2026-12-31"
    simulation = merton_simulation(
        {
            SWITCH + "include_in_means_tests": {span: True},
            SWITCH + "include_in_taxable_income": {span: True},
        },
        [dict(age=age, employment_income=260) for age in (60, 72)],
        [14_000, 14_000],
    )
    # Tax is (£14,260 - £12,570) x 20% = £338. Wages bear £338 x
    # 260 / 14,260. The £5 weekly disregard covers all £253.84 left.
    for scheme in ("housing_benefit", "council_tax_reduction"):
        income = simulation.calculate(scheme + "_applicable_income", 2026)
        # Working-age Merton CTR uses its own tax calculation.
        expected = (
            [13_668.16, 13_668.16]
            if scheme == "housing_benefit"
            else [13_714, 13_668.16]
        )
        np.testing.assert_allclose(income, expected, atol=0.005, rtol=0)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("counted", [False, True])
@pytest.mark.parametrize("taxable", [False, True])
def test_payment_beside_a_payslip_and_a_pension(taxable, counted):
    """The payslip gives the tax on pay; other income bears the rest.

    An excluded payment leaves the assessment as it is without one, to the bit.
    A counted one of £2,000 adds £2,000, or £1,600 after 20% tax.
    """
    span = "2026-01-01.2026-12-31"
    claimant = dict(age=60, employment_income=17_570, employment_income_tax_paid=1_000)
    cases = [
        {**claimant, **other}
        for other in (
            {},
            {"private_pension_income": 3_000},
            {"age": 70},
            {"age": 70, "private_pension_income": 3_000},
        )
        for _ in range(2)
    ]
    simulation = merton_simulation(
        {
            SWITCH + "include_in_means_tests": {span: counted},
            SWITCH + "include_in_taxable_income": {span: taxable},
        },
        cases,
        [0, 2_000] * 4,
    )
    income = simulation.calculate("housing_benefit_applicable_income", 2026)
    # £17,570 less £1,000 of tax, £400 of National Insurance below State Pension
    # age, and £5 a week. The pension adds £3,000 less 20%.
    np.testing.assert_allclose(income[::2], [15_910, 18_310, 16_310, 18_710], atol=0.01)
    if counted:
        extra = 1_600 if taxable else 2_000
        np.testing.assert_allclose(income[1::2] - income[::2], extra, atol=0.01)
    else:
        np.testing.assert_array_equal(income[1::2], income[::2])


def merton_simulation(reform, cases, amounts):
    people, units, homes = {}, {}, {}
    for index, case in enumerate(cases):
        name = f"adult_{index}"
        if amounts is not None:
            case["basic_income"] = amounts[index]
        people[name] = {key: {2026: value} for key, value in case.items()}
        people[name]["state_pension"] = {2026: 0}
        units[name] = {
            "members": [name],
            "would_claim_uc": {2026: False},
            "would_claim_pc": {2026: False},
            "housing_benefit_eligible": {2026: True},
            "would_claim_housing_benefit": {2026: True},
            "housing_benefit_eligible_rent": {2026: 13_000},
        }
        homes[name] = {
            "members": [name],
            "region": {2026: "LONDON"},
            "local_authority": {2026: "MERTON"},
            "council_tax_reduction_maximum_eligible_liability": {2026: 3_000},
        }
    return Simulation(
        situation=dict(people=people, benunits=units, households=homes), reform=reform
    )
