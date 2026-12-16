"""The Universal Credit housing cost contribution changes on its legal dates.

The annual model samples one date a year, so YAML cases can't see whether a
rate starts on the right day.
"""

import pytest

from policyengine_uk.tax_benefit_system import statutory_parameters


@pytest.mark.parametrize(
    "instant, monthly_rate",
    [
        # SI 2015/457 arts 1(2)(l) and 24(3); left alone by the 2016 order.
        # The file holds no earlier rate, so the day before has none.
        ("2015-04-05", None),
        ("2015-04-06", 69.37),
        ("2016-04-11", 69.37),
        # SI 2017/260 arts 1(2)(o) and 28(3).
        ("2017-04-09", 69.37),
        ("2017-04-10", 70.06),
        # SI 2018/281 arts 1(2)(m) and 29(2).
        ("2018-04-08", 70.06),
        ("2018-04-09", 72.16),
    ],
)
def test_each_rate_starts_on_its_legal_date(instant, monthly_rate):
    housing = statutory_parameters().gov.dwp.universal_credit.elements.housing
    assert housing.non_dep_deduction.amount(instant) == monthly_rate
