from policyengine_uk.model_api import *


class winter_heating_payment_mortgage_interest_eligible(Variable):
    label = "Meets the Winter Heating Payment Support for Mortgage Interest conditions"
    documentation = (
        "Set this where the claimant received owner-occupier loan payments "
        "in the qualifying week and met the additional family and premium "
        "conditions of their underlying benefit, if applicable. Outside "
        "Scotland, set it where they met the same conditions during a cold "
        "period: it also qualifies them for a Cold Weather Payment. The model "
        "does not infer a mortgage support loan from mortgage costs."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2023/16/regulation/4",
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A",
    )
