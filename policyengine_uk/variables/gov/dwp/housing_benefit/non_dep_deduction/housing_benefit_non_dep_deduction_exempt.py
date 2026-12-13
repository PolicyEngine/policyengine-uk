from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    has_earned_income,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    is_full_time_student_non_dep,
)


class housing_benefit_non_dep_deduction_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from Housing Benefit non-dependant deductions"
    documentation = (
        "Modelled exemptions: a full-time student (SI 2006/213 reg 74(7)(c)-(e); "
        "SI 2006/214 reg 55(7)(e)); a non-dependant on State Pension Credit "
        "(reg 74(10); reg 55(9)); and a non-dependant under 25 on Income "
        "Support or income-based JSA, or entitled to Universal Credit "
        "calculated on no earned income (reg 74(8); reg 55(8)). Supply "
        "has_own_uc_entitlement_without_earned_income for an independently "
        "established Universal Credit entitlement outside the modelled claim. "
        "Not modelled: "
        "a working student's summer vacation (reg 74(7)(d)), under-25s on "
        "assessment-phase income-related ESA (no ESA group input), youth "
        "training allowances, a normal home elsewhere, and absence in hospital, "
        "prison or on armed forces operations."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
        full_time_student = is_full_time_student_non_dep(person, period)
        # IS, income-based JSA and SPC count for the person they are payable
        # to (reg 2(1), (3)); Universal Credit for both joint claimants.
        on_pension_credit = person("is_on_pension_credit", period)
        on_legacy_income_related_benefit = person(
            "is_on_income_support", period
        ) | person("is_on_income_based_jsa", period)
        # Read entitlement before the cap and debt deductions for the claimants
        # the award assesses. DWP can reduce the payment to nil while
        # entitlement still qualifies for the exemption.
        entitled_to_universal_credit = person("is_uc_assessed_claimant", period) & (
            person.benunit("universal_credit_pre_benefit_cap", period) > 0
        )
        independent_uc_entitlement = person(
            "has_own_uc_entitlement_without_earned_income", period
        )
        universal_credit_without_earned_income = independent_uc_entitlement | (
            entitled_to_universal_credit & ~has_earned_income(person, period)
        )
        under_age_limit = person("age", period) < p.income_related_benefit_age_limit
        return (
            full_time_student
            | on_pension_credit
            | (
                under_age_limit
                & (
                    on_legacy_income_related_benefit
                    | universal_credit_without_earned_income
                )
            )
        )
