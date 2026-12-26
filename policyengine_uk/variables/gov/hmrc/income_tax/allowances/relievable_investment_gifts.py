from policyengine_uk.model_api import *


class relievable_investment_gifts(Variable):
    value_type = float
    entity = Person
    label = "Non-negative qualifying investment gifts claimed for relief"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/434"

    def formula(person, period, parameters):
        return max_(0, person("charitable_investment_gifts", period))
