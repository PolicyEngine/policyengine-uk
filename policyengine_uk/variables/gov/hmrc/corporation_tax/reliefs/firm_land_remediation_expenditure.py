from policyengine_uk.model_api import *


class firm_land_remediation_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying land remediation expenditure of its trade"
    documentation = (
        "Qualifying land remediation expenditure the company incurs in the "
        "year on land in the UK that was contaminated or long-term derelict "
        "when it acquired its major interest, and deducts in computing the "
        "profits of its trade (CTA 2009 s.1149 and Part 14 Chapter 2). Spend "
        "deducted in a UK property business goes in "
        "firm_land_remediation_expenditure_property_business instead. The "
        "spend itself is already in firm_taxable_trading_profit; the model "
        "deducts only the extra 50% "
        "(firm_land_remediation_additional_deduction). Enter only the spend "
        "on which the company claims the "
        "relief. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1149"
