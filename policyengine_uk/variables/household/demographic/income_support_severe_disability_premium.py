from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic._severe_disability_rent import (
    commercial_rent_payers,
    premium_after_rent_rules,
)


class income_support_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for Income Support"
    documentation = (
        "Annual severe disability premium in the Income Support applicable "
        "amount. It is severe_disability_premium, except that some residents "
        "no longer bar it. For a claim by the household head or their "
        "partner, regulation 3(2A) leaves out a lodger who pays them rent on "
        "a commercial basis and the lodger's household. For a lodger's claim, "
        "it leaves out the landlord and the landlord's household. A close "
        "relative still counts. Two lodgers who each pay the same landlord "
        "don't reside with each other (regulation 3(4)). Where families share "
        "the rent, a resident counts for the families that "
        "non_dependant_normally_resides_with gives. The model takes a benefit "
        "unit as a household. Northern Ireland retains the shared premium. An entry "
        "for severe_disability_premium is the amount before these rules, "
        "which can raise it and never lower it."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/3",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/13",
        "https://www.legislation.gov.uk/nisr/1987/459/regulation/3",
    )

    def formula(benunit, period, parameters):
        payer = commercial_rent_payers(benunit.members, period, housing_benefit=False)
        adjusted = premium_after_rent_rules(
            benunit, period, parameters, payer, payers_household=True
        )
        country = benunit.household("country", period)
        return where(
            country == country.possible_values.NORTHERN_IRELAND,
            benunit("severe_disability_premium", period),
            adjusted,
        )
