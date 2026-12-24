from policyengine_uk.model_api import *
from policyengine_uk.utils.best_start_grant import best_start_grant_terms
from policyengine_uk.utils.dates import (
    add_months_to_yyyymmdd,
    birth_instant,
    grid_month,
    grid_months_to_yyyymmdd,
    yyyymmdd_to_grid_months,
)


class best_start_early_learning_payment(Variable):
    label = "Best Start Grant Early Learning Payment"
    documentation = (
        "Assigns the one-off award to the fiscal year in which the family "
        "can first apply. That is when the child meets the age requirement or, "
        "for a child who was already two when applications opened in April "
        "2019, that day. The application window stays "
        "open until age three and a half. The annual model does not "
        "infer delayed awards, changes of carer, or repeated entitlement."
    )
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/3"

    def formula(person, period, parameters):
        p = best_start_grant_terms(parameters, period)
        if p.early_learning_amount == 0:
            return 0
        year = period.start.year
        birth = birth_instant(person, period)
        opening_day = p.first_application_date.early_learning
        first_eligible = max_(
            birth + p.early_learning_minimum_age * MONTHS_IN_YEAR,
            yyyymmdd_to_grid_months(opening_day),
        )
        last_day = add_months_to_yyyymmdd(
            grid_months_to_yyyymmdd(birth), p.early_learning_deadline
        )
        eligible_this_year = (
            (first_eligible >= grid_month(year, 4))
            & (first_eligible < grid_month(year + 1, 4))
            & (last_day >= opening_day)
        )
        return (
            person.benunit("best_start_grant_eligible", period) & eligible_this_year
        ) * p.early_learning_amount
