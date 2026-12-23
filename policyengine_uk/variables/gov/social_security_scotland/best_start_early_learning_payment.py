from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_instant, grid_month


class best_start_early_learning_payment(Variable):
    label = "Best Start Grant Early Learning Payment"
    documentation = (
        "Assigns the one-off award to the fiscal year in which the child "
        "first meets the age requirement. The application window stays "
        "open until age three and a half. The annual model does not "
        "infer delayed awards, changes of carer, or repeated entitlement."
    )
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/3"

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.best_start_grant
        if p.early_learning_amount == 0:
            return 0
        year = period.start.year
        first_eligible = (
            birth_instant(person, period)
            + p.early_learning_minimum_age * MONTHS_IN_YEAR
        )
        eligible_this_year = (first_eligible >= grid_month(year, 4)) & (
            first_eligible < grid_month(year + 1, 4)
        )
        return (
            person.benunit("best_start_grant_eligible", period) & eligible_this_year
        ) * p.early_learning_amount
