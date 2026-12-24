from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic._severe_disability_rent import (
    premium_after_rent_test,
)
from policyengine_uk.variables.household.income._householder_rent import (
    hb_commercial_payer,
)


class housing_benefit_severe_disability_premium_before_hospital_rules(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for Housing Benefit before hospital rules"
    documentation = (
        "Annual Housing Benefit component using the benefit unit as the "
        "commercial lodger's or resident landlord's household. "
        "The rent test covers the modelled regulation 9 exceptions "
        "for non-commercial agreements, close relatives and a child of the "
        "landlord."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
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
        return premium_after_rent_test(benunit, period, parameters, payer)
