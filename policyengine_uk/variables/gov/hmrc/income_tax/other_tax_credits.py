from policyengine_uk.model_api import *


class other_tax_credits(Variable):
    label = "Other Income Tax reductions"
    documentation = (
        "Supply the combined amount of other Step 6 tax reductions, such as "
        "investment reliefs and relief for qualifying maintenance payments. Enter "
        "allowable foreign tax relief in foreign_tax_credit so it applies last. "
        "Supply residential finance costs separately for the "
        "property_finance_cost_relief calculation. The model applies the aggregate "
        "Step 5 cap through income_tax_reductions. Include any restrictions specific "
        "to an individual relief in the amount supplied, including the Gift Aid limit "
        "on investment reliefs under section 29(4A) to (4C)."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 26",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/26",
        ),
        dict(
            title="Income Tax Act 2007 s. 29",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/29",
        ),
        dict(
            title="Income Tax Act 2007 s. 453",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/453",
        ),
    ]
