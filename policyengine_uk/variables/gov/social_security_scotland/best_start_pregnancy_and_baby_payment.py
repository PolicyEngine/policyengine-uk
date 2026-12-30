from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    add_months_to_yyyymmdd,
    birth_day,
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.variables.gov.dwp.ssmg_reported import saved_scottish_receipt


class best_start_pregnancy_and_baby_payment(Variable):
    label = "Best Start Grant Pregnancy and Baby Payment"
    documentation = (
        "Models one payment for each child born during the fiscal year, or "
        "for a pregnancy of at least 24 completed weeks if no birth is counted "
        "in the same year. It checks other children's ages at the first birth "
        "in the year, or at the grant's start if later, using the model's midyear age date for a prenatal claim. "
        "Application delays, placements, stillbirths and previous awards "
        "are not inferred. Supply the higher-rate exception where "
        "relevant. The grant began on 10 December 2018 and could be claimed "
        "up to six months after the birth, so 2018-19 covers births from 10 "
        "June 2018. A reported Sure Start Maternity Grant in that year is "
        "assigned to the first birth in the family, or to the pregnancy "
        "if there is no birth. The first delivery includes marked multiples "
        "born up to two calendar days later. Extra payments for multiple births use the existing "
        "multiple-birth flag or, before birth, the number of babies expected."
    )
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    defined_for = "best_start_grant_eligible"
    reference = (
        "https://www.legislation.gov.uk/ssi/2018/370/schedule/2",
        "https://www.legislation.gov.uk/ssi/2019/110/regulation/9",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.social_security_scotland.best_start_grant
        person = benunit.members
        year = period.start.year
        birth = birth_instant(person, period)
        year_start = grid_month(year, 4)
        year_end = grid_month(year + 1, 4)
        responsible = person("best_start_responsible_for_child", period)
        in_year = responsible & (birth >= year_start) & (birth < year_end)
        any_birth_this_year = benunit.any(in_year)
        # Schedule 2 paragraph 2(1)(a): the last day to apply is six months after
        # the birth. Paragraph 1(b): not if a maternity grant was paid.
        birth_date = birth_day(person, period)
        start = p.pregnancy_and_baby_start_date
        last_day = add_months_to_yyyymmdd(birth_date, p.pregnancy_and_baby_claim_months)
        # The receipt identifies the family, not the child. Match the first
        # delivery only, so a separate later birth can still qualify.
        multiple = person("child_limit_multiple_birth_exception", period)
        born_this_year = in_year & (last_day >= start)
        had_maternity_grant = np.zeros_like(any_birth_this_year)
        if year == 2018:
            had_maternity_grant = benunit.any(
                saved_scottish_receipt(person, period) > 0
            )
            # Count calendar days even when the delivery spans a month end.
            months = (birth_date // 10000 - 1970) * 12 + birth_date // 100 % 100 - 1
            first_day = months.astype("datetime64[M]").astype("datetime64[D]")
            days = first_day.astype(np.int64) + birth_date % 100 - 1
            first = benunit.min(where(in_year, days, np.inf))
            elapsed = days - benunit.project(first)
            same_delivery = (elapsed == 0) | (multiple & (elapsed <= 2))
            born_this_year &= ~(benunit.project(had_maternity_grant) & same_delivery)
        newborns = benunit.sum(born_this_year)
        assessment_date = where(
            newborns > 0,
            benunit.min(where(born_this_year, birth, year_end)),
            grid_month(year, 10),
        )
        # Nobody could apply before the grant began.
        assessment_date = max_(
            benunit.project(assessment_date), yyyymmdd_to_grid_months(start)
        )
        older_child_cutoff = assessment_date - p.older_child_age_limit * MONTHS_IN_YEAR
        other_children = (
            responsible
            & ~person("is_claimant_or_partner", period)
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
            newborns > 0,
            newborns,
            expected * pregnant * ~any_birth_this_year * ~had_maternity_grant,
        )
        higher_rate_exception = benunit(
            "best_start_higher_birth_payment_exception", period
        )
        higher_rate = (babies > 0) & (~has_older_child | higher_rate_exception)
        multiple_birth = benunit.any(born_this_year & multiple)
        multiple_birth_supplement = where(newborns > 0, multiple_birth, expected > 1)
        return (
            higher_rate * p.pregnancy_and_baby_first_child_amount
            + (babies - higher_rate + multiple_birth_supplement * (babies > 0))
            * p.pregnancy_and_baby_subsequent_child_amount
        )
