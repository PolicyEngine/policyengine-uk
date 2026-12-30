import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    MaintenanceLoanLivingArrangement,
)


def complete_steps(income, threshold, step):
    """How many complete steps of income there are above a threshold. Rounding to
    six places first keeps an exact number of steps from falling a hair short."""
    excess = max_(0, whole_pence(income) - whole_pence(threshold))
    return np.floor(np.round(excess / (100 * step), 6))


class maintenance_loan(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan"
    documentation = (
        "Approximate full-time England maintenance loan for courses begun on or after 1 August 2016. "
        "Each model year holds the academic year that starts in it, from 2016/17. The loan falls by £1 for each "
        "complete step of household income over £25,000, to a smallest amount in pounds (Education (Student Support) "
        "Regulations 2011 regs 80A, 80B and 105). The higher special-support schedule (reg 80B) and the separate loan "
        "for students aged 60 or over, which is nil below £50 (reg 80C), are included. "
        "From 2026/27 a care leaver (maintenance_loan_care_leaver) gets the maximum whatever the income "
        "(regs 80A(5), 80B(7) and 80C(4)). "
        "Enter maintenance_loan_academic_year_before_august for starts before August. "
        "Final years of non-intensive courses have separate maxima, minima and special support steps. Students "
        "abroad are not told apart. Students of 2015/16 and those on courses begun before August 2016 had other rules, "
        "which the model does not hold: they are given these. "
        "It relies on proxy variables for eligibility, living arrangement, and assessed household income "
        "when those are not provided explicitly."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80A",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80B",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80C",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/105",
    )

    # The UK model's annual parameters are available from 2015.
    def formula_2015_01_01(person, period, parameters):
        age = person("age", period)
        eligible = person("maintenance_loan_eligible", period)

        income = person("maintenance_loan_household_income", period)
        living_arrangement = person("maintenance_loan_living_arrangement", period)
        benefits_schedule = person("maintenance_loan_entitled_to_benefits", period)

        care_leaver = person("maintenance_loan_care_leaver", period)
        early = person("maintenance_loan_academic_year_before_august", period)
        # No 2016-cohort schedule exists for an earlier start.
        final_year = person("maintenance_loan_final_year", period) & (
            period.start.year - early.astype(int) >= 2016
        )

        facts = (
            age,
            income,
            living_arrangement,
            benefits_schedule,
            care_leaver,
            final_year,
        )
        current = LoanSchedule.amount(
            parameters(period).gov.dfe.maintenance_loans, *facts
        )
        if np.any(early) and period.start.year > 2016:
            previous = LoanSchedule.amount(
                parameters(period.last_year).gov.dfe.maintenance_loans, *facts
            )
            current = where(early, previous, current)
        return eligible * np.round(current, 0)


class LoanSchedule:
    @staticmethod
    def amount(
        p, age, income, living_arrangement, benefits_schedule, care_leaver, final_year
    ):
        # Regs 80A(5), 80B(7) and 80C(4) take nothing off a care leaver's loan.
        exempt = care_leaver & p.care_leaver_income_ignored
        income = where(exempt, 0, income)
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

        # Reg 105(6A) and (6C) set the same smallest loan for both schedules.
        minimum = p.full_time.minimum
        minimum_amount = select(
            [living_with_parents, away_in_london],
            [minimum.living_with_parents, minimum.away_in_london],
            default=minimum.away_outside_london,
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

        final = p.full_time.final_year
        first_stage_taper = where(
            final_year,
            select(
                [living_with_parents, away_in_london],
                [
                    final.first_stage.living_with_parents,
                    final.first_stage.away_in_london,
                ],
                default=final.first_stage.away_outside_london,
            ),
            first_stage_taper,
        )
        # Regs 80A(2) and 80B(2) take off £1 for every complete step of income
        # above each threshold.
        higher_threshold = p.household_income.higher_threshold
        one_stage_reduction = complete_steps(income, threshold, one_stage_taper)
        two_stage_reduction = complete_steps(
            min_(income, higher_threshold), threshold, first_stage_taper
        ) + complete_steps(income, higher_threshold, second_stage_taper)

        standard_amount = max_(
            minimum_amount,
            where(
                benefits_schedule,
                benefit_maximum_amount - two_stage_reduction,
                standard_maximum_amount - one_stage_reduction,
            ),
        )

        # Regs 80A(3) and 80B(4) use lower maxima for non-intensive final years.
        final_amount = where(
            benefits_schedule,
            select(
                [living_with_parents, away_in_london],
                [
                    final.special_support.living_with_parents,
                    final.special_support.away_in_london,
                ],
                default=final.special_support.away_outside_london,
            ),
            select(
                [living_with_parents, away_in_london],
                [final.ordinary.living_with_parents, final.ordinary.away_in_london],
                default=final.ordinary.away_outside_london,
            ),
        )
        # Reg 105(6B) and (6D) set a separate final-year floor.
        final_minimum = select(
            [living_with_parents, away_in_london],
            [final.minimum.living_with_parents, final.minimum.away_in_london],
            default=final.minimum.away_outside_london,
        )
        standard_amount = where(
            final_year,
            max_(
                final_minimum,
                final_amount
                - where(benefits_schedule, two_stage_reduction, one_stage_reduction),
            ),
            standard_amount,
        )

        over_60 = p.over_60
        # Reg 80C(3) pays nothing where the reduction leaves less than £50.
        # There is no upper income figure.
        over_60_reduction = complete_steps(
            income, threshold, over_60.reduction_per_pound
        )
        over_60_loan = over_60.max_amount - over_60_reduction
        over_60_amount = where(over_60_loan < over_60.minimum_amount, 0, over_60_loan)

        return where(age >= 60, over_60_amount, standard_amount)
