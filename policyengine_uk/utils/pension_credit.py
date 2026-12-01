from policyengine_core.model_api import max_

from policyengine_uk.utils.dates import MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR


def reached_spa_before_savings_credit_cutoff(person, period, parameters):
    """Whether the person reached State Pension age before 6 April of the cutoff year."""
    cutoff_year = parameters(period).gov.dwp.pension_credit.savings_credit.cutoff_year
    months_from_cutoff = (
        12 * (period.start.year - cutoff_year) + MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR
    )
    return person("months_since_state_pension_age", period) > months_from_cutoff


def employed_earnings_sources(parameters, period) -> list:
    """Employment income and the statutory payments that the State Pension
    Credit Regulations 2002 reg. 17A(2) make earnings of an employed earner.

    The Schedule VI earnings disregard and the income tax payable on earnings
    (pension_credit_earnings_income_tax) both read this one list.
    """
    guarantee_credit = parameters(period).gov.dwp.pension_credit.guarantee_credit
    return ["employment_income"] + list(guarantee_credit.statutory_payments)


def gross_pension_credit_earnings(person, period, guarantee_credit):
    """Count each person’s earnings source at no less than nil."""
    sources = (*guarantee_credit.earnings_sources, *guarantee_credit.statutory_payments)
    return sum(max_(0, person(source, period)) for source in sources)
