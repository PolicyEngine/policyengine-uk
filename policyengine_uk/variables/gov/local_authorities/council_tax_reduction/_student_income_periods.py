"""Council Tax Reduction where student income counts in part of the year.

The schemes work by the week, and a week's reduction can't go below nil.
Student income counts in some assessment periods of Universal Credit and not
in others, and it can end the award in some and not in others. So the year's
reduction is the average, over the twelve periods, of the reduction that each
period's own circumstances would give all year. Everything but the student
income is the same in every period.

Where the entries don't show what a period's reduction is, that period keeps
the reduction that the household would have with no student income.
"""

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    AWARD_TOTALS,
    STUDENT_INCOME,
    in_period,
    supplied,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
)

AMOUNTS = (
    "student_loan_counted_for_benefits",
    "student_grant_counted_for_benefits",
    "council_tax_reduction_student_grant",
    STUDENT_INCOME,
)
PERIODS = "uc_student_income_assessment_periods"
WEEKS = "council_tax_reduction_student_income_weeks"
LEAVES_OUT = "council_tax_reduction_leaves_out_student_income"
# A family takes Universal Credit or Tax-Free Childcare for the whole year.
AWARD = "council_tax_reduction_universal_credit_award"
CHOICE_FOR_THE_YEAR = "forgoes_universal_credit_for_tax_free_childcare"
# A total for the year does not say what each period had.
YEAR_TOTALS = [*AWARD_TOTALS, "universal_credit", "uc_unearned_income"]

# The attribute of a branch that works out one kind of period all year, and of
# every branch made from it, which copies its attributes.
ONE_PERIOD = "_one_assessment_period_all_year"


def average_over_periods(benunit, period, parameters, variable, area, year_reduction):
    """``variable``, a benefit unit's reduction, averaged over the periods in
    each home where student income of an applicant or partner counts in some of
    them only. ``area`` is the function in config.py for the homes whose scheme
    the variable follows. Every other home keeps ``year_reduction``."""
    if getattr(benunit.simulation, ONE_PERIOD, False):
        return year_reduction
    person = benunit.members
    amounts = {
        name: np.round(max_(0, person(name, period).astype(np.float64)), 2)
        for name in AMOUNTS
    }
    periods = np.clip(person(PERIODS, period), 0, MONTHS_IN_YEAR)
    country = person.household("country", period)
    student = (
        (sum(amounts.values()) > 0)
        & (periods > 0)
        & area(person.household("local_authority", period), country)
        & working_age_applicant_or_partner(person, period)
        & person.benunit("council_tax_reduction_claimant_benunit", period)
    )
    if not student.any():
        return year_reduction

    scotland = (
        is_scotland_scheme(country)
        & parameters(
            period
        ).gov.local_authorities.scotland.council_tax_reduction.working_age.in_effect
    )
    # The schemes other than Scotland's from April 2022 count student income in
    # their own weeks, which can be fewer than those of the periods.
    weeks = max_(0, person(WEEKS, period).astype(np.float64))
    own_weeks = ~scotland & (weeks > 0)

    def share_of_periods():
        share = weeks * MONTHS_IN_YEAR / WEEKS_IN_YEAR / max_(periods, 1)
        return where(own_weeks & (share < 0.9999), share, 1)

    def in_home(people):
        return benunit.any(person.household.any(student & people))

    def reduction_with(inputs):
        """The reduction, whether it leaves out student income of the home, and
        whether the family has an award of Universal Credit."""

        def read(people, period):
            setattr(people.simulation, ONE_PERIOD, True)
            families = people.simulation.populations["benunit"]
            return [families(name, period) for name in (variable, LEAVES_OUT, AWARD)]

        amount, leaves_out, award = person_variable_with_inputs(
            benunit.simulation, period, inputs, read
        )
        return amount.astype(np.float64), in_home(benunit.project(leaves_out)), award

    varies = in_home((periods < MONTHS_IN_YEAR) | (share_of_periods() < 1))
    leaves_out = in_home(benunit.project(benunit(LEAVES_OUT, period)))
    if not (varies | leaves_out).any():
        return year_reduction
    without, _, award = reduction_with(
        {name: where(student, 0, amount) for name, amount in amounts.items()}
    )
    if supplied(benunit, period, YEAR_TOTALS):
        return where(varies | leaves_out, without, year_reduction)

    choice = benunit(CHOICE_FOR_THE_YEAR, period)
    # With no award in any period the weeks alone count.
    periods = where(
        own_weeks & benunit.project(~award | choice), MONTHS_IN_YEAR, periods
    )
    share = share_of_periods()
    # The periods in which the same students' income counts are alike.
    alike = {}
    for number in range(MONTHS_IN_YEAR):
        counts = student & in_period(person, period, periods, number)
        counts = counts & benunit.project(varies)
        alike.setdefault(counts.tobytes(), [counts, 0])[1] += 1
    scale = MONTHS_IN_YEAR / max_(periods, 1)
    total = 0
    for counts, number in alike.values() if varies.any() else ():
        shares = np.unique([0, 1, *share[counts]])
        for low, high in zip(shares, shares[1:]):
            inputs = {
                # Scotland divides the year's amount by the periods.
                name: where(
                    student,
                    counts
                    * amount
                    * where(scotland | (name == STUDENT_INCOME), scale, 1),
                    amount,
                )
                for name, amount in amounts.items()
            }
            inputs[PERIODS] = where(student, MONTHS_IN_YEAR, person(PERIODS, period))
            # Over endless weeks a loan comes to nothing in any of them.
            inputs[WEEKS] = where(student & (share <= low), np.inf, weeks)
            inputs[CHOICE_FOR_THE_YEAR] = choice
            amount, unknown, _ = reduction_with(inputs)
            total += number * (high - low) * where(unknown, without, amount)
    return where(
        varies,
        total / MONTHS_IN_YEAR,
        where(leaves_out, without, year_reduction),
    )
