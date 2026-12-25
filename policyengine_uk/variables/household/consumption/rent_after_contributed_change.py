from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import raised_rent


class rent_after_contributed_change(Variable):
    value_type = float
    entity = Household
    label = "Rent after the contributed change to rents"
    documentation = (
        "The household's rent, raised by the percentage in "
        "gov.contrib.policyengine.economy.rent. It is the recorded rent "
        "unless a reform sets that percentage."
    )
    definition_period = YEAR
    unit = GBP

    def formula(household, period, parameters):
        return raised_rent(household, "rent", period)
