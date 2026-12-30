"""Which annual Universal Credit claims end a reported tax-credit award."""

from policyengine_uk.utils.data_source import built_from_data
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
    return rows & (value > threshold)


def reported_payment(benunit, period):
    if built_from_data(benunit.simulation):
        return benunit.filled_array(False)
    person = benunit.members
    paid = entered_above(person, "universal_credit_reported", period)
    if not paid.any():
        return benunit.filled_array(False)
    return benunit.any(paid & person("is_claimant_or_partner", period))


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
        | closure
    )
    return filed, paid


def claims_uc(benunit, period):
    choice = benunit("would_claim_uc", period)
    if 2023 <= period.start.year <= 2024:
        reported = benunit.sum(benunit.members("working_tax_credit_reported", period))
        filed, paid = recorded_claim(benunit, period)
        return filed | paid | ((reported <= 0) & choice)
    return (
        choice
        | benunit("claims_uc_at_legacy_closure", period)
        | reported_payment(benunit, period)
    )


def claim_ends_report(benunit, period, parameters, *, historical=False):
    filed, paid = recorded_claim(benunit, period, historical=historical)
    if not filed.any():
        return paid
    filed &= benunit("wtc_terminated_by_universal_credit_claim", period)
    # Before the 2022 changes, use only capital entered for the claim year.
    # A payment is itself evidence that the financial test was satisfied.
    if period.start.year < 2022 and filed.any():
        remaining = filed.copy()
        for name in (
            "uc_assessable_capital",
            "uc_reported_capital",
            "benunit_reported_capital",
        ):
            if period not in input_periods(benunit, name):
                continue
            limit = parameters(period).gov.dwp.universal_credit.means_test.capital.limit
            filed &= ~(remaining & entered_above(benunit, name, period, limit))
            # An explicit zero also supersedes less complete reports.
            remaining &= ~entered_above(benunit, name, period, -1)
    return paid | filed


def earlier_claim_ended_report(benunit, period, parameters, name):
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
        closed |= active & claim_ends_report(
            benunit, prior, parameters, historical=True
        )
    return closed
