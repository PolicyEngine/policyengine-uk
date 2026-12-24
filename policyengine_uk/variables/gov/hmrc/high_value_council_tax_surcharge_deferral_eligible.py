from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    SECURED_DEBT,
    exact_amount,
    exact_total,
)


class high_value_council_tax_surcharge_deferral_eligible(Variable):
    value_type = bool
    entity = Household
    label = "Eligible to defer the High Value Council Tax Surcharge"
    documentation = (
        "Whether a household that owes the surcharge on its main home can "
        "defer it: its income is at or below the income limit, or its capital "
        "is at or below the capital limit, or a member meets the disability "
        "criteria. The criteria are those the government confirmed on 28 "
        "October 2026; regulations are to follow in 2027. The disability "
        "criteria are Council Tax's own: a certified severe mental impairment "
        "with a qualifying benefit, or a home with a room or space a disabled "
        "resident needs. The data hold neither, so "
        "is_severely_disabled_for_benefits stands in for them. The check that "
        "the home has enough equity to secure the debt is not modelled. Set "
        "this variable directly where the household's eligibility is known."
    )
    definition_period = YEAR
    reference = [
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/outcome/high-value-council-tax-surcharge-summary-of-responses-and-government-response",
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/1992/548/article/3",
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/3",
    ]

    def formula(household, period, parameters):
        if period.start.year < 2028:
            return False
        gov = parameters(period).gov
        p = gov.hmrc.council_tax.high_value_surcharge.deferral

        income = add(household, period, p.income.sources)
        meets_income_test = income <= p.income.limit

        # Pension-age Housing Benefit and Council Tax Support value capital in
        # the same words: less 10% where a sale would have expenses, then less
        # any debt secured on it (SI 2006/214 reg. 45; SI 2012/2885 Sch. 1
        # para. 32).
        sale_expenses = gov.dwp.housing_benefit.means_test.capital.sale_expenses
        capital = 0
        for source in p.capital.sources:
            value = max_(0, exact_amount(add(household, period, [source])))
            if source in sale_expenses.sources:
                value = value * (1 - sale_expenses.rate)
            if source in SECURED_DEBT:
                debt = max_(0, exact_amount(household(SECURED_DEBT[source], period)))
                value = max_(0, value - debt)
            capital = capital + value
        meets_capital_test = exact_total(capital) <= p.capital.limit

        if p.require_both_tests:
            meets_means_test = meets_income_test & meets_capital_test
        else:
            meets_means_test = meets_income_test | meets_capital_test

        meets_disability_criteria = p.disability_route & household.any(
            household.members("is_severely_disabled_for_benefits", period)
        )

        owes_surcharge = (
            household("high_value_council_tax_surcharge_liability", period) > 0
        )
        return owes_surcharge & (meets_means_test | meets_disability_criteria)
