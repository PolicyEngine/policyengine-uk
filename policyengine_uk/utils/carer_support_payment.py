"""Route carers using the Scottish rollout in the annual parameter snapshot."""

import numpy as np
from policyengine_core.enums import EnumArray


def _names(values):
    return values.decode_to_str() if isinstance(values, EnumArray) else values


def carer_support_payment_available(household, period, parameters):
    """Apply new-claim availability for the household's area."""
    rules = parameters(period).gov.social_security_scotland.carer_support_payment
    in_scotland = _names(household("country", period)) == "SCOTLAND"
    if rules.available_nationwide:
        return in_scotland
    if not rules.pilot_local_authorities:
        return np.zeros_like(in_scotland)
    council = _names(household("local_authority", period))
    return in_scotland & np.isin(council, list(rules.pilot_local_authorities))
