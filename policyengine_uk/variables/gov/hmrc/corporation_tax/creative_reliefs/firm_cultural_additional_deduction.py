from policyengine_uk.model_api import *
from policyengine_uk.utils.creative_reliefs import is_cultural_type


class firm_cultural_additional_deduction(Variable):
    value_type = float
    entity = Firm
    label = "Firm theatre, orchestra or museums additional deduction"
    documentation = (
        "Additional deduction in working out the profits of a theatre, "
        "orchestra or museums and galleries exhibition trade: the qualifying "
        "expenditure (CTA 2009 s.1217J, s.1217RE, s.1218ZCF). Taken off "
        "profits on top of the expenditure itself."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217J",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217RE",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZCF",
    )

    def formula(firm, period, parameters):
        relief_type = firm("firm_creative_relief_type", period)
        qualifying = firm("firm_creative_qualifying_expenditure", period)
        return where(is_cultural_type(relief_type), qualifying, 0)
