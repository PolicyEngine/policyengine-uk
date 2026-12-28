"""National Insurance when a reform starts two of a scale's bands together.

Cores before 3.49.26 added the two bands' rates together, and 3.49.26 to
3.49.42 refuse a scale with two bands at one threshold
(policyengine-core#766), so these tests check the amounts as well as that
nothing is raised. From 3.49.43 core itself applies the upper band's rate
from that threshold (policyengine-core#864). Amounts are worked by hand.
"""

import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

NI = "gov.hmrc.national_insurance."
ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
BASIC_RATE_LIMIT = "gov.hmrc.income_tax.rates.uk[1].threshold"
PRIMARY_THRESHOLD = NI + "class_1.thresholds.primary_threshold"
UPPER_EARNINGS_LIMIT = NI + "class_1.thresholds.upper_earnings_limit"
ALL_YEARS = "2026-01-01.2100-12-31"
# The first tax year whose National Insurance thresholds follow the allowance.
ALIGNED_YEAR = 2031


def simulation(year, reform, **inputs):
    person = {"age": {year: 40}}
    person.update({name: {year: value} for name, value in inputs.items()})
    return Simulation(situation={"people": {"person": person}}, reform=reform)


def amount(sim, variable, year):
    return float(sim.calculate(variable, year)[0])


def test_no_personal_allowance_before_the_thresholds_follow_it():
    """The thresholds are stated to 2030-31, so only income tax changes."""
    sim = simulation(2026, {ALLOWANCE: {ALL_YEARS: 0}}, employment_income=60_000)
    # 37,700 x 20% + 22,300 x 40%
    assert amount(sim, "income_tax", 2026) == pytest.approx(16_460, abs=0.01)
    # 12 months of 8% from 241.73 to 966.73 a week and 2% above, x 52 / 12
    expected = 52 * (0.08 * (966.73 - 241.73) + 0.02 * (60_000 / 52 - 966.73))
    assert amount(sim, "ni_class_1_employee", 2026) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("allowance", [0, 12_570])
def test_the_thresholds_follow_the_allowance_down_to_zero(allowance):
    reform = {ALLOWANCE: {ALL_YEARS: allowance}, BASIC_RATE_LIMIT: {ALL_YEARS: 37_700}}
    employee = simulation(ALIGNED_YEAR, reform, employment_income=60_000)
    trader = simulation(ALIGNED_YEAR, reform, self_employment_income=60_000)
    # From 2029-30 the model lowers everyone's pay a little for the cap on
    # salary sacrifice, so read the pay it charges.
    pay = amount(employee, "employment_income", ALIGNED_YEAR)
    assert 59_000 < pay <= 60_000
    for sim, income, contributions, main_rate in (
        (employee, pay, "ni_class_1_employee", 0.08),
        (trader, 60_000, "ni_class_4", 0.06),
    ):
        higher = income - allowance - 37_700
        assert amount(sim, "income_tax", ALIGNED_YEAR) == pytest.approx(
            37_700 * 0.2 + higher * 0.4, abs=0.01
        )
        # The weekly Class 1 thresholds are rounded to the penny.
        assert amount(sim, contributions, ALIGNED_YEAR) == pytest.approx(
            37_700 * main_rate + higher * 0.02, abs=0.05
        )


@pytest.mark.parametrize(
    "path, lower, upper, rates",
    [
        ("class_1.employee_scale", 0, 967, [0.08, 0.02]),
        ("class_1.employee_scale", 967, 967, [0, 0.02]),
        ("class_1.employee_scale", 0, 0, [0.02]),
        ("class_1.employer_scale", 0, None, [0.15]),
        ("class_4.contribution_scale", 0, 50_270, [0.06, 0.02]),
        ("class_4.contribution_scale", 50_270, 50_270, [0, 0.02]),
    ],
)
def test_the_upper_band_alone_applies_where_two_bands_start(path, lower, upper, rates):
    scale = CountryTaxBenefitSystem().parameters.get_child(NI + path)
    thresholds = [lower] if upper is None else [lower, upper]
    for bracket, threshold in zip(scale.brackets[1:], thresholds, strict=True):
        bracket.threshold.update(period="year:2026:1", value=threshold)
    at_instant = scale("2026-06-01")
    assert list(at_instant.thresholds) == sorted({0, *thresholds})
    assert list(at_instant.rates) == pytest.approx(rates)
    # Formulas read each band by its place, so every band is still listed.
    assert [band.threshold for band in at_instant.components] == [0, *thresholds]


def test_the_salary_sacrifice_charge_uses_the_upper_band_where_two_start():
    """Primary threshold and upper limit both 200 a week: 2% on all pay above."""
    both = {PRIMARY_THRESHOLD: {ALL_YEARS: 200}, UPPER_EARNINGS_LIMIT: {ALL_YEARS: 200}}
    sim = simulation(
        ALIGNED_YEAR,
        both,
        employment_income=60_000,
        pension_contributions_via_salary_sacrifice=10_000,
    )
    excess = amount(sim, "salary_sacrifice_pension_ni_excess", ALIGNED_YEAR)
    assert excess > 0
    charge = amount(sim, "salary_sacrifice_pension_ni_employee", ALIGNED_YEAR)
    assert charge == pytest.approx(excess * 0.02, abs=0.01)
