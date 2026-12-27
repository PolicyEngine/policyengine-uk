from policyengine_uk.model_api import *


class relievable_investment_gifts(Variable):
    value_type = float
    entity = Person
    label = "Non-negative qualifying investment gifts claimed for relief"
    documentation = (
        "The part of charitable_investment_gifts for which Income Tax relief is "
        "claimed. Without an entry, relief is taken to be claimed for all of it. "
        "Enter the amount claimed, or 0 if there was no claim."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/434"

    def formula(person, period, parameters):
        return max_(0, person("charitable_investment_gifts", period))
