from policyengine_uk.model_api import *


class WTC_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit childcare element"
    documentation = (
        "Annual qualifying charges are capped by the number of eligible children "
        "with paid charges. Charges entered on a claimant are treated as "
        "unallocated family charges and use the one-child cap unless at least "
        "two eligible children have their own charges."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/13",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/14",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/20",
    )
    unit = GBP
    defined_for = "is_WTC_eligible"

    def formula(benunit, period, parameters):
        WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
        person = benunit.members
        claimant = person("is_claimant_or_partner", period)
        working = claimant & (person("weekly_hours", period) >= WTC.min_hours.lower)
        partner_exception = (
            claimant
            & ~working
            & person("meets_wtc_childcare_partner_exception", period)
        )
        meets_work_test = benunit("is_single", period) | (
            (benunit.sum(working) >= 2)
            | (benunit.any(working) & benunit.any(partner_exception))
        )

        child = person("is_child_for_working_tax_credit_childcare_element", period)
        charges = max_(0, person("childcare_expenses", period))
        children_with_charges = benunit.sum(child & (charges > 0))
        weekly_cap = where(
            children_with_charges >= 2,
            WTC.elements.childcare_2,
            WTC.elements.childcare_1,
        )
        eligible_expenses = benunit.sum(where(child | claimant, charges, 0))
        return (
            meets_work_test
            * benunit.any(child)
            * WTC.elements.childcare_coverage
            * min_(weekly_cap * WEEKS_IN_YEAR, eligible_expenses)
        )
