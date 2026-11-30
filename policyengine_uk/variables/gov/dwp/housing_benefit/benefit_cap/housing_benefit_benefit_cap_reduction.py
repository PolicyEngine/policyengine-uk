from policyengine_uk.model_api import *


class housing_benefit_benefit_cap_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit benefit cap reduction"
    documentation = (
        "Annual reduction in Housing Benefit due to the benefit cap. The "
        "model takes the smaller of the positive excess of welfare benefits "
        "over the cap and the award before the cap less the annualised "
        "minimum, floored at zero. The statutory minimum for a rent rebate or "
        "allowance is 50p a week."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73",
    )

    def formula(benunit, period, parameters):
        excess = max_(
            benunit("benefit_cap_welfare_benefits", period)
            - benunit("housing_benefit_benefit_cap", period),
            0,
        )
        entitlement = benunit("housing_benefit_pre_benefit_cap", period)
        minimum = (
            parameters(period).gov.dwp.housing_benefit.minimum_weekly_amount
            * WEEKS_IN_YEAR
        )
        return min_(excess, max_(entitlement - minimum, 0))
