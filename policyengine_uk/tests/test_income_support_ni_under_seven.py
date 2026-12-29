import pytest

from policyengine_uk import Simulation
from policyengine_uk.tax_benefit_system import statutory_parameters


def test_ni_commencement():
    # SR 2016/46 art 5(b) brings Article 64 into force on 16 January.
    parameters = statutory_parameters()
    for date, limit in [("2017-01-15", 7), ("2017-01-16", 5)]:
        eligibility = parameters(date).gov.dwp.income_support.eligibility
        assert eligibility.lone_parent_youngest_child_age_limit_ni == limit
        assert eligibility.lone_parent_youngest_child_age_limit == 5


@pytest.mark.parametrize(
    "year,region,expected",
    [
        (2015, "NORTHERN_IRELAND", [True, True, True, True, False, False]),
        (2017, "NORTHERN_IRELAND", [True, False, False, False, False, False]),
        # Preserve the inclusive GB comparison, including the default.
        (2015, "WALES", [True, True, False, False, False, False]),
        (2017, None, [True, True, False, False, False, False]),
    ],
)
def test_lone_parent_age_limits(year, region, expected):
    people, benunits, households = {}, {}, {}
    for i, age in enumerate([4.99, 5, 5.01, 6.99, 7, 7.01]):
        parent, child = f"parent{i}", f"child{i}"
        people[parent] = {
            "age": {year: 30},
            "income_support_reported": {year: 3801.20},
        }
        people[child] = {"age": {year: age}}
        benunits[f"family{i}"] = {"members": [parent, child]}
        home = {"members": [parent, child]}
        if region:
            home["region"] = {year: region}
        households[f"home{i}"] = home
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    assert simulation.calculate("income_support_eligible", year).tolist() == expected
