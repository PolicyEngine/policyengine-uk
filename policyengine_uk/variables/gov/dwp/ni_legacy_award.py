from policyengine_uk.model_api import *
from policyengine_uk.utils.ni_awards import combined_award


class ni_legacy_award(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "New Northern Ireland income-related ESA less income-based JSA"
    documentation = (
        "The two awards are mutually exclusive. Their difference lets both "
        "formulas share one means test without storing a second simulation."
    )
    reference = (
        "https://www.legislation.gov.uk/nisi/1995/2705/article/5",
        "https://www.legislation.gov.uk/nia/2007/2/section/4",
    )

    def formula_2015_01_01(benunit, period, parameters):
        return combined_award(benunit, period, parameters)
