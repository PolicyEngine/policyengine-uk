from policyengine_uk.model_api import *


class childcare_grant_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Childcare Grant"
    documentation = (
        "Whether the person is eligible for Childcare Grant under the England full-time undergraduate scheme. "
        "This is a first-pass model using existing student-finance and childcare-support proxies."
    )
    definition_period = YEAR
    defined_for = "childcare_grant_eligible_before_income"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.childcare_grant
        eligible_children = person.benunit("childcare_grant_eligible_children", period)
        household_income = person("childcare_grant_household_income", period)
        income_limit = where(
            eligible_children == 1,
            p.income_limit.one_child,
            p.income_limit.two_or_more_children,
        )
        assessed_income = person("childcare_grant_assessed_dependants_income", period)
        income_eligible = where(
            assessed_income >= 0,
            person("childcare_grant_award_balance", period) > 0,
            household_income < income_limit,
        )
        return income_eligible
