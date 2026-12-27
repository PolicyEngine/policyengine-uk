from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_tonnage_tax_training_shortfall_months(Variable):
    value_type = float
    entity = Firm
    label = "Firm tonnage tax training shortfall months"
    documentation = (
        "For a tonnage tax company, the number of months in the year of "
        "training it was required to provide for eligible officer trainees "
        "under the training requirement but did not, after setting off any "
        "surplus months (Tonnage Tax (Training Requirement) Regulations "
        "2000 regulation 15). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2000/2129/regulation/15"
