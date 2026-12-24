"""Hours of work added over a couple."""

import numpy as np


def joint_weekly_hours(benunit, hours):
    """The members' hours a week added up.

    Stored 32-bit hours such as 16.3 and 7.7 add up to a little under 24, so
    round to a ten-thousandth of an hour, well under a second.
    """
    return np.round(benunit.sum(hours), 4)
