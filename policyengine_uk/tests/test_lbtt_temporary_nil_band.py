"""The temporary Scottish nil rate band runs to the end of 31 March 2021.

SSI 2020/215 article 2(1): the changed bands apply "until the end of the day
of 31 March 2021", so the 2% band returns on 1 April 2021.
"""

from pathlib import Path

import numpy as np
import pytest
from policyengine_core.parameters import load_parameter_file

# The files themselves: the tax-benefit system reads them by tax year.
FOLDER = Path(__file__).parents[1] / "parameters/gov/revenue_scotland/lbtt/residential"


@pytest.mark.parametrize(
    "scale, day, expected",
    [
        # £200,000: 2% of £55,000, or of £25,000 for a first-time buyer.
        ("rate", "2020-07-14", 1_100),
        ("rate", "2020-07-15", 0),
        ("rate", "2021-03-31", 0),
        ("rate", "2021-04-01", 1_100),
        ("first_time_buyer_rate", "2021-03-31", 0),
        ("first_time_buyer_rate", "2021-04-01", 500),
    ],
)
def test_tax_on_a_200000_home(scale, day, expected):
    rates = load_parameter_file(FOLDER / f"{scale}.yaml", name=scale)
    assert rates(day).calc(np.array([200_000]))[0] == pytest.approx(expected)
