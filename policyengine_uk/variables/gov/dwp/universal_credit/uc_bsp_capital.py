from policyengine_uk.model_api import *


class uc_bsp_capital(Variable):
    value_type = float
    entity = Person
    label = "Retained Bereavement Support Payment capital for Universal Credit"
    documentation = (
        "Balance retained from the initial payment or a qualifying lump sum of "
        "more than one transitional instalment for a cohabiting survivor. "
        "Enter it separately from other savings and financial capital."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/10/paragraph/20"
