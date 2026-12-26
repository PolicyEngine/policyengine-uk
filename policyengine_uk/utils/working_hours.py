"""Hours of work added over a couple."""

import numpy as np


def reaches_joint_hours(benunit, hours, limit):
    """Whether the members' hours a week add up to ``limit``.

    Stored 32-bit hours such as 16.3 and 7.7 add up to a little under 24, so
    round both to a ten-thousandth of an hour, well under a second.
    """
    return np.round(benunit.sum(hours), 4) >= np.round(limit, 4)
