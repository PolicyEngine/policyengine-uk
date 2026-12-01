import pytest

from policyengine_uk import CountryTaxBenefitSystem


@pytest.fixture(scope="module")
def pension_credit_rates():
    tax_benefit_system = CountryTaxBenefitSystem()
    tax_benefit_system.reset_parameters()
    return tax_benefit_system.parameters.gov.dwp.pension_credit


def test_capital_disregard_rises_on_2_november_2009(pension_credit_rates):
    threshold = pension_credit_rates.income.capital.lower_threshold
    assert threshold("2009-11-01") == 6_000
    assert threshold("2009-11-02") == 10_000


def test_half_of_pension_contributions_is_disregarded_from_6_october_2003(
    pension_credit_rates,
):
    deduction = pension_credit_rates.income.pension_contributions_deduction
    assert deduction("2003-10-05") is None
    assert deduction("2003-10-06") == 0.5


def test_savings_credit_minimum_age_applies_from_6_october_2003(pension_credit_rates):
    age = pension_credit_rates.savings_credit.minimum_age
    assert age("2003-10-05") is None
    assert age("2003-10-06") == 65


def test_savings_credit_cutoff_applies_from_6_april_2016(pension_credit_rates):
    cutoff = pension_credit_rates.savings_credit.cutoff_year
    assert cutoff("2016-04-05") is None
    assert cutoff("2016-04-06") == 2016


@pytest.mark.parametrize(("name", "value"), [("phase_in", 0.6), ("phase_out", 0.4)])
def test_savings_credit_rates_apply_from_6_october_2003(
    pension_credit_rates, name, value
):
    rate = getattr(pension_credit_rates.savings_credit.rate, name)
    assert rate("2003-10-05") is None
    assert rate("2003-10-06") == value


def test_savings_credit_adds_esa_to_existing_exclusions_on_27_october_2008(
    pension_credit_rates,
):
    exclusions = pension_credit_rates.savings_credit.excluded_income
    original = {
        "working_tax_credit",
        "incapacity_benefit",
        "jsa_contrib",
        "sda",
        "maternity_allowance",
        "spousal_maintenance_income",
    }
    assert exclusions("2003-10-05") is None
    assert set(exclusions("2003-10-06")) == original
    assert set(exclusions("2008-10-26")) == original
    assert set(exclusions("2008-10-27")) == original | {"esa_contrib"}


@pytest.mark.parametrize(
    ("name", "status", "previous", "current"),
    [
        ("threshold", "SINGLE", 198.27, 208.07),
        ("threshold", "COUPLE", 314.34, 329.75),
        ("maximum", "SINGLE", 17.30, 17.96),
        ("maximum", "COUPLE", 19.36, 20.10),
    ],
)
def test_savings_credit_rates_follow_the_benefit_week_start(
    pension_credit_rates, name, status, previous, current
):
    rate = getattr(getattr(pension_credit_rates.savings_credit, name), status)
    first_2025_entry = next(
        entry for entry in rate.values_list if entry.instant_str.startswith("2025")
    )
    assert first_2025_entry.instant_str == "2025-04-07"
    assert rate("2025-04-07") == previous
    assert rate("2026-04-05") == previous
    assert rate("2026-04-06") == current


@pytest.mark.parametrize(
    ("name", "status", "previous", "current"),
    [
        ("threshold", "SINGLE", 189.80, 198.27),
        ("threshold", "COUPLE", 301.22, 314.34),
        ("maximum", "SINGLE", 17.01, 17.30),
        ("maximum", "COUPLE", 19.04, 19.36),
    ],
)
def test_processed_savings_credit_rates_at_the_2025_boundary(
    name, status, previous, current
):
    path = f"gov.dwp.pension_credit.savings_credit.{name}.{status}"
    timeline = CountryTaxBenefitSystem().projected_timelines[path]
    for date, expected in (("2025-04-06", previous), ("2025-04-07", current)):
        assert (
            next(entry.value for entry in timeline if entry.instant_str <= date)
            == expected
        )
