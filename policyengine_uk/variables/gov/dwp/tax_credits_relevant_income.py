from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class tax_credits_relevant_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant income for Tax Credits"
    documentation = (
        "The income a tax credit award is based on (TCA 2002 s.7(3)), before "
        "s.7(2) lifts the income test. It is the previous year's income where "
        "the current year's is no more than the rise disregard above it or "
        "the fall disregard below it. After a bigger rise it is the current "
        "year's income less the rise disregard, and after a bigger fall the "
        "current year's plus the fall disregard. Where "
        "tax_credits_previous_year_income is not entered, it is the current "
        "year's income unchanged. Both incomes are after grossed-up Gift Aid "
        "and gross member pension contributions."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/7",
        "https://www.legislation.gov.uk/uksi/2002/2006/regulation/3",
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/5",
    )

    def formula(benunit, period, parameters):
        means_test = parameters(period).gov.dwp.tax_credits.means_test
        current = benunit("tax_credits_current_year_income", period)
        previous = benunit("tax_credits_previous_year_income", period)
        if not np.any(previous >= 0):
            return current

        net = exact_amount(current)
        # Section 7(3)(a) to (d) together keep the previous year's income
        # within the two disregards of the current year's.
        lowest = net - means_test.income_rise_disregard
        highest = net + means_test.income_fall_disregard
        compared = min_(max_(exact_amount(previous), lowest), highest)
        return where(previous >= 0, compared, current)
