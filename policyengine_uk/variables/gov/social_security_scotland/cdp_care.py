from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by


class cdp_care(Variable):
    label = "Child Disability Payment care component"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = (
        "The model works out this amount only for someone living in Scotland, "
        "from 2021-22. An amount entered for someone living elsewhere means "
        "one still paid after they moved from Scotland."
    )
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
        return where(person("uses_cdp", period), weekly * WEEKS_IN_YEAR, 0)
