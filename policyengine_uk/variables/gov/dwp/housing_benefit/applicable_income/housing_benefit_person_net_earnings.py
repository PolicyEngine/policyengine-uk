from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    person_net_earnings,
)


class housing_benefit_person_net_earnings(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Individual net earnings for Housing Benefit"
    documentation = (
        "Net earnings used to allocate an earnings disregard to the claimant "
        "or partner. The benefit unit adds the claimant’s and partner’s "
        "amounts to calculate Housing Benefit net earnings."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/36",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/36",
    )

    def formula(person, period, parameters):
        rate = parameters(
            period
        ).gov.dwp.housing_benefit.means_test.pension_contribution_deduction_rate
        return person_net_earnings(person, period, rate)
