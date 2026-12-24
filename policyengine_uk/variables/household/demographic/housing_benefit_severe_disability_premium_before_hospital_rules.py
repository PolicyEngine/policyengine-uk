from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic._severe_disability_rent import (
    premium_after_rent_rules,
)
from policyengine_uk.variables.household.income._householder_rent import (
    hb_commercial_payer,
)


class housing_benefit_severe_disability_premium_before_hospital_rules(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for Housing Benefit before hospital rules"
    documentation = (
        "Annual severe disability premium for Housing Benefit before the rules "
        "for a couple in hospital, which "
        "housing_benefit_severe_disability_premium applies. It is "
        "severe_disability_premium, except that some residents no longer bar "
        "it. For a claim by the household head or their partner, regulation "
        "3(2)(e)(i) leaves out a lodger who pays them rent on a commercial "
        "basis, with the lodger's partner. Unlike Income Support, it doesn't "
        "leave out anyone else in the lodger's household. For a lodger's "
        "claim, regulation 3(2)(e)(ii) and (iii) leave out the landlord and "
        "the landlord's household. A payer whom regulation 9(1) treats as not "
        "liable still counts: the model covers a non-commercial agreement, a "
        "close relative and someone responsible for the landlord's child. Two "
        "lodgers who each pay the same landlord don't reside with each other "
        "(regulation 3(4)). Where families share the rent, a resident counts "
        "for the families that non_dependant_normally_resides_with gives. The "
        "model takes a benefit unit as a household."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/8",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/9",
    )

    def formula(benunit, period, parameters):
        payer = hb_commercial_payer(benunit.members, period)
        return premium_after_rent_rules(
            benunit, period, parameters, payer, payers_household=False
        )
