from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import stored_as_input
from policyengine_uk.variables.gov.dwp.housing_benefit.num_relevant_children_for_housing_benefit_childcare import (
    childcare_age_conditions,
)
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    has_limited_capability_for_work,
    housing_benefit_award,
)


def childcare_work_condition(benunit, period, parameters):
    """Regulations 6 and 28(1)-(4), (11) and (14)."""
    person = benunit.members
    adult = person("is_claimant_or_partner", period)
    p = parameters(period).gov.dwp.housing_benefit.means_test.childcare
    working = adult & (
        (person("weekly_hours", period) >= p.work_hours)
        | person("housing_benefit_on_qualifying_parental_leave", period)
    )
    incapacitated = (
        person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
        | person("is_disabled_for_benefits", period)
        | person("esa_includes_support_component", period)
        | has_limited_capability_for_work(person, period)
    )
    for benefit in (
        "dla",
        "pip",
        "child_disability_payment",
        "adult_disability_payment",
        "armed_forces_independence_payment",
        "incapacity_benefit",
        "attendance_allowance",
        "sda",
    ):
        incapacitated = incapacitated | housing_benefit_award(
            person, period, parameters, benefit
        )
    # A calculated premium for the worker cannot qualify their partner.
    exception = benunit("housing_benefit_has_main_phase_esa", period)
    if stored_as_input(benunit, "disability_premium", period):
        exception = exception | (benunit("disability_premium", period) > 0)
    return benunit("housing_benefit_childcare_work_exception", period) | (
        benunit.any(working)
        & (exception | ~benunit.any(adult & ~working & ~incapacitated))
    )


def hb_capped_childcare_charges(benunit, period, parameters):
    """Apply the paid-child cap to families reached by the age extension."""
    expenses = max_(benunit.members("childcare_expenses", period), 0)
    count = benunit("num_relevant_children_for_housing_benefit_childcare", period)
    eligible, extended = childcare_age_conditions(benunit, period, parameters)
    affected = benunit.any(extended)
    total = benunit.sum(expenses)
    if affected.any():
        # Keep the existing approximation for other families (#2236). If
        # only adults report costs we cannot allocate them to children.
        adult = benunit.members("is_claimant_or_partner", period)
        itemised = benunit.any(~adult & (expenses > 0))
        works = childcare_work_condition(benunit, period, parameters)
        paid = (eligible | (extended & benunit.project(works))) & (expenses > 0)
        paid_count = where(itemised, benunit.sum(paid), count)
        charges = where(itemised, benunit.sum(expenses * paid), total)
        # If the extension fails, retain the original age-based cap for
        # the other children, including where only adults report charges.
        count = where(affected, where(works, paid_count, benunit.sum(eligible)), count)
        total = where(affected, charges, total)
    p = parameters(period).gov.dwp.tax_credits.working_tax_credit.elements
    cap = select([count == 1, count > 1], [p.childcare_1, p.childcare_2], default=0)
    return min_(total, cap * WEEKS_IN_YEAR)


class housing_benefit_applicable_income_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit applicable income childcare element"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Sum of positive childcare expenses, capped using the age-eligible "
        "child count and limited by remaining earnings plus WTC/CTC payments. "
        "The work condition applies only to the award-based age extension. "
        "When it succeeds count only paid children if itemised. Otherwise the child "
        "count approximates children with paid care and can overstate the "
        "cap when only one of several eligible children receives paid care. "
        "These qualifying-care rules are deferred in "
        "https://github.com/PolicyEngine/policyengine-uk/issues/2236. "
        "The annual calculation assumes constant household circumstances."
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
