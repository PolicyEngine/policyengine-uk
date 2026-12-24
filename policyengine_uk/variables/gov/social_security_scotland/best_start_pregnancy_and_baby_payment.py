from policyengine_uk.model_api import *
from policyengine_uk.utils.best_start_grant import best_start_grant_terms
from policyengine_uk.utils.dates import (
    add_months_to_yyyymmdd,
    birth_instant,
    grid_month,
    grid_months_to_yyyymmdd,
    yyyymmdd_to_grid_months,
)


class best_start_pregnancy_and_baby_payment(Variable):
    label = "Best Start Grant Pregnancy and Baby Payment"
    documentation = (
        "Models one payment for each child born during the fiscal year, or "
        "for a pregnancy of at least 24 completed weeks if no birth is counted "
        "in the same year. It checks other children's ages at the first birth "
        "in the year, using the model's midyear age date for a prenatal claim. "
        "Applications opened on 10 December 2018. For a baby born in the six "
        "months before, who could still be claimed for, the application counts "
        "as made that day, unless the family had Sure Start Maternity Grant. "
        "Other application delays, placements, stillbirths and previous awards "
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
        p = best_start_grant_terms(parameters, period)
        person = benunit.members
        year = period.start.year
        birth = birth_instant(person, period)
        year_start = grid_month(year, 4)
        year_end = grid_month(year + 1, 4)
        # A family applies at the birth, or on the first day it can if later.
        opening_day = p.first_application_date.pregnancy_and_baby
        opening = yyyymmdd_to_grid_months(opening_day)
        application = max_(birth, opening)
        last_day = add_months_to_yyyymmdd(
            grid_months_to_yyyymmdd(birth), p.pregnancy_and_baby_deadline
        )
        claimed_this_year = (
            (application >= year_start)
            & (application < year_end)
            & (last_day >= opening_day)
        )
        newborns = benunit.sum(claimed_this_year)
        assessment_date = where(
            newborns > 0,
            benunit.min(where(claimed_this_year, application, year_end)),
            max_(grid_month(year, 10), opening),
        )
        assessment_date = benunit.project(assessment_date)
        older_child_cutoff = assessment_date - p.older_child_age_limit * MONTHS_IN_YEAR
        other_children = (
            ~person("is_claimant_or_partner", period)
            & (birth > older_child_cutoff)
            & (birth < assessment_date)
            & ~claimed_this_year
        )
        has_older_child = benunit.any(other_children)
        pregnant = benunit.any(
            person("best_start_pregnancy_weeks", period) >= p.pregnancy_minimum_weeks
        )
        expected = max_(benunit("best_start_expected_babies", period), 1)
        # Schedule 2 paragraph 1(aa) and (b): not after a Sure Start Maternity
        # Grant for the child.
        had_maternity_grant = add(benunit, period, ["ssmg"]) > 0
        babies = where(newborns > 0, newborns, expected * pregnant) * (
            ~had_maternity_grant
        )
        higher_rate_exception = benunit(
            "best_start_higher_birth_payment_exception", period
        )
        higher_rate = (babies > 0) & (~has_older_child | higher_rate_exception)
        multiple_birth = benunit.any(
            claimed_this_year & person("child_limit_multiple_birth_exception", period)
        )
        multiple_birth_supplement = where(newborns > 0, multiple_birth, expected > 1)
        return (
            higher_rate * p.pregnancy_and_baby_first_child_amount
            + (babies - higher_rate + multiple_birth_supplement * (babies > 0))
            * p.pregnancy_and_baby_subsequent_child_amount
        )
