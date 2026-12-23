from policyengine_uk.model_api import *


class category_d_state_pension_assessed_basic(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Assessed annual Category A or B basic pension"
    unit = GBP
    quantity_type = FLOW
    default_value = 0
    documentation = (
        "Known annual unincremented Category A or B basic pension payable for "
        "the assessed route's same 52 weeks. Excludes Category D, additional "
        "pension, graduated retirement benefit and age addition. Zero is a "
        "known assessed zero only when the assessment mode is selected. "
        "Supply each year's amount: the model does not uprate it."
    )
