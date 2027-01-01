from policyengine_uk.model_api import *


class domestic_rates_disabled_persons_allowance(Variable):
    value_type = float
    entity = Household
    label = "Disabled Person's Allowance on domestic rates"
    documentation = (
        "The rebate on a Northern Ireland home adapted for a disabled "
        "resident: the rates on 25% of its capital value, so 25% of the bill. "
        "It is paid only where "
        "qualifies_for_domestic_rates_disabled_persons_allowance is supplied."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "qualifies_for_domestic_rates_disabled_persons_allowance"
    reference = "https://www.legislation.gov.uk/nisi/1977/2157/article/31A"

    def formula_2007_01_01(household, period, parameters):
        p = parameters(
            f"{period.start.year}-04-01"
        ).gov.local_authorities.domestic_rates
        country = household("country", period)
        bill = max_(household("domestic_rates", period), 0)
        return where(
            country == country.possible_values.NORTHERN_IRELAND,
            bill * p.disabled_persons_allowance.rate,
            0,
        )
