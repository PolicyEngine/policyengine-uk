from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)


class best_start_pregnancy_and_baby_payment(Variable):
    label = "Best Start Grant Pregnancy and Baby Payment"
    documentation = (
        "Models one payment for each child born during the fiscal year, from "
        "the grant's start on 10 December 2018, or "
        "for a pregnancy of at least 24 completed weeks if no birth is counted "
        "in the same year. It checks other children's ages at the first birth "
        "in the year, using the model's midyear age date for a prenatal claim. "
        "Application delays, placements, stillbirths and previous awards "
        "are not inferred. Supply the higher-rate exception where "
        "relevant. Extra payments for multiple births use the existing "
        "multiple-birth flag or, before birth, the number of babies expected."
    )
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    defined_for = "best_start_grant_eligible"
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/2"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.social_security_scotland.best_start_grant
        person = benunit.members
        year = period.start.year
        birth = birth_instant(person, period)
        year_start = grid_month(year, 4)
        year_end = grid_month(year + 1, 4)
        any_birth_this_year = benunit.any((birth >= year_start) & (birth < year_end))
        grant_start = yyyymmdd_to_grid_months(p.pregnancy_and_baby_start_date)
        born_this_year = (birth >= max_(year_start, grant_start)) & (birth < year_end)
        newborns = benunit.sum(born_this_year)
        assessment_date = where(
            newborns > 0,
            benunit.min(where(born_this_year, birth, year_end)),
            grid_month(year, 10),
        )
        assessment_date = benunit.project(assessment_date)
        older_child_cutoff = assessment_date - p.older_child_age_limit * MONTHS_IN_YEAR
        other_children = (
            ~person("is_claimant_or_partner", period)
            & (birth > older_child_cutoff)
            & (birth < assessment_date)
            & ~born_this_year
        )
        has_older_child = benunit.any(other_children)
        pregnant = benunit.any(
            person("best_start_pregnancy_weeks", period) >= p.pregnancy_minimum_weeks
        )
        expected = max_(benunit("best_start_expected_babies", period), 1)
        babies = where(
            newborns > 0, newborns, expected * pregnant * ~any_birth_this_year
        )
        higher_rate_exception = benunit(
            "best_start_higher_birth_payment_exception", period
        )
        higher_rate = (babies > 0) & (~has_older_child | higher_rate_exception)
        multiple_birth = benunit.any(
            born_this_year & person("child_limit_multiple_birth_exception", period)
        )
        multiple_birth_supplement = where(newborns > 0, multiple_birth, expected > 1)
        return (
            higher_rate * p.pregnancy_and_baby_first_child_amount
            + (babies - higher_rate + multiple_birth_supplement * (babies > 0))
            * p.pregnancy_and_baby_subsequent_child_amount
        )
