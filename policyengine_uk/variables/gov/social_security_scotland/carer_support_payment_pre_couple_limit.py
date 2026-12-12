import math
from fractions import Fraction

from policyengine_uk.model_api import *
from policyengine_uk.utils.pence import stored_pence


def _meets_earnings_limit(annual_pence, limit, quantum):
    if not math.isfinite(quantum):
        return np.zeros_like(annual_pence, dtype=bool)
    if not math.isfinite(limit):
        return annual_pence <= limit

    # Use the exact decimal policy scalars to find the annual grid boundary.
    # A positive step floors earnings to the grid. A negative step rounds
    # up to the same grid, and a zero step leaves earnings unrounded.
    limit_pence = Fraction(str(limit)) * (100 * WEEKS_IN_YEAR)
    step_pence = Fraction(str(quantum)) * (100 * WEEKS_IN_YEAR)
    cutoff = limit_pence
    if step_pence:
        grid_pence = abs(step_pence)
        cutoff = (limit_pence // grid_pence) * grid_pence
        if step_pence > 0:
            cutoff += grid_pence

    # Compare to the largest included float64 value. The next grid point
    # is excluded for a positive step. The other cutoffs are inclusive.
    try:
        boundary = float(cutoff)
    except OverflowError:
        boundary = math.inf if cutoff > 0 else -math.inf
    if boundary > cutoff or (step_pence > 0 and boundary == cutoff):
        boundary = math.nextafter(boundary, -math.inf)
    return annual_pence <= boundary


class carer_support_payment_pre_couple_limit(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment before the couple and overlap restrictions"
    documentation = (
        "The existing age, caring, earnings and take-up calculation before "
        "the same-person couple restriction and overlapping-benefit adjustment. "
        "This candidate amount is not final entitlement or payment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/part/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/2/paragraph/4",
    )

    def formula(person, period, parameters):
        in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
        csp_in_effect = period.start.year >= 2025
        if not csp_in_effect:
            return person.empty_array()
        csp = parameters(period).gov.social_security_scotland.carer_support_payment
        meets_age_condition = person("age", period) >= csp.min_age
        weekly_care_hours = person("care_hours", period)
        # Reg 5(1): only care of a person to whom a qualifying disability
        # benefit is normally payable counts, which the model takes to hold
        # unless the input says otherwise.
        meets_hours = (weekly_care_hours >= csp.min_hours) & person(
            "cares_for_severely_disabled_person", period
        )
        receives_ca = person("carers_allowance_reported", period) > 0
        would_claim = person("would_claim_carers_allowance", period)
        earnings = person("carers_allowance_earnings", period)
        # Schedule 2 paragraph 4 disregards an adverse fraction of a penny.
        meets_earnings = _meets_earnings_limit(
            stored_pence(earnings),
            csp.earnings_limit,
            csp.earnings_rounding_precision,
        )
        eligible = (
            in_scotland
            & csp_in_effect
            & (meets_hours | receives_ca)
            & meets_earnings
            & meets_age_condition
            & would_claim
        )
        return eligible * csp.rate * WEEKS_IN_YEAR
