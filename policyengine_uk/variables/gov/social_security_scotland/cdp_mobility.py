from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import pays_cdp
from policyengine_uk.utils.supplied_inputs import supplied_by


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
        category = person(
            variable if supplied_by(person, variable, period) else "dla_m_category",
            period,
        )
        c = category.possible_values
        age = person("age", period)
        weekly = select(
            [
                (category == c.HIGHER) & (age >= p.higher_minimum_age),
                (category == c.LOWER) & (age >= p.lower_minimum_age),
            ],
            [p.higher, p.lower],
        )
        return where(pays_cdp(person, period), weekly * WEEKS_IN_YEAR, 0)
