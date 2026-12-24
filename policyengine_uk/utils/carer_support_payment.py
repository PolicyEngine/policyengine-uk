"""Entitlement to Carer Support Payment in one place, for all its readers."""

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR

from policyengine_uk.utils.carers_allowance_taper import calculated_by_model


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


def only_education_bars(person, period, parameters):
    """Whether the education bar (reg 13) is all that makes each person's
    carer_support_payment_pre_couple_limit nil. Nobody, where an input supplies
    that amount or a reform works it out: it then already says who has a
    candidate award, and the bar plays no part in it."""
    # That variable reads this module, so import it here.
    from policyengine_uk.variables.gov.social_security_scotland.carer_support_payment_pre_couple_limit import (
        carer_support_payment_pre_couple_limit,
    )

    _, barred = carer_support_payment_conditions(person, period, parameters)
    if calculated_by_model(person, period, carer_support_payment_pre_couple_limit):
        return barred
    return np.zeros_like(barred)
