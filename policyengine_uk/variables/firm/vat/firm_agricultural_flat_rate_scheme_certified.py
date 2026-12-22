from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_agricultural_flat_rate_scheme_certified(Variable):
    label = "Certified under the VAT agricultural flat rate scheme"
    documentation = (
        "Whether HMRC has certified the firm as a flat-rate farmer (VATA "
        "1994 s.54; VAT Regulations 1995 regs 203 and 204): it carries on "
        "designated farming activities, and on joining its taxable supplies "
        "from them in the past year were £150,000 or less (from 1 January "
        "2021), with no VAT offence, penalty or group link. The model does "
        "not test admission; it takes the certificate as given and tests "
        "whether it is cancelled (firm_agricultural_flat_rate_scheme_member). "
        "A certified farmer is not registered for VAT, so set "
        "firm_vat_voluntarily_registered to false. Defaults to false."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/54",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/204",
    )
