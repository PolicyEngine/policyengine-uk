from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import grant_terms
from policyengine_uk.utils.single_precision import exact_amount


class adult_dependants_grant_before_contribution(Variable):
    value_type = float
    entity = Person
    label = "Adult Dependants' Grant before the student's contribution"
    documentation = (
        "The maximum less £1 per pound of dependants' income above the family "
        "disregard before 2019/20 and 50p per pound above the grant threshold "
        "from 2019/20 (Education (Student Support) Regulations 2011 reg 47)."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"
    defined_for = "adult_dependants_grant_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.adult_dependants_grant
        maximum, threshold, _ = grant_terms(person, period, parameters)
        income = exact_amount(person("adult_dependants_grant_household_income", period))
        reduction = p.reduction_rate * max_(0, income - threshold)
        return np.round(max_(0, maximum - reduction), 4)
