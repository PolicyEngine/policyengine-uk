"""Which annual Universal Credit claims end a reported tax-credit award."""

import numpy as np

from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.dates import grid_month, yyyymmdd_to_grid_months
from policyengine_uk.utils.shared_calculations import shared_calculation
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import supplied_rows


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


def reported_payment(benunit, period):
    if built_from_data(benunit.simulation):
        return benunit.filled_array(False)
    person = benunit.members
    paid = entered_above(person, "universal_credit_reported", period)
    if not paid.any():
        return benunit.filled_array(False)
    return benunit.any(paid & person("is_claimant_or_partner", period))


def migration_claim(benunit, period):
    """A claim after a migration notice is a claim for Universal Credit
    (SI 2014/1230 regs 8 and 48)."""
    # The first entry of uc_migration_claim's list, 0, is no qualifying claim.
    return entered_above(benunit, "uc_migration_claim", period) | entered_above(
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
        | migration_claim(benunit, period)
        | closure
    )
    return filed, paid


def claims_uc(benunit, period, parameters):
    choice = benunit("would_claim_uc", period)
    if 2023 <= period.start.year <= 2024:
        person = benunit.members
        reported = benunit.sum(person("working_tax_credit_reported", period)) > 0
        # Without 16 hours of work there is no Working Tax Credit to keep
        # (SI 2002/2005 reg 4(1)), so the ordinary default applies.
        lower = parameters(
            period
        ).gov.dwp.tax_credits.working_tax_credit.min_hours.lower
        works = benunit.any(
            person("is_claimant_or_partner", period)
            & (person("weekly_hours", period) >= lower)
        )
        child = benunit.sum(person("child_tax_credit_reported", period)) > 0
        filed, paid = recorded_claim(benunit, period)
        return filed | paid | (~(reported & (works | child)) & choice)
    return (
        choice
        | benunit("claims_uc_at_legacy_closure", period)
        | reported_payment(benunit, period)
    )


def claim_ends_report(benunit, period, *, historical=False):
    filed, paid = recorded_claim(benunit, period, historical=historical)
    claim = filed | paid
    if not claim.any():
        return claim
    # SI 2014/1230 reg 8(2)(b) and SR 2016/226 reg 6(2)(b) cover
    # claims even when capital prevents entitlement to UC.
    return claim & benunit("wtc_terminated_by_universal_credit_claim", period)


def historical_claim_ends_report(benunit, prior, measured):
    """Fill missing ages only for the historical test, never on the caller.

    The nearest age or birth date entered for the claim year or later counts.
    Otherwise the nearest earlier one does, unchanged, as the engine carries it
    forward. Where nothing was entered, the age is the input's default."""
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
            age[given] = values[given] - max(when.start.year - year, 0)
            known |= given
        if known.all():
            break

    # Reuse the ordinary role, qualifying-age and rollout rules. A previous
    # calculation may already have cached those rules at the default age.
    inputs = {"age": np.maximum(age, 0)}
    # A child born after the claim cannot supply a birth date consistent
    # with a nonnegative age then, or be a claimant in that year.
    birth[age < 0] = 0
    if birth.any():
        inputs["date_of_birth"] = birth
    role = "is_claimant_or_partner"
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
        if not use_current.any():
            return claim_ends_report(family, prior, historical=True)
        inputs[role] = np.where(benunit.project(use_current), current, inferred)
    with shared_calculation(benunit.simulation, prior, inputs) as probe:
        return claim_ends_report(probe.populations["benunit"], prior, historical=True)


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
