"""Which annual Universal Credit claims end a reported tax-credit award."""

import numpy as np

from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.dates import grid_month, yyyymmdd_to_grid_months
from policyengine_uk.utils.overlapping_benefits import in_northern_ireland
from policyengine_uk.utils.shared_calculations import shared_calculation
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import supplied_rows
from policyengine_uk.utils.working_hours import reaches_joint_hours


def input_periods(population, name):
    return population.get_holder(name).get_input_periods(
        population.simulation.branch_name
    )


def entered_above(population, name, period, threshold=0):
    # Never calculate UC here: the award itself depends on this claim.
    rows = supplied_rows(population, name, period)
    if not rows.any():
        return rows
    value = population.get_holder(name).get_array(
        period, population.simulation.branch_name
    )
    if name == "would_claim_uc":
        # The default for a row which omitted this choice is True.
        rows &= split_amount_rows(population, name, period, value)
    return rows & (np.asarray(value) > threshold)


def entered_during(population, name, period):
    """``entered_above``, also where a month of the year has the entry."""
    rows = entered_above(population, name, period)
    for month in input_periods(population, name):
        if month != period and month.start.year == period.start.year:
            rows = rows | entered_above(population, name, month)
    return rows


def reported_payment(benunit, period):
    if built_from_data(benunit.simulation):
        return benunit.filled_array(False)
    person = benunit.members
    paid = entered_above(person, "universal_credit_reported", period)
    if not paid.any():
        return benunit.filled_array(False)
    return benunit.any(paid & person("is_claimant_or_partner", period))


def migration_claim(benunit, period, *, historical=False):
    """A claim after a migration notice is a claim for Universal Credit
    (SI 2014/1230 regs 8 and 48)."""
    # An earlier claim entered for a month is asked about for that month.
    entered = entered_above if historical else entered_during
    # The first entry of uc_migration_claim's list, 0, is no qualifying claim.
    return entered(benunit, "uc_migration_claim", period) | entered(
        benunit, "uc_migration_from_tax_credits", period
    )


def recorded_claim(benunit, period, *, historical=False):
    paid = entered_above(benunit, "universal_credit", period) | reported_payment(
        benunit, period
    )
    # A historical year can be present because of another family's input.
    # Only a recorded closure is evidence then, not a simulated migration.
    closure = (
        entered_above(benunit, "claims_uc_at_legacy_closure", period)
        if historical
        else benunit("claims_uc_at_legacy_closure", period)
    )
    filed = (
        entered_above(benunit, "would_claim_uc", period)
        | entered_above(benunit, "claims_universal_credit", period)
        | migration_claim(benunit, period, historical=historical)
        | closure
    )
    return filed, paid


def works_enough_hours(benunit, period, parameters):
    """Whether the hours and ages alone meet SI 2002/2005 reg 4(1).

    Left out: a disabled worker or a partner with an exception who is known
    only by a benefit, because that benefit can depend on the claim for
    Universal Credit that this decides. The ordinary default stays for them."""
    p = parameters(period).gov.dwp.tax_credits.working_tax_credit
    person = benunit.members
    claimant = person("is_claimant_or_partner", period)
    hours = person("weekly_hours", period) * claimant
    age = person("age", period)
    disabled = claimant & person("is_disabled_for_benefits", period)
    lower = (hours >= p.min_hours.lower) & (age >= p.min_age)
    # Whether a young person counts can depend on benefits of their own, and
    # those on this claim. Age and education decide here.
    education = person("current_education", period)
    pupil = person(
        "meets_qualifying_young_person_age_condition_for_child_tax_credit", period
    ) & (education != education.possible_values.NOT_IN_EDUCATION)
    child = benunit.any(
        ~claimant
        & ~person("is_looked_after_child", period)
        & (person("is_child_for_child_tax_credit", period) | pupil)
    )
    joint = reaches_joint_hours(benunit, hours, p.min_hours.couple_with_children)
    enough_for_parents = (
        ~benunit("is_couple", period) | joint | benunit.any(disabled & ~lower)
    )
    without_child = benunit.any(
        (age >= p.min_age_without_children_or_disability)
        & (hours >= p.min_hours.default)
    )
    return benunit.any(lower & (disabled | (age >= p.min_hours.old_age))) | np.where(
        child, benunit.any(lower) & enough_for_parents, without_child
    )


def claims_uc(benunit, period, parameters):
    choice = benunit("would_claim_uc", period)
    if 2023 <= period.start.year <= 2024:
        person = benunit.members
        reported = benunit.sum(person("working_tax_credit_reported", period)) > 0
        filed, paid = recorded_claim(benunit, period)
        open_question = reported & choice & ~filed & ~paid
        if not open_question.any():
            return filed | paid | choice
        # An omitted answer is no claim only where there is an award to keep.
        # Otherwise the ordinary default applies.
        works = works_enough_hours(benunit, period, parameters)
        child = benunit.sum(person("child_tax_credit_reported", period)) > 0
        keeps = (
            works
            & ~earlier_claim_ended_report(
                benunit, period, "working_tax_credit_reported"
            )
        ) | (
            child
            & ~earlier_claim_ended_report(benunit, period, "child_tax_credit_reported")
        )
        return filed | paid | (choice & ~(reported & keeps))
    return (
        choice
        | benunit("claims_uc_at_legacy_closure", period)
        | reported_payment(benunit, period)
    )


def claim_ends_report(benunit, period, *, earlier=None, by_conditions=False):
    """``earlier`` is the year or month an earlier claim was entered for, and
    ``by_conditions`` whether it only ended the award of a family that met the
    basic conditions for Universal Credit."""
    filed, paid = recorded_claim(
        benunit, earlier or period, historical=earlier is not None
    )
    claim = filed | paid
    if not claim.any():
        return claim
    # SI 2014/1230 reg 8(2)(b) and SR 2016/226 reg 6(2)(b) cover
    # claims even when capital prevents entitlement to UC.
    ends = claim & benunit("wtc_terminated_by_universal_credit_claim", period)
    if not (ends & by_conditions).any():
        return ends
    # Among the basic conditions are being under the qualifying age and not
    # receiving education (Welfare Reform Act 2012 s 4(1)(b) and (d)). As in
    # is_uc_eligible one claimant must meet both. A payment shows that they did.
    person = benunit.members
    claimant = person("is_uc_single_or_joint_claimant", period)
    meets = (
        claimant
        & ~person("has_attained_state_pension_credit_qualifying_age", period)
        & person("meets_uc_education_condition", period)
    )
    met = paid | ~benunit.any(claimant) | benunit.any(meets)
    return ends & (met | ~by_conditions)


def historical_claim_ends_report(benunit, claimed, measured):
    """Fill missing ages only for the historical test, never on the caller.

    The nearest age or birth date entered for the claim year or later counts.
    Otherwise the nearest earlier one does. Either way the years between are
    counted. Where nothing was entered, the age is the input's default."""
    prior = claimed.this_year
    person = benunit.members
    ages = input_periods(person, "age")
    dates = input_periods(person, "date_of_birth")
    year = prior.start.year
    known = person.filled_array(False)
    age = person.get_holder("age").default_array().astype(float)
    birth = person.filled_array(0)
    entered = sorted(set(ages) | set(dates), key=lambda p: p.start)
    later = [when for when in entered if when.start >= prior.start]
    earlier = [when for when in entered if when.start < prior.start]
    for when in later + earlier[::-1]:
        if when in dates:
            given = entered_above(person, "date_of_birth", when) & ~known
            if given.any():
                birth[given] = person("date_of_birth", when)[given]
                months = grid_month(year, 10) - yyyymmdd_to_grid_months(birth[given])
                age[given] = np.floor(months / 12)
                known |= given
        if when in ages:
            values = person("age", when)
            given = supplied_rows(person, "age", when) & ~known
            given &= split_amount_rows(person, "age", when, values)
            age[given] = values[given] - (when.start.year - year)
            known |= given
        if known.all():
            break

    # Reuse the ordinary role, qualifying-age and rollout rules. A previous
    # calculation may already have cached those rules at the default age.
    inputs = {"age": np.maximum(age, 0)}
    # Nobody was responsible for a child born after the claim's tax year.
    unborn = np.where(birth > 0, birth >= 10_000 * (year + 1) + 406, age < 0)
    # A child born after the claim cannot supply a birth date consistent
    # with a nonnegative age then, or be a claimant in that year.
    birth[age < 0] = 0
    if birth.any():
        inputs["date_of_birth"] = birth
    role, child = "is_claimant_or_partner", "is_child_for_universal_credit"
    # Any claim ended the award from 25 July 2022 (SI 2022/752 reg 5), and from
    # 1 August 2022 in Northern Ireland (SR 2022/194 reg 5). An entry for a month
    # is stored as the year that starts then. One for the whole of 2022, or for
    # July in Great Britain, counts as made after the change. The country may be
    # entered for the measured year only.
    in_ni = benunit.any(in_northern_ireland(person, measured))
    start = claimed.start
    by_conditions = (start < (2022, 7, 1)) | (in_ni & (start < (2022, 8, 1)))
    by_conditions &= start != (2022, 1, 1)
    claim = dict(earlier=claimed, by_conditions=by_conditions)
    current = person(role, measured) & known & (age >= 16)
    # A couple may have given their relationship only for the measured year.
    # Never displace roles explicitly given for the claim year.
    with shared_calculation(benunit.simulation, prior, inputs) as probe:
        family = probe.populations["benunit"]
        inferred = family.members(role, prior)
        use_current = (benunit.sum(current) > benunit.sum(inferred)) | benunit.any(
            supplied_rows(person, role, measured)
        )
        use_current &= ~benunit.any(supplied_rows(person, role, prior))
        if not (use_current.any() or unborn.any()):
            return claim_ends_report(family, prior, **claim)
        inputs[role] = np.where(benunit.project(use_current), current, inferred)
        inputs[child] = family.members(child, prior) & ~unborn
    with shared_calculation(benunit.simulation, prior, inputs) as probe:
        return claim_ends_report(probe.populations["benunit"], prior, **claim)


def earlier_claim_ended_report(benunit, period, name):
    person = benunit.members
    reports = input_periods(person, name)
    closed = benunit.filled_array(False)
    if not reports:
        return closed
    claims = set()
    for variable in (
        "would_claim_uc",
        "claims_universal_credit",
        "claims_uc_at_legacy_closure",
        "uc_migration_claim",
        "uc_migration_from_tax_credits",
        "universal_credit",
    ):
        claims.update(input_periods(benunit, variable))
    if not built_from_data(benunit.simulation):
        claims.update(input_periods(person, "universal_credit_reported"))
    # Walk backwards. A fresh report protects only that family's award of
    # that credit, and only from claims in strictly earlier years.
    active = benunit.sum(person(name, period)) > 0
    for prior in sorted(claims, key=lambda p: p.start, reverse=True):
        if prior.start >= period.start or not any(
            p.start <= prior.start for p in reports
        ):
            continue
        for newer in reports:
            if prior.start < newer.start <= period.start:
                active &= ~benunit.any(entered_above(person, name, newer))
        if not active.any():
            break
        closed |= active & historical_claim_ends_report(benunit, prior, period)
        active &= ~closed
    return closed
