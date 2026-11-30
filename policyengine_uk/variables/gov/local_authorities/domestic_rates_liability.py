from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class domestic_rates_liability(Variable):
    value_type = float
    entity = Household
    label = "Domestic rates liability"
    documentation = (
        "The supplied domestic rates bill, which applies in Northern Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisi/1977/2157/article/6",
        "https://www.legislation.gov.uk/nisi/1977/2157/article/9",
    )

    def formula(household, period, parameters):
        in_northern_ireland = household("country", period) == Country.NORTHERN_IRELAND
        return where(in_northern_ireland, household("domestic_rates", period), 0)
