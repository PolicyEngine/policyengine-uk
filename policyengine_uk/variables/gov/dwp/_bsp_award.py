import numpy as np

from policyengine_uk.model_api import max_, min_, where
from policyengine_uk.utils.dates import (
    add_months_to_yyyymmdd,
    first_day_after_months_beginning_with,
)

BSP_START = 20170406
REMEDIAL_ORDER_EFFECT = 20180830
REMEDIAL_ORDER_START = 20230209


def has_bsp_claim(person, period):
    """Identify claims with enough information to replace the reported award."""
    relationship = person("bsp_relationship_at_death", period)
    contribution = person("bsp_contribution_condition", period)
    return (
        (person("bsp_death_date", period) != 0)
        & (relationship != relationship.possible_values.UNKNOWN)
        & (contribution != contribution.possible_values.UNKNOWN)
    )


def _check_dates(dates, variable):
    """Reject invalid calendar dates before calculating the award."""
    valid = (dates >= 10101) & (dates == add_months_to_yyyymmdd(dates, 0))
    if not valid.all():
        raise ValueError(f"{variable} must be a calendar date written as YYYYMMDD.")


def bsp_award(person, period, parameters, *, assessment_date=None):
    """Calculate tax-year cash and the regular monthly rate on an assessment date."""
    death = person("bsp_death_date", period)
    year = period.start.year
    year_start = year * 10000 + 406
    next_year_start = year_start + 10000
    active = has_bsp_claim(person, period)
    active &= (death < next_year_start) & (next_year_start > BSP_START)
    lump_sums = np.zeros(death.shape)
    instalments = np.zeros(death.shape)
    monthly_on_date = np.zeros(death.shape)
    if not active.any():
        return lump_sums, instalments, monthly_on_date

    p = parameters(period).gov.dwp.bsp
    death = death[active]
    given_claim = person("bsp_claim_date", period)[active]
    relationship = person("bsp_relationship_at_death", period)[active]
    relationships = relationship.possible_values
    cohabiting = relationship == relationships.COHABITING_PARTNER
    partnered = cohabiting | (relationship == relationships.SPOUSE_OR_CIVIL_PARTNER)
    high_rate = person("bsp_higher_rate_eligible", period)[active]
    contribution = person("bsp_contribution_condition", period)[active]
    resident = person("bsp_residence_condition_met", period)[active]
    pension_age = person("state_pension_age_date", period)[active]

    transitional = cohabiting & (death < REMEDIAL_ORDER_START)
    early_death = transitional & (death < REMEDIAL_ORDER_EFFECT)
    opening = where(transitional, REMEDIAL_ORDER_START, death)
    claim = where(given_claim == 0, opening, given_claim)
    _check_dates(death, "bsp_death_date")
    _check_dates(claim, "bsp_claim_date")
    eligible = (
        (death >= BSP_START)
        & (death < pension_age)
        & (claim >= opening)
        & partnered
        & (~cohabiting | high_rate)
        & (contribution == contribution.possible_values.MET)
        & resident
    )

    months = np.arange(1, p.instalment_months + 1)
    recurrences = add_months_to_yyyymmdd(death[:, None], months)
    backdated_start = add_months_to_yyyymmdd(claim, -p.backdating_months)
    prompt = claim <= add_months_to_yyyymmdd(death, p.backdating_months)
    regular_start = where(prompt, death, backdated_start)
    # Regulation 19(2) includes the entitlement day in the three-month
    # claim window. A late ordinary claim starts after the corresponding day.
    regular_award = prompt[:, None] | (recurrences > backdated_start[:, None])

    # Regulations 2 and 3 use the day of death even during the transitional period.
    if transitional.any():
        # Find the first recurrence on or after 9 February 2023.
        first = REMEDIAL_ORDER_START // 100 * 100 + death % 100
        first_offset = (first < REMEDIAL_ORDER_START).astype(int)
        transitional_dates = add_months_to_yyyymmdd(
            first[:, None], months - 1 + first_offset[:, None]
        )
        before_effect = (recurrences < REMEDIAL_ORDER_EFFECT).sum(axis=1)
        remaining = p.instalment_months - before_effect
        order_months = (
            (claim // 10000 - REMEDIAL_ORDER_START // 10000) * 12
            + (claim // 100 % 100 - REMEDIAL_ORDER_START // 100 % 100)
            - (claim % 100 < REMEDIAL_ORDER_START % 100)
        )
        full_window = claim <= add_months_to_yyyymmdd(
            REMEDIAL_ORDER_START, p.transitional_full_claim_months
        )
        late_remaining = p.transitional_late_claim_months - order_months
        early_months = where(full_window, remaining, min_(remaining, late_remaining))
        transitional_months = where(early_death, early_months, p.instalment_months)
        transitional_backdated_start = add_months_to_yyyymmdd(
            claim, -p.transitional_backdating_months
        )
        transitional_start = where(
            full_window | early_death,
            REMEDIAL_ORDER_START,
            transitional_backdated_start,
        )
        in_award = where(
            transitional[:, None],
            (months <= transitional_months[:, None])
            & (transitional_dates >= transitional_start[:, None]),
            regular_award,
        )
        recurrences = where(transitional[:, None], transitional_dates, recurrences)
        award_start = where(transitional, transitional_start, regular_start)
    else:
        in_award = regular_award
        award_start = regular_start

    monthly_rate = where(high_rate, p.higher.monthly, p.standard.monthly)
    payable = in_award & (recurrences < pension_age[:, None])
    # Attribute arrears and the initial payment to the claim date.
    paid = max_(recurrences, claim[:, None])
    count = (payable & (paid >= year_start) & (paid < next_year_start)).sum(axis=1)
    instalments[active] = eligible * count * monthly_rate

    if assessment_date is not None:
        assessed = assessment_date[active, None]
        # Keep the day of death as the anchor after short-month recurrences.
        next_recurrence = add_months_to_yyyymmdd(
            recurrences // 100 * 100 + death[:, None] % 100, 1
        )
        # A regular instalment sets the monthly rate until the next recurrence
        # or State Pension age. Arrears precede the claim.
        current = (
            payable
            & (recurrences >= claim[:, None])
            & (recurrences <= assessed)
            & (assessed < next_recurrence)
            & (assessed < pension_age[:, None])
        ).any(axis=1)
        monthly_on_date[active] = eligible * current * monthly_rate

    # The prescribed period for the initial payment includes its opening day.
    lump_deadline = first_day_after_months_beginning_with(
        opening, p.lump_sum_claim_months
    )
    # A post-Order cohabiting claim follows regulation 3(2)(c), which
    # includes the anniversary and has no separate 12-month claim limit.
    within_lump_window = (claim < lump_deadline) | (
        cohabiting
        & ~transitional
        & (claim == add_months_to_yyyymmdd(death, p.lump_sum_claim_months))
    )
    lump_sums[active] = (
        eligible
        & ~early_death
        & within_lump_window
        & (award_start < pension_age)
        & (claim >= year_start)
        & (claim < next_year_start)
    ) * where(high_rate, p.higher.lump_sum, p.standard.lump_sum)
    return lump_sums, instalments, monthly_on_date
