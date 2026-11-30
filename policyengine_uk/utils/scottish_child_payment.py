"""Calculate the Scottish Child Payment rate for a child's fiscal year."""

import numpy as np

from policyengine_uk.utils.excise import fiscal_year_segments


def scottish_child_payment_weekly_rate(person, period, parameters, under_one=None):
    """Weight each weekly rate by the time it applies at the child's annual age."""
    age = person("age", period)
    schedule = parameters.gov.social_security_scotland.scottish_child_payment
    segments = fiscal_year_segments(
        {name: schedule.children[name] for name in ("amount", "max_age")},
        period.start.year,
    )
    return sum(
        share
        * (age < rates.max_age)
        * (
            rates.amount
            if under_one is None
            else np.where(age < 1, under_one, rates.amount)
        )
        for rates, share in segments
    )
