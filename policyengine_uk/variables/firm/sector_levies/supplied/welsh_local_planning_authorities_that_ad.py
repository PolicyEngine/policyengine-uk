from policyengine_uk.model_api import *


class firm_cil_wales_paid(Variable):
    value_type = float
    entity = Firm
    label = "Community Infrastructure Levy (Wales)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the Community "
        "Infrastructure Levy the firm pays to a Welsh charging authority on "
        "net new floorspace, at the rate per square metre in that "
        "authority's charging schedule, indexed under the CIL Regulations "
        "2010. Few Welsh authorities charge it. England CIL is in "
        "firm_cil_paid, not here. A term of firm_statutory_levies through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.planningportal.co.uk/wales/planning/policy-and-legislation/community-infrastructure-levy"
