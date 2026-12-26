"""Council Tax Reduction where student income counts in part of the year.

The schemes work by the week, and a week's reduction can't go below nil.
Student income counts in some assessment periods of Universal Credit and not
in others, and it can end the award in some and not in others. So the year's
reduction is the average, over the twelve periods, of the reduction that each
period's own circumstances would give all year. Everything but the student
income is the same in every period.
"""

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    AWARD_TOTALS,
    STUDENT_INCOME,
    supplied,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
)

LOAN = "student_loan_counted_for_benefits"
GRANT = "student_grant_counted_for_benefits"
PERIODS = "uc_student_income_assessment_periods"
# A family takes Universal Credit or Tax-Free Childcare for the whole year.
CHOICE_FOR_THE_YEAR = "forgoes_universal_credit_for_tax_free_childcare"


def average_over_periods(benunit, period, parameters, variable, area, year_reduction):
    """``variable``, a benefit unit's reduction, averaged over the periods in
    each home where an applicant or partner has student income in some of them
    only. ``area`` is the function in config.py for the homes whose scheme the
    variable follows. Every other home keeps ``year_reduction``, and so does
    everyone where a caller supplies the payment or award of Universal Credit:
    a total for the year does not say what each period had."""
    person = benunit.members
    loan, grant = (
        np.round(max_(0, person(name, period).astype(np.float64)), 2)
        for name in (LOAN, GRANT)
    )
    periods = np.clip(person(PERIODS, period), 0, MONTHS_IN_YEAR)
    country = person.household("country", period)
    student = (
        ((loan > 0) | (grant > 0))
        & (periods > 0)
        & area(person.household("local_authority", period), country)
        & working_age_applicant_or_partner(person, period)
        & person.benunit("council_tax_reduction_claimant_benunit", period)
    )
    part_year = person.household.any(student & (periods < MONTHS_IN_YEAR))
    if not part_year.any() or supplied(
        benunit, period, [*AWARD_TOTALS, "universal_credit"]
    ):
        return year_reduction

    # The schemes other than Scotland's from April 2022 take these costs off
    # the year's loan, or off the grant of a student with no loan, before they
    # spread the rest over the weeks of the course.
    p = parameters(period).gov.local_authorities
    disregards = p.council_tax_reduction.income_disregards.student_income
    costs = where(
        is_scotland_scheme(country)
        & p.scotland.council_tax_reduction.working_age.in_effect,
        0,
        disregards.travel_costs + disregards.books_and_equipment,
    )
    income = person(STUDENT_INCOME, period).astype(np.float64)

    def all_year(amount, counts, cost=0):
        """The amount that gives each of twelve periods what ``amount`` gives
        each of the student's own periods, or nil where it does not count."""
        rest = max_(0, amount - cost)
        whole = amount + rest * (MONTHS_IN_YEAR / max_(periods, 1) - 1)
        return where(student, where(counts, whole, 0), amount)

    # The shorter of two students' periods fall within the longer, so the
    # circumstances change only where a student's periods end.
    ends = sorted({0, MONTHS_IN_YEAR, *periods[student].astype(int).tolist()})
    total = 0
    for start, end in zip(ends, ends[1:]):
        counts = periods > start
        total += (end - start) * person_variable_with_inputs(
            benunit.simulation,
            period,
            {
                LOAN: all_year(loan, counts, costs),
                GRANT: all_year(grant, counts, where(loan > 0, 0, costs)),
                STUDENT_INCOME: all_year(income, counts),
                PERIODS: where(student, MONTHS_IN_YEAR, periods),
                CHOICE_FOR_THE_YEAR: benunit(CHOICE_FOR_THE_YEAR, period),
            },
            lambda people, period: people.simulation.populations["benunit"](
                variable, period
            ).astype(np.float64),
        )
    return where(benunit.any(part_year), total / MONTHS_IN_YEAR, year_reduction)
