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
        "(firm_ni_fsp_gross_value, floored at 0) less the capping reduction, "
        "a marginal scale (gov.daera.agriculture.farm_sustainability_payment"
        ".capping): 0% up to £60,000, then 10%, 20%, 30%, 40% and 100% on "
        "the parts above £60,000, £80,000, £100,000, £150,000 and £190,000 "
        "in 2026, and 20%, 40%, 60%, 80% and 100% from 2027. The model year "
        "reads the scheme (calendar) year; the 2026 year was paid from 1 "
        "September 2026. The rule gives 0 before 2026; years after 2027 "
        "carry the 2027 rates forward, not a forecast. Not modelled: the "
        "conditionality reductions from 2027 (up to 10% in 2027, 25% in 2028 "
        "and 30% from 2029 if the Soil Nutrient Health Scheme and Bovine "
        "Genetics conditions are not met), so every firm is treated as "
        "compliant; and the top-slicing of entitlement values that funds "
        "the Beef Carbon Reduction Scheme, which the gross input already "
        "reflects. The payment is a taxable trading receipt; it is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.daera-ni.gov.uk/articles/sap-payment-schemes",
        "https://www.legislation.gov.uk/eur/2013/1307/article/11",
    )

    def formula(firm, period, parameters):
        capping = parameters(
            period
        ).gov.daera.agriculture.farm_sustainability_payment.capping
        gross = max_(firm("firm_ni_fsp_gross_value", period), 0)
        if len(capping.thresholds) == 0:
            # No Farm Sustainability Payment before the 2026 scheme year.
            return gross * 0
        return gross - capping.calc(gross)
