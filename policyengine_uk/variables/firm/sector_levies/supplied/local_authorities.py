from policyengine_uk.model_api import *


class firm_building_control_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Council building control charges (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the building "
        "control charges the firm paid councils in England under their "
        "published charging schemes (plan checks, inspections, "
        "regularisation and similar), set on a full cost-recovery basis "
        "with no national amount (Building Act 1984; SI 2026/1094 from 6 "
        "November 2026, replacing the 2010 charges regulations). Not fees "
        "paid to private registered building control approvers. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/the-building-local-authority-charges-and-amendments-relating-to-charging-england-regulations-2026-circular-052026/the-building-local-authority-charges-and-amendments-relating-to-charging-england-regulations-2026-circular-052026-letter"
