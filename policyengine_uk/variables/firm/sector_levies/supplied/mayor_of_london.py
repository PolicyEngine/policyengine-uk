from policyengine_uk.model_api import *


class firm_mayoral_cil_paid(Variable):
    value_type = float
    entity = Firm
    label = "Mayoral Community Infrastructure Levy (MCIL2)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the Mayoral "
        "Community Infrastructure Levy the firm paid on its new development "
        "in London under the Mayor's MCIL2 charging schedule (from 1 April "
        "2019): the rate per square metre for the borough band and use "
        "times the net additional floorspace times the RICS CIL index "
        "ratio. Not the borough CIL. A term of firm_statutory_levies "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/community-infrastructure-levy"
