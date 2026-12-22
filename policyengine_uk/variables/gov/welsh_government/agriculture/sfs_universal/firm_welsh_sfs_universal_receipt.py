from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_welsh_sfs_universal_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Sustainable Farming Scheme Universal layer payments received by the firm"
    documentation = (
        "The Universal layer of the Welsh Sustainable Farming Scheme, from "
        "the 2026 scheme year. The Welsh Government pays it from Exchequer "
        "funds (the devolved budget). Formula, under "
        "gov.welsh_government.agriculture.sfs_universal, with inputs floored "
        "at 0: the gross Universal Payment is the whole farm payment "
        "(whole_farm_rate: £70 per eligible hectare for the first 70 ha and "
        "£2 above, on firm_sfs_universal_eligible_hectares), plus the social "
        "value payment (social_value_rate, £107, on the same hectares), the "
        "habitat payment (habitat_rate, £69, on "
        "firm_sfs_universal_habitat_hectares) and the woodland payment "
        "(woodland_rate, £62, on firm_sfs_universal_woodland_hectares). "
        "Capping then removes 0% of the part up to £25,000, 5% to £50,000, "
        "10% to £150,000, 15% to £200,000, 30% to £250,000, 55% to £300,000 "
        "and 100% above. ASSUMPTION: the page does not say the capping bands "
        "are marginal; they are coded as marginal. A firm with more than 0 "
        "and at most 100 eligible hectares then gets the £1,000 stability "
        "payment, added after capping (the page does not say whether it is "
        "capped; assumed not). The model year reads the scheme (calendar) "
        "year; balance payments start in mid-December. The rule gives 0 "
        "before 2026, when the scheme starts. No 2028 rates are published, "
        "so the 2027 rates are carried forward, not a forecast. Not "
        "modelled: the entry test (at least 3 ha or more than 550 standard "
        "labour hours), the rule that a farm cannot also claim the Basic "
        "Payment Scheme, and the one-off £5m top-up for 2026 spread across "
        "all Universal and BPS payments. The payment is a taxable trading "
        "receipt; it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.wales/sustainable-farming-scheme-2026-scheme-description-html",
        "https://www.gov.wales/overview-sustainable-farming-scheme-universal-layer-2027",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.welsh_government.agriculture.sfs_universal
        hectares = max_(firm("firm_sfs_universal_eligible_hectares", period), 0)
        habitat = max_(firm("firm_sfs_universal_habitat_hectares", period), 0)
        woodland = max_(firm("firm_sfs_universal_woodland_hectares", period), 0)
        gross = (
            p.whole_farm_rate.calc(hectares)
            + hectares * p.social_value_rate
            + habitat * p.habitat_rate
            + woodland * p.woodland_rate
        )
        capped = gross - p.capping.calc(gross)
        stability = p.stability_payment
        gets_stability = (hectares > 0) & (hectares <= stability.max_hectares)
        return capped + where(gets_stability, stability.amount, 0)
