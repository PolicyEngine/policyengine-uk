from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_is_small_friendly_society(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a small non-directive friendly society"
    documentation = (
        "Whether the firm is a non-directive friendly society that meets "
        "the size criteria in FEES 4 Annex 2A Part 2(b) (in A.3 only, gross "
        "written premium up to £0.5m and best estimate liabilities up to "
        "£1m; in A.4 only, premium up to £1m and liabilities up to £1m). It "
        "pays the FCA's £294 minimum fee in place of the £1,100 "
        "PRA-authorised minimum. Supplied by the firm, not tested by the "
        "model. Defaults to false."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
