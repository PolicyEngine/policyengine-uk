from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.uc_social_rent_listed_payer_share import (
    is_social_rent,
)


class uc_housing_costs_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit housing costs element"
    documentation = (
        "The model uses eligible rent after applying the rent-liability, "
        "occupation and excluded-payee inputs. It caps private rent at the Local "
        "Housing Allowance (uc_LHA_cap) before non-dependant contributions. The Secretary "
        "of State excludes payments for specified or temporary accommodation from "
        "rent payments (UC Regs 2013 Sch 1 paras 3(h), 3(i), 3A and 3B; NI: "
        "SR 2016/216 Sch 1 paras 3(e), 3(ea), 4 and 4A), so the element is "
        "nil for a family with in_specified_or_temporary_accommodation. "
        "Families in that accommodation can claim Housing Benefit if eligible. "
        "The model compares the number of bedrooms in a council or housing "
        "association home with the family's Universal Credit bedroom entitlement "
        "(LHA_allowed_bedrooms). It reduces the rent for excess bedrooms before "
        "contributions, except where someone outside the listed persons is "
        "liable for the same rent or uc_social_rent_under_occupancy_exempt applies. "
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

    def formula_2013(benunit, period, parameters):
        # Boarders and lodgers rent privately whatever the household's tenure.
        tenure = benunit("benunit_tenure_type", period)
        rent = benunit("uc_eligible_rent", period)
        deduction = benunit("uc_social_rent_under_occupancy_deduction", period)
        rent_cap = benunit("uc_LHA_cap", period)
        housing_costs = select(
            [is_social_rent(tenure), tenure == tenure.possible_values.RENT_PRIVATELY],
            [rent - deduction, min_(rent_cap, rent)],
            default=0,
        )
        return max_(housing_costs - benunit("uc_non_dep_deductions", period), 0)
