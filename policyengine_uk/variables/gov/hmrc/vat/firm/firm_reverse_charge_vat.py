from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_reverse_charge_vat(Variable):
    label = "VAT on services received from abroad under the reverse charge"
    documentation = (
        "VAT at the standard rate on firm_reverse_charge_services, which a "
        "registered firm accounts for as output tax (VATA 1994 s.8(1)) and "
        "also counts as input tax (firm_vat_input_tax). Under normal "
        "accounting the two cancel for a fully taxable firm; a partly "
        "exempt firm recovers only part of the input tax, so the reverse "
        "charge costs it the rest. A member of the flat rate scheme records "
        "both outside the flat rate (VAT Notice 733 para 6.4), so they "
        "cancel. Like firm_vat_liability_if_registered, it is worked out as "
        "if the firm were registered; firm_vat counts it only for a "
        "registered firm. The change announced "
        "for April 2027, which confines the reverse charge to registered "
        "customers, is not law and is not modelled. With the input at its "
        "default of 0 it is 0."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/8",
        "https://www.gov.uk/guidance/vat-place-of-supply-of-services-notice-741a",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.vat.standard_rate
        services = max_(firm("firm_reverse_charge_services", period), 0)
        return services * rate
