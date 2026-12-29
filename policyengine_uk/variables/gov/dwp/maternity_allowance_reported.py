from policyengine_uk.model_api import *


class maternity_allowance_reported(Variable):
    value_type = float
    entity = Person
    label = "Maternity allowance"
    documentation = (
        "A positive annual Maternity Allowance, including an amount carried "
        "from last year, prevents calculated Statutory Maternity Pay for the "
        "whole year. Enter zero for this year to calculate maternity pay. "
        "For separate periods enter both actual annual amounts."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
