from policyengine_uk.model_api import *


class domestic_rates_poundage(Variable):
    value_type = float
    entity = Household
    label = "Domestic rates poundage"
    documentation = (
        "The combined regional and district domestic rate per pound of "
        "rateable capital value for the household's Northern Ireland district. "
        "The lookup gives zero for authorities outside Northern Ireland."
    )
    definition_period = YEAR
    unit = "/1"

    def formula(household, period, parameters):
        authorities = household("local_authority", period).decode_to_str()
        local = parameters(f"{period.start.year}-04-30").gov.local_authorities
        rates = local.domestic_rates.rates._children
        return np.array([rates.get(authority, 0) for authority in authorities])
