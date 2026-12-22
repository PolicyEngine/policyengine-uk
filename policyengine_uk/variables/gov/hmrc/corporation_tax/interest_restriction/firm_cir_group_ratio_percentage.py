from policyengine_uk.model_api import *


class firm_cir_group_ratio_percentage(Variable):
    value_type = float
    entity = Firm
    label = "Firm group ratio percentage"
    documentation = (
        "The worldwide group's qualifying net group-interest expense divided by "
        "its group-EBITDA, as a share, under section 399(1) of TIOPA 2010. The "
        "model replaces a value below 0 or above 100% with 100% (section "
        "399(2)(a)); supply 100% where group-EBITDA is nil (section 399(2)(b)). "
        "Used only where firm_cir_group_ratio_election is true. Amount "
        "supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = "/1"
    reference = "https://www.legislation.gov.uk/ukpga/2010/8/section/399"
