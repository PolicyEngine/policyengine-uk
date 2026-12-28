from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_farm_sustainability_payment_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Farm Sustainability Payment received by the firm"
    documentation = (
        "Northern Ireland's Farm Sustainability Payment, which replaced the "
        "Basic Payment Scheme from the 2026 scheme year. DAERA pays it from "
        "Exchequer funds (the devolved budget). Formula: the gross payment "
        "(firm_ni_fsp_gross_value, floored at 0), less the penalties for a "
        "missed training condition, less the capping reduction on what is "
        "left. The penalties (gov.daera.agriculture."
        "farm_sustainability_payment.conditionality_penalty) are 10% in 2027 "
        "and 15% from 2028 for the Soil Nutrient Health Scheme, and 10% in "
        "2028 and 15% from 2029 for bovine genetics. The two add, as DAERA's "
        "penalty table shows (25% in 2028, 30% from 2029). Capping is "
        "a marginal scale (gov.daera.agriculture.farm_sustainability_payment"
        ".capping): 0% up to £60,000, then 10%, 20%, 30%, 40% and 100% on "
        "the parts above £60,000, £80,000, £100,000, £150,000 and £190,000 "
        "in 2026, and 20%, 40%, 60%, 80% and 100% from 2027. The model year "
        "reads the scheme (calendar) year; the 2026 year was paid from 1 "
        "September 2026. The rule gives 0 before 2026; years after 2027 "
        "carry the 2027 capping rates forward, not a forecast. Not modelled: "
        "the top-slicing of entitlement values that funds "
        "the Beef Carbon Reduction Scheme, which the gross input already "
        "reflects. The payment is a taxable trading receipt; it is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisr/2025/179/made",
        "https://www.legislation.gov.uk/eur/2014/809/article/6",
        "https://www.daera-ni.gov.uk/articles/sap-payment-schemes",
        "https://www.legislation.gov.uk/eur/2013/1307/article/11",
    )

    def formula(firm, period, parameters):
        payment = parameters(period).gov.daera.agriculture.farm_sustainability_payment
        capping = payment.capping
        gross = max_(firm("firm_ni_fsp_gross_value", period), 0)
        if len(capping.thresholds) == 0:
            # No Farm Sustainability Payment before the 2026 scheme year.
            return gross * 0
        penalty = payment.conditionality_penalty
        # Both penalties are shares of the gross payment, taken before capping.
        penalty_rate = (
            firm("firm_ni_fsp_missed_soil_health_training", period)
            * penalty.soil_nutrient_health_scheme
            + firm("firm_ni_fsp_missed_bovine_genetics_training", period)
            * penalty.bovine_genetics
        )
        after_penalty = gross * (1 - penalty_rate)
        return after_penalty - capping.calc(after_penalty)
