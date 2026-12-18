"""The annual investment allowance in a year when its limit changed.

A chargeable period that straddles 1 January 2016 or 1 January 2019 has the sum
of the two parts' limits, and a lower limit of its own for spend in one part:
spend from 1 January 2016 (Finance Act 2014 Schedule 2 paragraph 4(3)) and spend
before 1 January 2019 (Finance Act 2019 Schedule 13 paragraph 1(3)).
``firm_aia_transition_restricted_share`` gives that part's share of the spend.
"""

import numpy as np
from policyengine_core.model_api import max_, min_


def transition_restriction(firm, period, parameters) -> tuple:
    """The share of the firm's spend that the lower limit restricts, and the
    firm's part of that limit. Outside the two years it is no lower than the
    year's limit, so it restricts nothing."""
    p = parameters(
        period
    ).gov.hmrc.corporation_tax.capital_allowances.annual_investment_allowance
    share = np.clip(firm("firm_aia_transition_restricted_share", period), 0, 1)
    # The sublimit is infinite in other years. Taking the lower of it and the
    # limit keeps a firm with no share of the limit at 0.
    sublimit = min(p.transition_sublimit, p.limit) * firm("firm_aia_share", period)
    return share, sublimit


def allowance_on_spend(spend, spend_ahead, remaining, restriction):
    """The allowance on one kind of spend.

    ``spend_ahead`` is the spend that comes before it in the order the
    allowance is used, ``remaining`` what that spend left of the year's limit.
    Every kind has the same restricted share, and takes the allowance on its
    unrestricted part first.
    """
    share, sublimit = restriction
    room = max_(sublimit - share * spend_ahead, 0)
    unrelieved = max_(share * spend - room, 0)
    return min_(spend - unrelieved, remaining)
