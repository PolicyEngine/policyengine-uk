from policyengine_uk.model_api import *

from policyengine_uk.variables.gov.dwp.housing_benefit.childcare._relevant_childcare import (
    hb_childcare_assessment_date,
    hb_childcare_children,
    hb_itemised_childcare_charges,
)


def hb_capped_childcare_charges(benunit, period, parameters):
    """Cap relevant charges by the number of children receiving paid care."""
    person = benunit.members
    expenses = max_(person("childcare_expenses", period), 0)
    if not expenses.any():
        return benunit.empty_array()

    date = benunit.project(hb_childcare_assessment_date(benunit, period))
    eligible, birth = hb_childcare_children(benunit, period, parameters, date)
    charges = hb_itemised_childcare_charges(
        benunit, period, eligible, birth, date, expenses
    )
    paid_children = benunit.sum(charges > 0)
    unattributed = benunit.sum(expenses * person("is_claimant_or_partner", period))
    # If an adult also reports spending, use the known paid children first.
    # Adult-only spending cannot identify which of the eligible children receive care.
    estimated_children = benunit(
        "num_relevant_children_for_housing_benefit_childcare", period
    )
    count = where(
        paid_children > 0, paid_children, where(unattributed > 0, estimated_children, 0)
    )
    total = benunit.sum(charges) + unattributed
    p = parameters(period).gov.dwp.tax_credits.working_tax_credit.elements
    cap = select([count == 1, count > 1], [p.childcare_1, p.childcare_2], default=0)
    return min_(total, cap * WEEKS_IN_YEAR) * benunit(
        "housing_benefit_childcare_work_condition", period
    )


class housing_benefit_applicable_income_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit applicable income childcare element"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Relevant childcare charges after the provider, payment, child and work "
        "tests, capped by the number of children receiving paid care and limited "
        "by the remaining earnings and tax credits. For an itemised assessment, "
        "record spending on the children and provide the provider categories "
        "and any excluded portions. Report each charge once. The model assumes "
        "qualifying providers for unattributed claimant or partner spending. "
        "It uses the known paid children for the cap, or the eligible children "
        "when only unattributed spending qualifies. The annual "
        "calculation uses one assessment date and average charges."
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
