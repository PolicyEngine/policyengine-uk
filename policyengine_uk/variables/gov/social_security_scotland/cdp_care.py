from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import pays_cdp
from policyengine_uk.utils.supplied_inputs import supplied_by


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
        category = person(
            variable if supplied_by(person, variable, period) else "dla_sc_category",
            period,
        )
        c = category.possible_values
        weekly = select(
            [category == c.HIGHER, category == c.MIDDLE, category == c.LOWER],
            [p.higher, p.middle, p.lower],
        )
        return where(pays_cdp(person, period), weekly * WEEKS_IN_YEAR, 0)
