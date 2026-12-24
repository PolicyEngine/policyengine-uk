from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic._severe_disability_rent import (
    premium_after_rent_rules,
)
from policyengine_uk.variables.household.income._householder_rent import (
    ctr_commercial_payer,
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
        "unit as a household. Northern Ireland follows the Great Britain "
        "rule: legislation.gov.uk has only the 1987 text of its regulation 3, "
        "which already left out a person liable to pay the claimant."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/3",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/13",
        "https://www.legislation.gov.uk/nisr/1987/459/regulation/3",
    )

    def formula(benunit, period, parameters):
        # The close relative and commercial tests are the same as CTR's.
        payer = ctr_commercial_payer(benunit.members, period)
        return premium_after_rent_rules(
            benunit, period, parameters, payer, payers_household=True
        )
