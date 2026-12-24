from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import rows_supplied_by


class cdp_mobility(Variable):
    label = "Child Disability Payment mobility component"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2021/174/contents"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.social_security_scotland.child_disability_payment.mobility
        variable = "cdp_mobility_category"
        # A household given no Child Disability Payment category keeps its
        # Disability Living Allowance one.
        own = rows_supplied_by(person, variable, period)
        category = person(variable, period)
        dla = person("dla_m_category", period)
        c, d = category.possible_values, dla.possible_values
        higher = where(own, category == c.HIGHER, dla == d.HIGHER)
        lower = where(own, category == c.LOWER, dla == d.LOWER)
        age = person("age", period)
        weekly = select(
            [
                higher & (age >= p.higher_minimum_age),
                lower & (age >= p.lower_minimum_age),
            ],
            [p.higher, p.lower],
        )
        return where(person("uses_cdp", period), weekly * WEEKS_IN_YEAR, 0)
