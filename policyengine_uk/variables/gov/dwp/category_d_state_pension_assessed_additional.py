from policyengine_uk.model_api import *


class category_d_state_pension_assessed_additional(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Assessed annual additional pension and graduated retirement benefit"
    unit = GBP
    quantity_type = FLOW
    default_value = 0
    documentation = (
        "Known annual additional State Pension and graduated retirement benefit "
        "payable for the assessed route's same 52 weeks. Excludes basic pension, "
        "Category D, age addition, GMP-linked and deferral increments. These "
        "components do not reduce D within this route's ordinary overlap scope. "
        "Supply each year's amount: the model does not uprate it."
    )
