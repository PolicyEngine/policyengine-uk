from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_oxford_zero_emission_zone_charge(Variable):
    value_type = float
    entity = Firm
    label = "Oxford Zero Emission Zone charge"
    documentation = (
        "Oxford Zero Emission Zone daily charges a firm pays for vehicles that "
        "are not zero emission driven in the zone from 07:00 to 19:00 "
        "(Oxfordshire County Council; England). Amount supplied by the firm; "
        "not a computed rule: the council's charges page did not answer when "
        "read on 22 December 2026, and its latest archived copy (December 2024) "
        "is too old to show the 2026 charges. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    hidden_input = True
    default_value = 0
