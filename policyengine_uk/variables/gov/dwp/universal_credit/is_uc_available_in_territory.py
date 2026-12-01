from policyengine_uk.model_api import *


class is_uc_available_in_territory(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit has begun in the claimant's territory"
    documentation = (
        "Applies the Northern Ireland commencement boundary at the annual "
        "reference date. The annual model first includes Northern Ireland "
        "in 2018 and assumes the supplied claim meets local rollout rules."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/nisr/2017/190/article/4/made"

    def formula(benunit, period, parameters):
        country = benunit.household("country", period)
        commenced = parameters(period).gov.dwp.universal_credit.commencement
        return (country != country.possible_values.NORTHERN_IRELAND) | (
            commenced.northern_ireland
        )
