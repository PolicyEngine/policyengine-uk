from policyengine_uk.model_api import *


class firm_citb_in_scope(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is in scope of the CITB levy"
    documentation = (
        "Whether the firm is an employer in the construction industry as the "
        "Industrial Training (Construction Board) Order 1964 defines it, and "
        "so liable to the CITB levy. False by default: SIC section F also "
        "holds trades outside CITB scope, such as electrical and plumbing "
        "contractors, so the model does not set it from the industry. "
        "Charities are exempt and should be left false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = [
        dict(
            title="The Industrial Training Levy (Construction Industry Training Board) Order 2026 (SI 2026/349)",
            href="https://www.legislation.gov.uk/uksi/2026/349/made",
        ),
    ]
