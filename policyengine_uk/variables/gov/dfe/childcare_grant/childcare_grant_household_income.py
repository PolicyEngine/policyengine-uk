from policyengine_uk.model_api import *


class childcare_grant_household_income(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant dependants' income"
    documentation = (
        "The dependants' income that reduces Childcare Grant when no "
        "assessment is entered in childcare_grant_assessed_dependants_income. "
        "This can be set explicitly in simulations, and zero is a figure "
        "like any other. A negative value means that none is given, and "
        "childcare_grant_estimated_dependants_income is used. That is also "
        "what a person gets when a figure is entered only for somebody else."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    set_input = set_input_dispatch_by_period
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"

    def formula(person, period, parameters):
        return person("childcare_grant_estimated_dependants_income", period)
