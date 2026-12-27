from policyengine_uk.model_api import *


class firm_smart_cadet_certificates_of_competency(Variable):
    value_type = float
    entity = Firm
    label = "SMarT cadet certificates of competency"
    documentation = (
        "The firm's sponsored cadets who gained an operational-level "
        "certificate of competency in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers"
