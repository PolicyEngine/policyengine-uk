from policyengine_uk.model_api import *


class esa_contrib_reported_or_calculated(Variable):
    value_type = float
    entity = Person
    label = "Contributory Employment and Support Allowance, reported or worked out"
    documentation = (
        "The reported award by default, or the award worked out from entered "
        "facts for a complete, unambiguous year. The model never "
        "adds the two. esa_contrib is this amount unless a user enters it "
        "directly."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2007/5/section/2"

    def formula(person, period, parameters):
        return where(
            person("has_assessed_esa_contrib_award", period),
            person("esa_contrib_calculated", period),
            person("esa_contrib_reported", period),
        )
