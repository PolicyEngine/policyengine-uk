from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import supplied_input


def input_periods(population, name):
    return population.get_holder(name).get_input_periods(
        population.simulation.branch_name
    )


def entered_choice(benunit, period):
    if period not in input_periods(benunit, "would_claim_uc"):
        return benunit.filled_array(False)
    choice = benunit("would_claim_uc", period)
    return choice & split_amount_rows(benunit, "would_claim_uc", period, choice)


def entered_payment(benunit, period):
    # A calculated UC award depends on the claim this answers, so read only
    # entered payments. Another household's entry must not work out this one's.
    payment = supplied_input(benunit, "universal_credit", period)
    return benunit.filled_array(False) if payment is None else payment > 0


def claim_ends_report(benunit, period):
    candidate = benunit("wtc_terminated_by_universal_credit_claim", period)
    evidence = entered_choice(benunit, period) | benunit(
        "claims_uc_at_legacy_closure", period
    )
    if period in input_periods(benunit, "claims_universal_credit"):
        evidence |= benunit("claims_universal_credit", period)
    return candidate & (evidence | entered_payment(benunit, period))


class wtc_report_closed(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Reported Working Tax Credit award ended by a Universal Credit claim"
    documentation = (
        "In 2023-24 and 2024-25, evidence of a UC claim is an entered "
        "affirmative choice or claim, an entered positive UC payment or "
        "a claim at legacy closure. A report carried "
        "forward across such a claim cannot establish a continuing award. "
        "A later positive report supplies fresh evidence of an award."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/8",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/6A",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/6",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/4A",
    )

    def formula(benunit, period, parameters):
        return benunit("wtc_terminated_by_universal_credit_claim", period)

    def formula_2023_01_01(benunit, period, parameters):
        name = "working_tax_credit_reported"
        reported = add(benunit, period, [name]) > 0
        closed = claim_ends_report(benunit, period)
        reports = input_periods(benunit.members, name)
        claims = set()
        for variable in (
            "would_claim_uc",
            "claims_universal_credit",
            "universal_credit",
        ):
            claims.update(input_periods(benunit, variable))
        for prior in sorted(claims, key=lambda p: p.start, reverse=True):
            if not 2022 <= prior.start.year < period.start.year:
                continue
            if not any(p.start <= prior.start for p in reports):
                continue
            for newer in reports:
                if prior.start < newer.start <= period.start:
                    reported &= add(benunit, newer, [name]) <= 0
            if reported.any():
                closed |= reported & claim_ends_report(benunit, prior)
        return closed

    def formula_2025_01_01(benunit, period, parameters):
        return benunit("wtc_terminated_by_universal_credit_claim", period)
