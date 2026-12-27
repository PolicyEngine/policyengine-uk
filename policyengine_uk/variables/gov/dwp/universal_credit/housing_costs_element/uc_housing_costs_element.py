from policyengine_uk.model_api import *
from policyengine_uk.utils.social_rent import rent_after_size_criteria
from policyengine_uk.variables.household.income._householder_rent import (
    only_landlord_rent_remains,
    uc_disallowed_householder_rent,
)


def _may_lack_an_element(benunit, period):
    """Whether the award may leave out an element for health, a disabled child
    or caring (UC Regs 2013 regs 24(2), 27 and 29). The law adds it at any
    income, so the spare bedroom reduction alone could take the award further
    from the law."""
    person = benunit.members
    claimant = person("is_uc_claimant", period)

    def receives(*benefits):
        return add(person, period, benefits) > 0

    # Limited capability for work gives a work allowance (reg 22) and, from
    # before 3 April 2017, still its own element (SI 2017/204 Sch 2). ESA,
    # Incapacity Benefit and Severe Disablement Allowance rest on it or lead to
    # it (reg 39; SI 2014/1230 regs 22 to 24). So does a disability benefit
    # past the qualifying age for Pension Credit (Schs 8 para 6 and 9 para 5).
    # The element for work-related activity replaces the lower one, and an
    # award has only one (reg 27).
    limited_capability = (
        person("uc_limited_capability_for_work", period)
        | person("has_own_esa_award", period)
        | receives("incapacity_benefit", "sda")
        | (
            person("has_attained_state_pension_credit_qualifying_age", period)
            & (
                person("uc_receives_attendance_allowance", period)
                | receives("dla", "pip", "adult_disability_payment")
            )
        )
    )
    health = benunit.any(claimant & limited_capability) & (
        benunit("uc_LCWRA_element", period) == 0
    )
    # An entry of limited capability for work for one person makes it false for
    # everybody else in the simulation (#3350). Someone with the element then
    # lacks the work allowance.
    health = health | benunit.any(
        claimant
        & person("uc_limited_capability_for_WRA", period)
        & ~person("uc_limited_capability_for_work", period)
    )

    # Below the highest rates the model gives a child on DLA or PIP the addition
    # only with is_disabled_for_benefits, until #3429 adds it.
    child = (
        person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~claimant
    )
    disabled_child = benunit.any(
        child
        & receives("dla", "pip", "child_disability_payment", "adult_disability_payment")
        & ~receives(
            "uc_individual_disabled_child_element",
            "uc_individual_severely_disabled_child_element",
        )
    )

    # A carer who has the health element can't have this one too (reg 29(4)).
    cares = person("is_carer_for_benefits", period) | receives(
        "carers_allowance_reported"
    )
    carer = benunit.any(
        claimant
        & cares
        & ~person("uc_carer_element_included_for_claimant", period)
        & ~person("uc_limited_capability_for_WRA", period)
    )
    return health | disabled_child | carer


class uc_housing_costs_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit housing costs element"
    documentation = (
        "The rent first meets the supplied resident-householder relationship and "
        "commercial-agreement liability tests (uc_eligible_rent); gross expenses "
        "remain recorded even where support is barred. "
        "The Universal Credit housing costs element for a renter: eligible "
        "rent, limited for a private renter by the Local Housing Allowance "
        "(uc_LHA_cap) or reduced for spare bedrooms in social housing, less "
        "non-dependant deductions. Social rent stays unreduced where the award "
        "may lack an element: a claimant or partner has ESA or limited "
        "capability for work without the element for work-related activity, a "
        "child has a disability benefit without the disabled child addition, "
        "or a carer has no carer element. The Secretary of State "
        "excludes payments for specified or temporary accommodation from "
        "rent payments (UC Regs 2013 Sch 1 paras 3(h), 3(i), 3A and 3B; NI: "
        "SR 2016/216 Sch 1 paras 3(e), 3(ea), 4 and 4A), so the element is "
        "nil for a family with in_specified_or_temporary_accommodation; "
        "Housing Benefit pays that rent instead (housing_benefit_eligible). "
        "The element is also nil for a family that would not claim it "
        "(would_claim_uc_housing_costs_element, true by default)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_uc_housing_costs_element"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3A",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3B",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/4",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/4A",
    )

    def formula(benunit, period, parameters):
        # The family's own tenure: a boarder or lodger is a private renter
        # whatever the household's tenure (UC Regs 2013 Sch 4 para 20).
        tenure_type = benunit("benunit_tenure_type", period)
        tenure_types = tenure_type.possible_values
        # UC Sch 2 para 5 can also bar lodging because of a child's
        # relationship to a non-parent. Only the joint tenancy remains for UC,
        # even if HB still recognises the private agreement.
        landlord_only = only_landlord_rent_remains(
            benunit, period, uc_disallowed_householder_rent(benunit.members, period)
        )
        household_tenure = benunit.household("tenure_type", period)
        social = (tenure_types.RENT_FROM_COUNCIL, tenure_types.RENT_FROM_HA)
        social_rent = where(
            landlord_only, is_in(household_tenure, *social), is_in(tenure_type, *social)
        )
        rent = benunit("uc_eligible_rent", period)
        # Universal Credit has its own monthly national maximum, which is
        # set independently of the weekly Housing Benefit one.
        rent_cap = benunit("uc_LHA_cap", period)
        capped_rent_amount = min_(rent_cap, rent)
        social_amount = rent_after_size_criteria(
            benunit, period, parameters, rent, social_rent, uc=True
        )
        social_amount = where(
            _may_lack_an_element(benunit, period), rent, social_amount
        )
        max_housing_costs = select(
            [
                social_rent,
                tenure_type == tenure_types.RENT_PRIVATELY,
            ],
            [social_amount, capped_rent_amount],
            default=0,
        )
        non_dependent_deductions = benunit("uc_non_dep_deductions", period)
        # Payments for specified or temporary accommodation aren't rent
        # payments (Sch 1 para 3(h) and (i); NI: SR 2016/216 Sch 1 para 3(e)
        # and (ea)), so they bring no housing costs element.
        excluded = benunit("in_specified_or_temporary_accommodation", period)
        element = max_(max_housing_costs - non_dependent_deductions, 0)
        return where(excluded, 0, element)
