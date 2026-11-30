from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class council_tax_liability(Variable):
    value_type = float
    entity = Household
    label = "Council Tax liability before reduction"
    documentation = "The supplied Council Tax bill, which applies in Great Britain."
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/1",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/70",
    )

    def formula(household, period, parameters):
        country = household("country", period)
        in_great_britain = (
            (country == Country.ENGLAND)
            | (country == Country.SCOTLAND)
            | (country == Country.WALES)
        )
        return where(in_great_britain, household("council_tax", period), 0)
