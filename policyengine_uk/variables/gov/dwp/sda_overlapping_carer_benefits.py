from policyengine_uk.model_api import *


class sda_overlapping_carer_benefits(Variable):
    value_type = float
    entity = Person
    label = "Severe Disablement Allowance that overlaps with the carer benefits"
    documentation = (
        "The Severe Disablement Allowance by which Carer's Allowance and "
        "Carer Support Payment are reduced: the award before other benefits "
        "reduce it, or an amount of the allowance entered directly, if that "
        "is more."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
    )

    def formula(person, period, parameters):
        return max_(person("sda_pre_overlap", period), person("sda", period))
