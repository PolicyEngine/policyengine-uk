"""Entitlement to Carer Support Payment in one place, for all its readers."""

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR

from policyengine_uk.utils.carers_allowance_taper import calculated_by_model
from policyengine_uk.utils.couple_carer_award import limit_carer_benefit_to_one_partner


def ceded_csp_to_partner(person, period, parameters):
    """Which carers lost the couple's elected award to their partner under reg 13?"""
    from policyengine_uk.variables.gov.social_security_scotland.carer_support_payment_pre_overlap import (
        carer_support_payment_pre_overlap,
    )

    if not person("is_barred_from_carer_support_payment_by_education", period).any():
        return np.zeros(person.count, dtype=bool)
    barred = award_barred_by_education(person, period, parameters)
    if not barred.any() or not calculated_by_model(
        person, period, carer_support_payment_pre_overlap
    ):
        return np.zeros(person.count, dtype=bool)

    # Restore the barred candidates for the election only. The actual
    # pre-overlap award already respects any supplied entitlement.
    candidate = person("carer_support_payment_pre_couple_limit", period)
    previous = limit_carer_benefit_to_one_partner(person, period, candidate + barred)
    partner = person("is_claimant_or_partner", period)
    recipient = partner & (person("carer_support_payment_pre_overlap", period) > 0)
    benunit = person.benunit
    return (
        partner
        & (barred > 0)
        & (previous > 0)
        & (benunit.sum(partner) == 2)
        & benunit("partners_care_for_same_severely_disabled_person", period)
        & benunit.any(recipient)
    )


def carer_support_payment_conditions(person, period, parameters):
    """Whether each person is entitled, and whether only education stops them.

    Two arrays. The first is entitlement under every condition the model has,
    before the limit to one partner and the overlap with other benefits. The
    second is true for someone who would be entitled but for regulation 13. They
    are never both true. Someone refused for another reason as well, such as
    earnings over the limit, is in neither.
    """
    if period.start.year < 2025:
        nobody = np.zeros(person.count, dtype=bool)
        return nobody, nobody
    csp = parameters(period).gov.social_security_scotland.carer_support_payment
    in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
    age = person("age", period)
    # Reg 5(1): only care of a person to whom a qualifying disability
    # benefit is normally payable counts, which the model takes to hold
    # unless the input says otherwise.
    meets_hours = (person("care_hours", period) >= csp.min_hours) & person(
        "cares_for_severely_disabled_person", period
    )
    receives_ca = person("carers_allowance_reported", period) > 0
    earnings = person("carers_allowance_earnings", period)
    # Schedule 2 paragraph 4 disregards an adverse fraction of a penny.
    # The first excluded weekly amount is the limit plus one penny.
    # Compare annual amounts in the reader's dtype so the encoded exact
    # penny boundary is not admitted through scalar/array rounding.
    first_excluded_annual_earnings = np.asarray(
        (csp.earnings_limit + csp.earnings_rounding_precision) * WEEKS_IN_YEAR,
        dtype=earnings.dtype,
    )
    meets_other_conditions = (
        in_scotland
        & (meets_hours | receives_ca)
        & (earnings < first_excluded_annual_earnings)
        & (age >= csp.min_age)
        & person("would_claim_carers_allowance", period)
    )
    # Reg 13(1): a person under 20 in full-time education that is not
    # advanced, or in approved training, is not entitled, unless an
    # exception in reg 13(2) applies. The input says whether they are
    # barred; the bar ends at 20 whatever the input says.
    barred = person("is_barred_from_carer_support_payment_by_education", period) & (
        age < csp.education_bar_age_limit
    )
    return meets_other_conditions & ~barred, meets_other_conditions & barred


def award_barred_by_education(person, period, parameters):
    """The award for the year that the education bar (reg 13) alone keeps out of
    each person's carer_support_payment_pre_couple_limit. Nil for everybody
    where an input supplies that amount or a reform works it out: it then
    already says who has a candidate award, and the bar plays no part in it.
    In 32-bit numbers, as the model stores the candidate, so that the two are
    equal."""
    # That variable reads this module, so import it here.
    from policyengine_uk.variables.gov.social_security_scotland.carer_support_payment_pre_couple_limit import (
        carer_support_payment_pre_couple_limit,
    )

    if period.start.year < 2025 or not calculated_by_model(
        person, period, carer_support_payment_pre_couple_limit
    ):
        return person.empty_array()
    _, barred = carer_support_payment_conditions(person, period, parameters)
    rate = parameters(period).gov.social_security_scotland.carer_support_payment.rate
    return np.asarray(barred * rate * WEEKS_IN_YEAR, dtype=np.float32)
