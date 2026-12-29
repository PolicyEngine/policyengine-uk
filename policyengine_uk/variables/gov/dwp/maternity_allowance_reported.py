from policyengine_uk.model_api import *


class maternity_allowance_reported(Variable):
    value_type = float
    entity = Person
    label = "Maternity allowance"
    documentation = (
        "Maternity Allowance received in the year. A positive amount prevents "
        "calculated Statutory Maternity Pay for the whole year. For separate "
        "periods enter both actual annual amounts. "
        "In a simulation of a household situation, it applies only to the "
        "year it is entered for. Enter it again for a later year it is also "
        "paid in. In a dataset it carries into later years, where this year's "
        "recipients stand for each later year's. There, enter zero for a year "
        "to calculate its maternity pay."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
