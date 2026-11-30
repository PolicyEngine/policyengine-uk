from policyengine_uk.system import system


def test_housing_cost_contribution_changes_after_the_end_of_2019_20():
    housing = system.parameters.baseline.gov.dwp.universal_credit.elements.housing
    amount = housing.non_dep_deduction.amount

    assert amount("2019-04-07") == 72.16
    assert amount("2019-04-08") == 73.89
    assert amount("2020-04-05") == 73.89
    assert amount("2020-04-06") == 75.15
