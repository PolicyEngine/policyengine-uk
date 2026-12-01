from policyengine_uk.model_api import *


class receives_benefit_payable_with_pension_credit(Variable):
    label = "Receives another benefit payable with Pension Credit"
    entity = Person
    definition_period = YEAR
    value_type = bool
    documentation = (
        "The model recognises State Pension, Incapacity Benefit and Severe "
        "Disablement Allowance. Supply receipt "
        "directly where a different benefit is payable with Pension Credit or the "
        "claimant's benefits are paid separately."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/13",
        "https://www.legislation.gov.uk/nisr/2003/28/regulation/13",
        "https://assets.publishing.service.gov.uk/media/69e1035298c6c9802f7ed9e0/dmg-Chap-79.pdf#page=6",
    )

    def formula(person, period, parameters):
        return (
            (person("state_pension", period) > 0)
            | (person("incapacity_benefit", period) > 0)
            | (person("sda", period) > 0)
        )
