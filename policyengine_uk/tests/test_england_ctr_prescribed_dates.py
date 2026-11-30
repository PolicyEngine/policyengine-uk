from pathlib import Path

import pytest
from policyengine_core.parameters import ParameterNode

PENSIONERS = (
    Path(__file__).resolve().parents[1]
    / "parameters/gov/local_authorities/england/council_tax_reduction/pensioners"
)


@pytest.mark.parametrize(
    "date,single,couple,age_limit",
    [
        ("2013-04-01", 163.50, 244.95, 65),
        ("2014-03-31", 163.50, 244.95, 65),
        ("2014-04-01", 165.15, 247.20, 65),
        ("2015-04-01", 166.05, 248.28, 65),
        ("2018-12-05", 176.40, 263.80, 65),
        ("2018-12-06", 176.40, 263.80, 0),
        ("2022-03-31", 191.15, 286.05, 0),
        ("2022-04-01", 197.10, 294.90, 0),
    ],
)
def test_english_personal_allowance_raw_dates(date, single, couple, age_limit):
    allowances = ParameterNode("pensioners", directory_path=str(PENSIONERS))
    p = allowances(date).applicable_amount.personal_allowance
    assert (p.single, p.couple, p.under_65_age_limit) == (
        single,
        couple,
        age_limit,
    )
