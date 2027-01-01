from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_instant, yyyymmdd_to_grid_months


class best_start_school_age_payment(Variable):
    label = "Best Start Grant School Age Payment"
    documentation = (
        "Assigns one payment to the fiscal year in which the child is first "
        "old enough to start school. For the 2026 award this includes dates "
        "of birth from 1 March 2021 up to 28 February 2022, irrespective of "
        "whether the child actually starts school."
    )
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.best_start_grant
        if p.school_age_amount == 0:
            return 0
        first_birth_year = period.start.year - p.school_age_cohort
        # Schedule 4 sets the cohort boundary at 1 March.
        cohort_start = yyyymmdd_to_grid_months(first_birth_year * 10000 + 301)
        cohort_end = yyyymmdd_to_grid_months((first_birth_year + 1) * 10000 + 301)
        birth = birth_instant(person, period)
        return (
            person.benunit("best_start_grant_eligible", period)
            & person("best_start_responsible_for_child", period)
            & (birth >= cohort_start)
            & (birth < cohort_end)
        ) * p.school_age_amount
