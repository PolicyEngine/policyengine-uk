from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    has_earned_income,
    lives_elsewhere,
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
        "Support, income-based JSA or income-related ESA in its assessment "
        "phase (is_in_esa_assessment_phase), or entitled to Universal Credit "
        "calculated on no earned income (reg 74(8); reg 55(8)); the "
        "claimant's son, daughter or step-child who is away on armed forces "
        "operations (reg 74(7)(g); reg 55(7)(g); "
        "is_away_on_armed_forces_operations); a hospital patient of more "
        "than 52 weeks (reg 74(7)(f); reg 55(7)(f); "
        "is_hospital_patient_for_over_52_weeks); and someone whose normal "
        "home is elsewhere (reg 74(7)(a); reg 55(7)(a); "
        "has_normal_home_elsewhere). Not modelled: "
        "a working student's summer vacation (reg 74(7)(d)), youth training "
        "allowances, and absence in prison."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2016/326/made",
        "https://www.legislation.gov.uk/nisr/2016/432/regulation/7/made",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
        full_time_student = is_full_time_student_non_dep(person, period)
        # IS, income-based JSA, income-related ESA and SPC count for the
        # person they are payable to (reg 2(1), (3), (3A)); Universal Credit
        # for both joint claimants.
        on_pension_credit = person("is_on_pension_credit", period)
        on_legacy_income_related_benefit = person(
            "is_on_income_support", period
        ) | person("is_on_income_based_jsa", period)
        # Reg 74(8)(a), pension-age reg 55(8): only an award with no support
        # component, for someone outside the work-related activity group.
        # The phase usually lasts 13 weeks. The engine carries an input into
        # later years that have none, so count only a value supplied for this
        # year.
        in_assessment_phase = person("is_in_esa_assessment_phase", period)
        on_assessment_phase_esa = (
            person("is_on_income_related_esa", period)
            & in_assessment_phase
            & is_supplied_input(
                person, "is_in_esa_assessment_phase", period, in_assessment_phase
            )
        )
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
        # Reg 74(7)(g), pension-age reg 55(7)(g); NI regs 72(7)(g) and 53(7)(g).
        country = person.household("country", period)
        operations = p.armed_forces_operations_exemption
        away_on_operations = person(
            "is_away_on_armed_forces_operations", period
        ) & where(
            country == country.possible_values.NORTHERN_IRELAND,
            operations.northern_ireland,
            operations.great_britain,
        )
        return (
            full_time_student
            | away_on_operations
            | lives_elsewhere(person, period)
            | on_pension_credit
            | (
                under_age_limit
                & (
                    on_legacy_income_related_benefit
                    | on_assessment_phase_esa
                    | universal_credit_without_earned_income
                )
            )
        )
