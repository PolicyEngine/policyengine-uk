from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class adult_dependants_grant(Variable):
    value_type = float
    entity = Person
    label = "Adult Dependants' Grant"
    documentation = (
        "Student Finance England Adult Dependants' Grant. "
        "The maximum is reduced by 50p for each pound of the dependants' income above a threshold, and nothing "
        "is paid above the income limit (Education (Student Support) Regulations 2011 reg 47(1A) to (1B)). The "
        "protection for students who began before August 2019 (reg 47(1C)) is not modelled."
    )
    definition_period = YEAR
    quantity_type = FLOW
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"
    defined_for = "adult_dependants_grant_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.adult_dependants_grant
        income = exact_amount(person("adult_dependants_grant_household_income", period))
        reduction = p.reduction_rate * max_(0, income - p.reduction_threshold)
        return np.round(max_(0, p.maximum - reduction), 4)
