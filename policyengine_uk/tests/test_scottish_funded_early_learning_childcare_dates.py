import pytest

from policyengine_uk.system import system


@pytest.mark.parametrize(
    ("date", "hours"),
    [("2014-08-01", 600), ("2021-07-31", 600), ("2021-08-01", 1140)],
)
def test_scottish_funded_hours_use_the_statutory_start_date(date, hours):
    assert (
        system.parameters(
            date
        ).gov.scottish_government.funded_early_learning_childcare.hours_per_year
        == hours
    )


def test_scottish_universal_age_applies_from_august_2014():
    age = system.parameters(
        "2014-08-01"
    ).gov.scottish_government.funded_early_learning_childcare.age
    assert age.min == 3


@pytest.mark.parametrize(("date", "maximum"), [("2023-07-31", 5), ("2023-08-01", 7)])
def test_scottish_annual_age_limit_changes_at_the_deferral_start(date, maximum):
    age = system.parameters(
        date
    ).gov.scottish_government.funded_early_learning_childcare.age
    assert age.max == maximum
