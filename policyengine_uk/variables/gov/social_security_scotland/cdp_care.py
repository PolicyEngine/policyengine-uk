from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import rows_supplied_by


class cdp_care(Variable):
    label = "Child Disability Payment care component"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2021/174/contents"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.social_security_scotland.child_disability_payment.care
        variable = "cdp_care_category"
        # A household given no Child Disability Payment category keeps its
        # Disability Living Allowance one.
        own = rows_supplied_by(person, variable, period)
        category = person(variable, period)
        dla = person("dla_sc_category", period)
        c, d = category.possible_values, dla.possible_values
        weekly = select(
            [
                where(own, category == c.HIGHER, dla == d.HIGHER),
                where(own, category == c.MIDDLE, dla == d.MIDDLE),
                where(own, category == c.LOWER, dla == d.LOWER),
            ],
            [p.higher, p.middle, p.lower],
        )
        return where(person("uses_cdp", period), weekly * WEEKS_IN_YEAR, 0)
