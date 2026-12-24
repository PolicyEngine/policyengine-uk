from policyengine_uk.model_api import *


class savings_interest_income(Variable):
    value_type = float
    entity = Person
    label = "Savings interest outside tax-free accounts"
    documentation = (
        "Interest gross of tax, excluding ISA and other exempt interest. "
        "Tax-free interest is additional. Supported dataset loaders convert "
        "legacy gross savings inputs to this convention before calculation."
    )
    definition_period = YEAR
    reference = "Income Tax (Trading and Other Income) Act 2005 s. 365(1)(a)"
    unit = GBP
    quantity_type = FLOW
    # An amount entered for one year and read in a later one grows by the OBR's
    # savings income forecast per person, the series uprating_indices.yaml
    # lists for this input.
    uprating = "gov.economic_assumptions.indices.obr.per_capita.savings_income"
