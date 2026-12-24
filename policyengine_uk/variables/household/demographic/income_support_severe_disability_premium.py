from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic._severe_disability_rent import (
    premium_after_rent_test,
)
from policyengine_uk.variables.household.income._householder_rent import (
    ctr_commercial_payer,
)


class income_support_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for Income Support"
    documentation = (
        "Annual Income Support component using the benefit unit as the "
        "commercial lodger's or resident landlord's household. "
        "A close relative remains a non-dependant even on commercial terms."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/3",
        "https://www.legislation.gov.uk/nisr/1987/459/regulation/3",
    )

    def formula(benunit, period, parameters):
        payer = ctr_commercial_payer(benunit.members, period)
        return premium_after_rent_test(benunit, period, parameters, payer)
