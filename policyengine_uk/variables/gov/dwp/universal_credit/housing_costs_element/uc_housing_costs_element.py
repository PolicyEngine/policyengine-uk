from policyengine_uk.model_api import *


class uc_housing_costs_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit housing costs element"
    documentation = (
        "The model calculates the housing costs element for a family flagged by "
        "benunit_is_rent_liable. It caps private rent at the Local Housing "
        "Allowance (uc_LHA_cap) before non-dependant contributions. The Secretary "
        "of State excludes payments for specified or temporary accommodation from "
        "rent payments (UC Regs 2013 Sch 1 paras 3(h), 3(i), 3A and 3B; NI: "
        "SR 2016/216 Sch 1 paras 3(e), 3(ea), 4 and 4A), so the element is "
        "nil for a family with in_specified_or_temporary_accommodation. "
        "Families in that accommodation can claim Housing Benefit if eligible. "
        "The model compares the number of bedrooms in a council or housing "
        "association home with the family's Universal Credit bedroom entitlement "
        "(LHA_allowed_bedrooms). It reduces the rent for excess bedrooms before "
        "contributions, except where another benefit unit shares liability for "
        "the household's rent or uc_social_rent_under_occupancy_exempt applies. "
        "This calculation uses the rent input alone for the social rent basis. "
        "Separately identified eligible service charges are unmodelled here. "
        "The model floors the element at zero after "
        "subtracting contributions. The take-up flag "
        "(would_claim_uc_housing_costs_element, true by default) sets the "
        "element to nil for a family that would not claim it."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_uc_housing_costs_element"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/33",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/6A",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/4A",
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
        rent = benunit("benunit_rent", period)
        social_renter = (tenure_type == tenure_types.RENT_FROM_COUNCIL) | (
            tenure_type == tenure_types.RENT_FROM_HA
        )
        p = parameters(period).gov.dwp.universal_credit.elements.housing
        person = benunit.members
        bedrooms = benunit.value_from_first_person(
            person.household("num_bedrooms", period)
        )
        excess_bedrooms = bedrooms - benunit("LHA_allowed_bedrooms", period)
        deduction_rate = where(
            excess_bedrooms >= 2,
            p.under_occupancy.two_or_more_excess_bedrooms,
            where(excess_bedrooms == 1, p.under_occupancy.one_excess_bedroom, 0),
        )
        # The social rent apportionment rule omits this deduction if someone
        # outside the claim's listed persons is also liable for the same rent.
        household_rent_payer = person(
            "is_liable_for_household_rent", period
        ) & person.benunit("benunit_is_liable_for_household_rent", period)
        household_rent_payers = benunit.value_from_first_person(
            person.household.sum(household_rent_payer)
        )
        shares_liability = household_rent_payers > benunit.sum(household_rent_payer)
        under_occupancy_exempt = benunit(
            "uc_social_rent_under_occupancy_exempt", period
        )
        social_rent = rent * (
            1 - where(shares_liability | under_occupancy_exempt, 0, deduction_rate)
        )
        # Universal Credit has its own monthly national maximum, which is
        # set independently of the weekly Housing Benefit one.
        rent_cap = benunit("uc_LHA_cap", period)
        capped_rent_amount = min_(rent_cap, rent)
        max_housing_costs = select(
            [
                social_renter,
                tenure_type == tenure_types.RENT_PRIVATELY,
            ],
            [social_rent, capped_rent_amount],
            default=0,
        )
        non_dependent_deductions = benunit("uc_non_dep_deductions", period)
        # Payments for specified or temporary accommodation aren't rent
        # payments (Sch 1 para 3(h) and (i); NI: SR 2016/216 Sch 1 para 3(e)
        # and (ea)), so they bring no housing costs element.
        excluded = benunit("in_specified_or_temporary_accommodation", period)
        liable = benunit("benunit_is_rent_liable", period)
        element = max_(max_housing_costs - non_dependent_deductions, 0)
        return where(liable & ~excluded, element, 0)
