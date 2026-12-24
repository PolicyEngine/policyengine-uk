from policyengine_uk.model_api import *
from policyengine_uk.utils.best_start_grant import best_start_grant_terms


class best_start_grant_eligible(Variable):
    label = "Meets the Best Start Grant residence and qualifying benefit conditions"
    documentation = (
        "Treats residence and qualifying benefit receipt in the annual "
        "benefit unit as representative at the application date. Children in "
        "the benefit unit are treated as the family's responsibility."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ssi/2018/370/contents"

    def formula(benunit, period, parameters):
        p = best_start_grant_terms(parameters, period)
        if not (
            p.pregnancy_and_baby_first_child_amount
            or p.pregnancy_and_baby_subsequent_child_amount
            or p.early_learning_amount
            or p.school_age_amount
        ):
            return False
        country = benunit.household("country", period)
        return (country == country.possible_values.SCOTLAND) & (
            benunit("best_start_qualifying_benefit", period)
            | benunit("best_start_qualifying_young_parent", period)
        )
