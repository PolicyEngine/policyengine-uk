from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data


class would_claim_healthy_start(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Healthy Start"
    documentation = (
        "Whether this family would claim Healthy Start if eligible. A "
        "hand-entered family claims by default. If one family in a situation "
        "is given this flag, give it to every family: one left out counts as "
        "not claiming. In a simulation built from "
        "data the survey's own record of receipt is healthy_start_vouchers, "
        "so by default the model adds no other claims. A data build that "
        "leaves that amount out can set this flag at the take-up rate in "
        "gov.dhsc.healthy_start.takeup_rate."
    )
    definition_period = YEAR

    def formula(benunit, period, parameters):
        return benunit.filled_array(not built_from_data(benunit.simulation))
