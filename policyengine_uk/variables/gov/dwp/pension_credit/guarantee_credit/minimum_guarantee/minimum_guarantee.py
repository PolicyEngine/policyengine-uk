from policyengine_uk.model_api import *


class minimum_guarantee(Variable):
    label = "Minimum guarantee"
    documentation = (
        "The standard minimum guarantee plus the modelled additions, expressed "
        "as the annual income level used to calculate Guarantee Credit."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/2",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
    )

    adds = ["standard_minimum_guarantee", "additional_minimum_guarantee"]
