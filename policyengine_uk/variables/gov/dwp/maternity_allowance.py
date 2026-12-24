from policyengine_uk.model_api import *


class maternity_allowance(Variable):
    label = "Maternity Allowance"
    documentation = (
        "The reported award by default, or the award worked out from entered "
        "facts when maternity_allowance_use_assessed_award is true. The "
        "model never adds the two."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35B",
    )

    def formula(person, period, parameters):
        return where(
            person("maternity_allowance_use_assessed_award", period),
            person("maternity_allowance_calculated", period),
            person("maternity_allowance_reported", period),
        )
