from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.childcare_grant.childcare_grant import (
    grant_of_one_parent,
)


class childcare_grant_before_contribution(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant before the student's contribution"
    definition_period = YEAR
    unit = GBP
    defined_for = "childcare_grant_eligible"
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"

    def formula(person, period, parameters):
        return grant_of_one_parent(
            person,
            period,
            parameters,
            person("childcare_grant_eligible", period),
            person("childcare_grant_award_balance", period),
        )
