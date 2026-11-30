from policyengine_uk.model_api import *


class housing_benefit_esa_work_related_activity_group(Variable):
    value_type = bool
    entity = Person
    label = "Member of the ESA work-related activity group for Housing Benefit"
    definition_period = YEAR
    documentation = (
        "From 2021, the model identifies work-related activity group members "
        "who qualify for the saved component. Supply membership directly to "
        "apply the earnings disregards for a member without the saved component."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/204/schedule/1/made",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/2025-04-07",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/2025-04-07",
    )

    def formula_2021(person, period, parameters):
        return person("housing_benefit_esa_saved_activity_qualifies", period)
