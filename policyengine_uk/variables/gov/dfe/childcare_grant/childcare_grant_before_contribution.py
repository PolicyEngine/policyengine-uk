from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import grant_terms
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.variables.gov.dfe.childcare_grant.childcare_grant import (
    grant_of_one_parent,
)


class childcare_grant_before_contribution(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant after dependants' income and before contribution"
    definition_period = YEAR
    unit = GBP
    defined_for = "childcare_grant_eligible"
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"

    def formula(person, period, parameters):
        if period.start.year < 2019:
            # Reg 47(1)(b). The excess first exhausts any adult grant.
            maximum, disregard, _ = grant_terms(person, period, parameters)
            adult = maximum * person("adult_dependants_grant_eligible", period)
            assessment = person("childcare_grant_assessed_dependants_income", period)
            income = where(
                assessment >= 0,
                assessment,
                person("student_support_dependants_income", period),
            )
            excess = max_(0, exact_amount(income) - disregard - adult)
            basic = exact_amount(person("childcare_grant_basic_amount", period))
            return max_(0, basic - excess)
        return grant_of_one_parent(
            person,
            period,
            parameters,
            person("childcare_grant_eligible", period),
            person("childcare_grant_award_balance", period),
        )
