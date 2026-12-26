from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    add_months_to_yyyymmdd,
    birth_day,
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.variables.gov.social_security_scotland.best_start_qualifying_benefit import (
    can_apply_with_an_award,
)


class best_start_early_learning_payment(Variable):
    label = "Best Start Grant Early Learning Payment"
    documentation = (
        "Assigns the one-off award to the fiscal year in which the child "
        "first meets the age requirement. The application window stays "
        "open until age three and a half, so in 2019-20 the payment also "
        "covers children who had turned two before it began on 29 April 2019 "
        "and were not yet three and a half. The annual model does not "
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
        birth = birth_instant(person, period)
        start = yyyymmdd_to_grid_months(p.early_learning_start_date)
        first_eligible = max_(
            birth + p.early_learning_minimum_age * MONTHS_IN_YEAR, start
        )
        # The window closes at the end of the day six months after the third
        # birthday, so compare calendar days.
        last_day = add_months_to_yyyymmdd(
            birth_day(person, period), p.early_learning_maximum_age * MONTHS_IN_YEAR
        )
        eligible_this_year = (
            (first_eligible >= grid_month(year, 4))
            & (first_eligible < grid_month(year + 1, 4))
            & (last_day >= p.early_learning_start_date)
        )
        return (
            person.benunit("best_start_grant_eligible", period)
            & eligible_this_year
            & can_apply_with_an_award(
                person,
                period,
                parameters,
                add_months_to_yyyymmdd(
                    birth_day(person, period),
                    p.early_learning_minimum_age * MONTHS_IN_YEAR,
                ),
                last_day,
            )
        ) * p.early_learning_amount
