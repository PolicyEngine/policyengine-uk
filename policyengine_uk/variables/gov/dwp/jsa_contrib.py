from policyengine_uk.model_api import *


class jsa_contrib(Variable):
    value_type = float
    entity = Person
    label = "JSA (contribution-based)"
    documentation = (
        "The reported award by default, or the calculated financial award "
        "when the person explicitly selects assessed mode. The two sources "
        "are mutually exclusive."
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        return where(
            person("jsa_contrib_use_assessed_award", period),
            person("jsa_contrib_calculated", period),
            person("jsa_contrib_reported", period),
        )
