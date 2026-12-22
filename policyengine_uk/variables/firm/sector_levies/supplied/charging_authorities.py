from policyengine_uk.model_api import *


class firm_cil_paid(Variable):
    value_type = float
    entity = Firm
    label = "Community Infrastructure Levy (council CIL)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the Community "
        "Infrastructure Levy the firm paid to councils in England on its "
        "new development: the local rate per square metre in each council's "
        "charging schedule times the net additional floorspace times the "
        "RICS CIL index ratio (CIL Regulations 2010 Sch 1), plus any late "
        "commencement surcharge. Not the Mayoral CIL. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/community-infrastructure-levy"
