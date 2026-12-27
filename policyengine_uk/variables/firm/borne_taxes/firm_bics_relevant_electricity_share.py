from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bics_relevant_electricity_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the firm's electricity used in a BICS specified activity"
    documentation = (
        "For a firm with a British Industrial Competitiveness Scheme "
        "certificate, the share of all its metered electricity used in the "
        "specified activity and qualifying related activity, leaving out "
        "electricity on an EII certificate (SI 2026/1171 reg. 8(3)). A firm "
        "with half its electricity on an EII certificate and another quarter "
        "used in the activity supplies 0.25. The model divides it by the share "
        "not on an EII certificate (steps 4 to 6 of the scheme's guidance for "
        "applicants, section 4.8) to set the exemption tier: none at 25% or "
        "less, 50% above 25% and below 50%, and 100% at 50% or more, applied to "
        "the electricity not on an EII certificate. In law the tier is set per manufacturing site (reg. "
        "8(2)); the model treats the firm as one site. Great Britain only. Defaults to 0; "
        "values are clipped to 0 to 1."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2026/1171/regulation/8/made",
        "https://www.gov.uk/government/publications/british-industrial-competitiveness-scheme-business-guidance/british-industrial-competitiveness-scheme-guidance-for-applicants",
    )
