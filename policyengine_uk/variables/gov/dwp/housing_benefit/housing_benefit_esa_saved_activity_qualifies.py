from policyengine_uk.model_api import *


class housing_benefit_esa_saved_activity_qualifies(Variable):
    value_type = bool
    entity = Person
    label = (
        "Qualifies for the saved Housing Benefit ESA work-related activity component"
    )
    definition_period = YEAR
    documentation = (
        "Supply this for a member who qualifies for the Housing Benefit "
        "work-related activity component under the pre-April 2017 rules "
        "and satisfies one of the statutory savings. The model does not "
        "infer this from an ESA award."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/204/schedule/2/made",
        "https://www.legislation.gov.uk/nisr/2017/51/schedule/2/made",
    )
