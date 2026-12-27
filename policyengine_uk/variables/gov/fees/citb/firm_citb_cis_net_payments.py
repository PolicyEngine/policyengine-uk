from policyengine_uk.model_api import *


class firm_citb_cis_net_payments(Variable):
    value_type = float
    entity = Firm
    label = "Firm net CIS payments for the CITB levy"
    documentation = (
        "Payments to sub-contractors under the Construction Industry Scheme, "
        "the part the CIS deduction applies to (net of materials, Finance "
        "Act 2004 s.61), in the levy's base period. Not computed: supply it. "
        "0 by default."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="The Industrial Training Levy (Construction Industry Training Board) Order 2026 (SI 2026/349), art 7",
            href="https://www.legislation.gov.uk/uksi/2026/349/made",
        ),
    ]
