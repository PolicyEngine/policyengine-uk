from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.childcare_grant.childcare_grant import (
    grant_of_one_parent,
)


class childcare_grant_basic_amount(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant before dependants' income"
    documentation = (
        "The covered charges up to the 52-week maximum (Education (Student "
        "Support) Regulations 2011 reg 45), whatever the dependants' income. "
        "Before August 2019 the excess of that income came off this amount "
        "before it reached Parents' Learning Allowance (reg 47(1)), and no "
        "income limit ended the grant."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "childcare_grant_eligible_before_income"
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/part/5/chapter/4/2015-08-01"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.childcare_grant.weekly_maximum
        weekly_maximum = where(
            person.benunit("childcare_grant_eligible_children", period) == 1,
            p.one_child,
            p.two_or_more_children,
        )
        return grant_of_one_parent(
            person,
            period,
            parameters,
            person("childcare_grant_eligible_before_income", period),
            weekly_maximum * WEEKS_IN_YEAR,
        )
