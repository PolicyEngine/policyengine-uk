from policyengine_uk.model_api import *


class firm_land_remediation_expenditure_property_business(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying land remediation expenditure of its property business"
    documentation = (
        "Qualifying land remediation expenditure the company incurs in the "
        "year and deducts in computing the profits of its UK property "
        "business (CTA 2009 s.1149). It is separate from the spend deducted "
        "in the trade (firm_land_remediation_expenditure): enter each amount "
        "in one of the two only. The spend itself is already in "
        "firm_non_trading_profits and in firm_uk_property_business_profit; "
        "the model deducts only the extra 50% "
        "(firm_land_remediation_additional_deduction). Enter only the spend "
        "on which the company claims the relief, and supply "
        "firm_uk_property_business_profit with it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1149",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1152",
    )
