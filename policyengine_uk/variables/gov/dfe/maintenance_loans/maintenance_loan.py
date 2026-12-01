import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    MaintenanceLoanLivingArrangement,
)


def _complete_loan_taper_steps(income, threshold, taper):
    """Count complete £1 reductions at the statutory tariff."""
    # Locate the nearest band, then compare with its exact decimal boundary.
    # The tariff uses thousandths of a pound and income can have any precision.
    taper_in_thousandths = np.rint(taper * 1_000)
    nearest_band = np.rint(max_(0, income - threshold) * 1_000 / taper_in_thousandths)
    boundary = (threshold * 1_000 + nearest_band * taper_in_thousandths) / 1_000
    return nearest_band - ((nearest_band > 0) & (income < boundary))


class maintenance_loan(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan"
    documentation = (
        "Approximate full-time England maintenance loan for a non-final year. "
        "The 2025/26 and 2026/27 schedules deduct £1 per complete "
        "household income band and include the special support schedule and "
        "the separate loan for students aged 60 or over on the relevant date. "
        "Earlier years reuse the 2025/26 schedule. "
        "Later years reuse the 2026/27 schedule. "
        "Eligibility, living arrangement, assessed household income and "
        "age on the relevant date use proxies unless supplied."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80A/2025-09-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80B/2025-09-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80C/2025-09-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/105/2025-09-01",
    ]

    def formula(person, period, parameters):
        age = person("maintenance_loan_age_at_relevant_date", period)
        eligible = person("maintenance_loan_eligible", period)

        income = person("maintenance_loan_household_income", period)
        living_arrangement = person("maintenance_loan_living_arrangement", period)
        benefits_schedule = person("maintenance_loan_entitled_to_benefits", period)

        p = parameters(period).gov.dfe.maintenance_loans
        threshold = p.household_income.threshold

        full_time_maximum = p.full_time.maximum
        benefit_maximum = p.full_time.maximum_entitled_to_benefits
        living_with_parents = (
            living_arrangement == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS
        )
        away_in_london = (
            living_arrangement == MaintenanceLoanLivingArrangement.AWAY_IN_LONDON
        )

        standard_maximum_amount = select(
            [living_with_parents, away_in_london],
            [
                full_time_maximum.living_with_parents,
                full_time_maximum.away_in_london,
            ],
            default=full_time_maximum.away_outside_london,
        )
        benefit_maximum_amount = select(
            [living_with_parents, away_in_london],
            [
                benefit_maximum.living_with_parents,
                benefit_maximum.away_in_london,
            ],
            default=benefit_maximum.away_outside_london,
        )

        not_entitled_taper = p.full_time.taper.not_entitled
        one_stage_taper = select(
            [living_with_parents, away_in_london],
            [
                not_entitled_taper.living_with_parents,
                not_entitled_taper.away_in_london,
            ],
            default=not_entitled_taper.away_outside_london,
        )

        entitled_first_stage = p.full_time.taper.entitled_to_benefits.first_stage
        first_stage_taper = select(
            [living_with_parents, away_in_london],
            [
                entitled_first_stage.living_with_parents,
                entitled_first_stage.away_in_london,
            ],
            default=entitled_first_stage.away_outside_london,
        )

        entitled_second_stage = p.full_time.taper.entitled_to_benefits.second_stage
        second_stage_taper = select(
            [living_with_parents, away_in_london],
            [
                entitled_second_stage.living_with_parents,
                entitled_second_stage.away_in_london,
            ],
            default=entitled_second_stage.away_outside_london,
        )

        minimum = p.full_time.minimum
        minimum_amount = select(
            [living_with_parents, away_in_london],
            [minimum.living_with_parents, minimum.away_in_london],
            default=minimum.away_outside_london,
        )

        one_stage_reduction = _complete_loan_taper_steps(
            income, threshold, one_stage_taper
        )

        higher_threshold = p.household_income.higher_threshold
        two_stage_reduction = _complete_loan_taper_steps(
            min_(income, higher_threshold), threshold, first_stage_taper
        ) + _complete_loan_taper_steps(income, higher_threshold, second_stage_taper)

        standard_amount = max_(
            minimum_amount,
            where(
                benefits_schedule,
                benefit_maximum_amount - two_stage_reduction,
                standard_maximum_amount - one_stage_reduction,
            ),
        )

        over_60 = p.over_60
        over_60_reduction = _complete_loan_taper_steps(
            income, threshold, over_60.reduction_per_pound
        )
        tapered_amount = over_60.max_amount - over_60_reduction
        over_60_amount = where(
            tapered_amount >= over_60.minimum_amount, tapered_amount, 0
        )

        amount = where(age >= 60, over_60_amount, standard_amount)
        return eligible * np.round(amount, 0)
