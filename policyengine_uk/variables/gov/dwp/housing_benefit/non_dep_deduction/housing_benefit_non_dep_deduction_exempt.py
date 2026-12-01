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
        "Whether the model exempts an individual from a Housing Benefit "
        "non-dependant deduction. It uses current education or the higher-education "
        "flag as a proxy for full-time study and exempts "
        "Pension Credit recipients. For people under 25 it also exempts those "
        "on Income Support, income-based Jobseeker's Allowance or Universal "
        "Credit assessed without earned income. For Universal Credit, the model "
        "checks for a positive award before the benefit cap and deductions and "
        "tests the individual non-dependant's own assessed Universal Credit "
        "earned income. The model uses this rent-support test throughout. "
        "Northern Ireland has separate rate "
        "rebate rules. The statutory tests also cover study terms and "
        "holidays, qualifying youth training and ESA awards, a normal home "
        "elsewhere and certain absences."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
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
        universal_credit_without_earned_income = (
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
