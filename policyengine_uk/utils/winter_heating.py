"""Person-level rules shared by the Winter Fuel Payment and the Pension Age
Winter Heating Payment.

Both schemes entitle and pay a person, and set the amount from that person's
own circumstances:

- a person on a relevant benefit receives the full amount, the
  higher amount if they or their partner have reached 80 (SI 2000/729 reg
  2(1)(i) and 2(3); SI 2024/869 reg 3; SI 2025/969 reg 3(1), (3) and (4);
  SSI 2024/351 reg 10, as made and as substituted by SSI 2025/282);
- a couple on a relevant benefit receives one payment: the partner of the
  person paid is not entitled (SI 2000/729 reg 3(1)(a)(i); SI 2024/869 reg
  4(1)(a)(i); SI 2025/969 reg 4(2)(a); SSI 2024/351 reg 9(d));
- anyone else receives a shared amount when they live with another person
  entitled to a payment (SI 2000/729 reg 2(1)(ii) and 2(2)(b); SI 2025/969
  reg 3(2), (5) and (6); SSI 2024/351 reg 10(5) and (6) as substituted).

Who is "on" a relevant benefit differs between the instruments:

- SI 2000/729, SI 2025/969 and NISR 2025/142 ask whether the benefit "has
  been, or falls to be, paid to" the person. Income Support, income-based
  JSA, income-related ESA and Pension Credit are the claimant's awards,
  paid to one member of a couple (is_on_income_support and the other readers
  name that member). Universal Credit is awarded to a couple jointly (WRA
  2012 s.1(2)(b)) and paid into an account the joint claimants nominate
  (Universal Credit etc. (Claims and Payments) Regulations 2013 reg 47(4));
  reg 47(6) pays it wholly to one member only by special arrangement. So it
  falls to be paid to both members. Tax credits are relevant only under the
  2024 instruments below, so who they are paid to does not arise.
- SI 2024/869 reg 2(5), NISR 2024/160 reg 2(5) and SSI 2024/351 (reg 7(2) as
  made, reg 10(8) as substituted by SSI 2025/282, reg 2A from April 2026)
  treat a member of a couple as entitled when the other member is.

Each scheme's eligibility node says which applies (partner_receipt_counts).
Either way a couple on a relevant benefit receives one payment, to the member
the benefit is paid to, or to the other member when only the other has
reached pensionable age (SI 2000/729 reg 3(1)(a)(i); SI 2024/869 reg
4(1)(a)(i); SI 2025/969 reg 4(2)(a); SSI 2024/351 reg 9(d)).

Benefit units model couples and households model living together: everyone
in a household is taken to share it as their mutual home. Residential care,
long hospital stays and custody are not modelled.
"""

import datetime

import numpy as np
from policyengine_core.model_api import add, select, where

from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.stated_heads import stated_heads

# The reported award behind each relevant-benefit receipt variable: the
# member who reports it is the one the benefit is paid to.
REPORTED_AWARDS = {
    "is_on_pension_credit": ["pension_credit_reported"],
    "is_on_income_support": ["income_support_reported"],
    "is_on_income_based_jsa": ["jsa_income_reported"],
    "is_on_income_related_esa": ["esa_income_reported"],
    "is_on_universal_credit": ["universal_credit_reported"],
}
TAX_CREDIT_REPORTS = ["child_tax_credit_reported", "working_tax_credit_reported"]


def last_day_of_qualifying_week(year: int) -> int:
    """The Sunday that ends the week beginning on the third Monday in
    September, as a YYYYMMDD number (SI 2000/729 reg 1(2); SI 2024/869 reg
    1(4); SI 2025/969 reg 1(3); SSI 2024/351 reg 2)."""
    first = datetime.date(year, 9, 1)
    third_monday = 1 + (7 - first.weekday()) % 7 + 14
    return year * 10_000 + 900 + third_monday + 6


def attains_after_qualifying_week(person, period, attained_age):
    """Whether the person attains ``attained_age``, in years, after the
    qualifying week but by 6 October, when the model reads age.

    Both schemes ask whether an age is reached "in or before the qualifying
    week", so these people are too late for this winter's payment. Measured
    from the person's instant of birth, as state_pension_age is. A person
    entered with a whole age and no date of birth had their birthday six
    months before, so is never one of them.
    """
    year = period.start.year
    attained = birth_instant(person, period) + 12 * np.asarray(
        attained_age, dtype=np.float64
    )
    # An age is attained at the commencement of a day, so attaining it on the
    # week's last day is in time. Rounding to a thousandth of a month (under
    # an hour) removes float error.
    last_day = yyyymmdd_to_grid_months(last_day_of_qualifying_week(year))
    after_week = np.round(attained - last_day, 3) > 0
    by_october = np.round(grid_month(year, 10) - attained, 3) >= 0
    return after_week & by_october


def couple_receipt(person, period, receipt):
    """The receipt of the person's couple: for the claimant and the partner,
    whether either of them is on a relevant benefit; for anyone else, their
    own receipt."""
    claimant_or_partner = person("is_claimant_or_partner", period)
    couple = person.benunit.any(claimant_or_partner & receipt)
    return where(claimant_or_partner, couple, receipt)


def paid_relevant_benefit(person, period, eligibility):
    """Whether a relevant benefit for the scheme is paid to the person.

    ``eligibility`` is the scheme's eligibility parameter node: the benefits
    in ``relevant_benefits`` (read through the is_on_* variables, which name
    the member of a couple an award is paid to), and a tax credit award of at
    least ``minimum_tax_credit_award`` (infinite when tax credits do not
    count).
    """
    listed = add(person, period, eligibility.relevant_benefits) > 0
    award = person("tax_credit_award", period)
    tax_credits = (award > 0) & (award >= eligibility.minimum_tax_credit_award)
    return listed | tax_credits


def is_on_relevant_benefit(person, period, eligibility):
    """Whether the person is on a relevant benefit for the scheme: it is paid
    to them, or, where the scheme's ``partner_receipt_counts`` says a member
    of a couple is on one when the other member is, to the other member of
    their couple.
    """
    paid = paid_relevant_benefit(person, period, eligibility)
    return where(
        eligibility.partner_receipt_counts,
        couple_receipt(person, period, paid),
        paid,
    )


def reports_paid_relevant_benefit(person, period, eligibility):
    """Whether the person reports a relevant-benefit award that is paid to
    them. A report of an award that is not paid (one the benefit's own tests
    reduce to nothing, say) says nothing about who claims."""
    reports = False
    for variable in eligibility.relevant_benefits:
        reported = add(person, period, REPORTED_AWARDS[variable]) > 0
        reports = reports | (person(variable, period) & reported)
    award = person("tax_credit_award", period)
    tax_credits = (
        (award > 0)
        & (award >= eligibility.minimum_tax_credit_award)
        & (add(person, period, TAX_CREDIT_REPORTS) > 0)
    )
    return reports | tax_credits


def reached_higher_age(person, period, higher_age):
    """Whether the person reached the higher age by the end of the qualifying week."""
    return (person("age", period) >= higher_age) & ~attains_after_qualifying_week(
        person, period, higher_age
    )


def is_excluded_relevant_benefit_partner(
    person, period, qualifies, on_relevant_benefit, eligibility
):
    """Whether the person is the partner of the person paid for their couple.

    A couple on a relevant benefit receives one payment, made to the person
    the benefit is paid to (the claimant), or to their partner when only the
    partner qualifies; the partner of the person paid is not entitled. Under
    SI 2000/729 reg 3(1)(a)(i) and SI 2025/969 reg 4(2)(a) the partner is
    excluded when the person the benefit is paid to has reached pensionable
    age, so the couple's receipt decides this whichever instrument applies.

    The payment goes to the member a relevant benefit is paid to. Where it is
    paid to both (a joint award), or to neither of those who qualify, the
    model takes the claimant to be the member who reports the award paid to
    them; failing that, the benefit-unit head; failing that, the elder. Where
    both report it, the elder comes first, then the head. But where only one
    of two equally old partners reached the higher age by the end of the
    qualifying week, the first listed is paid. To name the one paid that
    week, enter the award for that partner only. A report of an
    award that is not paid does not count. The choice matters
    beyond the couple: whether someone else in the household lives with an
    entitled person aged 80 or over depends on whom the couple's payment is
    made to (SI 2000/729 reg 2(2)(b); SI 2025/969 reg 3(5) and (6); SSI
    2024/351 reg 10(6) as substituted by SSI 2025/282).
    """
    age = person("age", period)
    on_relevant_benefit = couple_receipt(person, period, on_relevant_benefit)
    couple_member = (
        qualifies & person("is_claimant_or_partner", period) & on_relevant_benefit
    )
    precedence = select(
        [
            reports_paid_relevant_benefit(person, period, eligibility),
            paid_relevant_benefit(person, period, eligibility),
            person("is_benunit_head", period),
        ],
        [0, 1, 2],
        default=3,
    )
    # Whoever is paid, the couple gets the same. But where only one of them
    # reached the higher age in time, the choice moves someone else's shared
    # amount, and nothing entered says who was paid that week.
    reached = reached_higher_age(person, period, eligibility.higher_age_requirement)
    mixed = person.benunit.any(couple_member & reached) & person.benunit.any(
        couple_member & ~reached
    )
    payee = couple_member & (
        rank_members(
            person,
            period,
            couple_member,
            precedence,
            -age,
            where(mixed, np.arange(person.count), 0),
            *stated_heads(person, period),
        )
        == 0
    )
    return couple_member & ~payee


def winter_heating_payment_amount(
    person, period, eligible, on_relevant_benefit, amount, higher_age
):
    """The amount payable to each eligible person.

    A person has reached the higher age if they reach it in or before the
    qualifying week, the week beginning on the third Monday in September.
    ``amount`` is the scheme's amount parameter node, with ``lower`` and
    ``higher`` (full amounts under and over the higher age), ``lower_shared``,
    ``higher_shared_with_under_80`` and ``higher_shared_with_80_or_over``.
    A person living with another eligible person who has reached the higher
    age receives ``higher_shared_with_80_or_over`` even if they also live with
    one who has not (SI 2025/969 reg 3(5) is subject to reg 3(6)).
    """
    aged_80 = reached_higher_age(person, period, higher_age)
    claimant_or_partner = person("is_claimant_or_partner", period)
    couple_aged_80 = claimant_or_partner & person.benunit.any(
        claimant_or_partner & aged_80
    )
    relevant_benefit_amount = where(
        aged_80 | couple_aged_80, amount.higher, amount.lower
    )
    others = person.household.sum(eligible) - eligible
    others_aged_80 = person.household.sum(eligible & aged_80) - (eligible & aged_80)
    under_80_amount = where(others > 0, amount.lower_shared, amount.lower)
    aged_80_amount = select(
        [others_aged_80 > 0, others > 0],
        [amount.higher_shared_with_80_or_over, amount.higher_shared_with_under_80],
        default=amount.higher,
    )
    other_amount = where(aged_80, aged_80_amount, under_80_amount)
    return eligible * where(on_relevant_benefit, relevant_benefit_amount, other_amount)
