from policyengine_uk.model_api import *


class statutory_maternity_pay(Variable):
    label = "Statutory maternity pay"
    documentation = (
        "Statutory maternity pay received in the year. "
        "In a simulation of a household situation, it applies only to the "
        "year it is entered for. Enter it again for a later year it is also "
        "paid in. In a dataset it carries into later years, where this year's "
        "recipients stand for each later year's."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = (
        "Enter zero for this year's Maternity Allowance to calculate maternity "
        "pay if an earlier allowance would carry forward. A positive allowance "
        "blocks calculation for the whole year. For separate periods enter both "
        "actual annual amounts. "
        "The year's pay, where it is known. A nonzero amount here applies to "
        "that person instead of the one the model works out from entered facts "
        "(statutory_maternity_pay_calculated). Results read "
        "statutory_maternity_pay_received."
    )
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
