from policyengine_uk.model_api import *


def hb_capped_childcare_charges(benunit, period, parameters):
    """Aggregate childcare spending capped using the existing age-based count."""
    expenses = max_(add(benunit, period, ["childcare_expenses"]), 0)
    count = benunit("num_relevant_children_for_housing_benefit_childcare", period)
    p = parameters(period).gov.dwp.tax_credits.working_tax_credit.elements
    cap = select([count == 1, count > 1], [p.childcare_1, p.childcare_2], default=0)
    return min_(expenses, cap * WEEKS_IN_YEAR)


class housing_benefit_applicable_income_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit childcare deduction"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Annual childcare deduction for Housing Benefit. The model caps "
        "reported charges using the number of children who meet the age rule "
        "and limits the deduction to the remaining earnings and eligible tax "
        "credits. It uses age eligibility as a proxy for which children "
        "receive paid care. Issue #2236 tracks the qualifying-care, work, "
        "leave and continuation conditions "
        "(https://github.com/PolicyEngine/policyengine-uk/issues/2236). "
        "The calculation holds household "
        "circumstances constant across the year."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/27",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/30",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/24",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )

    def formula(benunit, period, parameters):
        return min_(
            hb_capped_childcare_charges(benunit, period, parameters),
            benunit("housing_benefit_childcare_earnings_limit", period),
        )
