from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_reverse_charge_services(Variable):
    label = "Services received from abroad under the VAT reverse charge"
    documentation = (
        "The value, excluding VAT, of services the firm received in the year "
        "from suppliers belonging outside the UK whose place of supply is "
        "the UK, which it must account for under the reverse charge (VATA "
        "1994 s.8), all at the standard rate. A registered firm accounts for "
        "output VAT on them (firm_reverse_charge_vat) and treats the same "
        "amount as input tax, recovered under the partial exemption rules "
        "(VAT Notice 741A section 5.2). Leave that VAT out of "
        "firm_input_vat. The value counts towards the registration test "
        "(Notice 741A section 5.7, firm_vat_registration_turnover), but not "
        "towards the partial exemption proportion (s.8(3)). Leave out "
        "services listed in Notice 741A section 5.10, which do not count. "
        "The domestic reverse charge (construction, mobile phones and "
        "others) is not modelled here. Defaults to 0; negative values are "
        "read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/8",
        "https://www.gov.uk/guidance/vat-place-of-supply-of-services-notice-741a",
    )
