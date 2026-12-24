from policyengine_uk.model_api import *


class domestic_rates_less_reliefs(Variable):
    value_type = float
    entity = Household
    label = "Domestic rates after reliefs"
    documentation = (
        "A Northern Ireland household's domestic rates bill (domestic_rates) "
        "after Disabled Person's Allowance and Lone Pensioner Allowance. "
        "Not taken off, because the model doesn't calculate them: the Housing "
        "Benefit rate rebate and the low-income Rate Relief schemes (SR "
        "2007/203, 2007/204 and 2017/184). The cap on a home's capital value "
        "(£400,000 from 1 April 2009, SR 2009/77) isn't applied either: the "
        "model holds the bill, not the capital value, so a supplied bill "
        "should already reflect the cap."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisi/1977/2157/article/30A",
        "https://www.legislation.gov.uk/nisi/1977/2157/article/31A",
        "https://www.legislation.gov.uk/nisr/2007/184",
    )

    def formula(household, period, parameters):
        return (
            household("domestic_rates", period)
            - household("domestic_rates_disabled_persons_allowance", period)
            - household("lone_pensioner_allowance", period)
        )
