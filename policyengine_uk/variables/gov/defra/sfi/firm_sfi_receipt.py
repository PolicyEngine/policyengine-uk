from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sfi_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Sustainable Farming Incentive payments received by the firm"
    documentation = (
        "Sustainable Farming Incentive payments, which the Rural Payments "
        "Agency pays from Exchequer funds for environmental land management "
        "actions in England. Formula: the SFI26 agreement value "
        "(firm_sfi26_agreement_value, floored at 0) capped at "
        "gov.defra.sfi.sfi26_annual_cap, plus SFI23 and SFI24 agreement "
        "payments (firm_sfi23_and_sfi24_agreement_value, floored at 0), which "
        "have no agreement cap. Before 2026 SFI26 did not exist, so the cap is "
        "0 and its value counts as 0; later years carry the 2026 cap forward, "
        "not a forecast. Only the cap is computed: the action rates times "
        "hectares or units are supplied in the two inputs. Not modelled: the "
        "SFI24 £9,300 cap, which applies only to one group of the re-opened "
        "offer, the 25% limit on limited-area actions, and the difference "
        "between agreement years and fiscal years. The payments are taxable "
        "trading receipts; they are not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/sustainable-farming-incentive-2026-sfi26/sfi26-scheme-rules-and-guidance"

    def formula(firm, period, parameters):
        cap = parameters(period).gov.defra.sfi.sfi26_annual_cap
        sfi26 = max_(firm("firm_sfi26_agreement_value", period), 0)
        earlier = max_(firm("firm_sfi23_and_sfi24_agreement_value", period), 0)
        return min_(sfi26, cap) + earlier
