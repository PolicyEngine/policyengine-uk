from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class additional_home_country(Variable):
    value_type = Enum
    possible_values = Country
    default_value = Country.UNKNOWN
    entity = Household
    label = "Country of the additional home"
    documentation = (
        "The UK country that the home in additional_home_value is in, which "
        "need not be the country the household lives in. The High Value Council "
        "Tax Surcharge applies only to a home in England. The default, UNKNOWN, "
        "means no charge."
    )
    definition_period = YEAR
