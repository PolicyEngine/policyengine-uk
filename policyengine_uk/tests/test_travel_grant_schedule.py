"""Education (Student Support) Regulations 2011, Schedule 4 paragraph 9."""

import numpy as np

from policyengine_uk import Simulation


def assessments(year, incomes, cost=3_000):
    people, units, homes = {}, {}, {}
    for i, income in enumerate(incomes):
        name = str(i)
        people[name] = {
            "age": {year: 21},
            "travel_grant_abroad_placement": {year: True},
            "travel_grant_clinical_placement": {year: False},
            "travel_grant_receives_means_tested_nhs_bursary": {year: False},
            "travel_grant_income_assessed_support": {year: False},
            "travel_grant_eligible_expenses": {year: cost},
            "travel_grant_household_income": {year: income},
            "maintenance_loan_household_income": {year: income},
        }
        # Two independent students sharing a home, then separate homes.
        units[name] = {"members": [name]}
        home = homes.setdefault(
            str(max(1, i)), {"members": [], "region": {year: "LONDON"}}
        )
        home["members"].append(name)
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )


def test_2016_travel_grant():
    # £10,204 contains 1,137 complete £8.97 steps. £2,697 - £1,137 = £1,560.
    for pair in ([50_000, 0], [0, 50_000]):
        limits = [39_795.99, 39_796, 39_796.01, 39_804.96, 39_804.97, 39_804.98]
        sim = assessments(2016, pair + limits)
        steps = np.array([1_137 if x else 0 for x in pair] + [0, 0, 0, 0, 1, 1])
        np.testing.assert_allclose(
            sim.calculate("travel_grant", 2016), 2_697 - steps, atol=0.01
        )
        np.testing.assert_allclose(
            sim.calculate("student_support_contribution", 2016), steps, atol=0.01
        )


def test_2017_income_boundaries():
    # SI 2017/114 Schedule 2 replaces £8.97 with £8.73.
    incomes = [39_795.99, 39_796, 39_796.01, 39_804.72, 39_804.73, 39_804.74]
    sim = assessments(2017, incomes + [50_000])
    steps = np.array([0, 0, 0, 0, 1, 1, 1_168])
    np.testing.assert_allclose(
        sim.calculate("travel_grant", 2017), 2_697 - steps, atol=0.01
    )
    np.testing.assert_allclose(
        sim.calculate("student_support_contribution", 2017), steps, atol=0.01
    )


def test_travel_grant_contribution_ceiling():
    # £39,796 + 6,210 × £8.73 = £94,009.30. The next step cannot
    # reduce the grant further. £8,000 - £303 - £6,210 = £1,487.
    incomes = [94_009.29, 94_009.30, 94_009.31, 94_018.03, 100_000]
    sim = assessments(2024, incomes, cost=8_000)
    awards = sim.calculate("travel_grant", 2024)
    np.testing.assert_allclose(awards[:4], [1_488, 1_487, 1_487, 1_487], atol=0.01)
    assert awards[4] == 1_487


def test_shared_ceiling_before_division():
    # Schedule 4 paragraphs 9(4) and 10. Each partner pays at most
    # £6,210 / 2 = £3,105. A separate student pays the full contribution.
    for pair in (["alex", "sam"], ["sam", "alex"]):
        people = {
            name: {
                "age": {2024: 30},
                "maintenance_loan_in_higher_education": {2024: True},
                "travel_grant_abroad_placement": {2024: True},
                "travel_grant_income_assessed_support": {2024: True},
                "travel_grant_eligible_expenses": {
                    2024: 7_000 if name == "sam" else 8_000
                },
                "travel_grant_household_income": {2024: 100_000},
            }
            for name in pair + ["jo"]
        }
        groups = {"couple": {"members": pair}, "single": {"members": ["jo"]}}
        sim = Simulation(
            situation={
                "people": people,
                "benunits": groups,
                "households": {
                    key: {**group, "region": {2024: "LONDON"}}
                    for key, group in groups.items()
                },
            }
        )
        expected = {"alex": 4_592, "sam": 3_592, "jo": 1_487}
        np.testing.assert_allclose(
            sim.calculate("travel_grant", 2024),
            [expected[name] for name in people],
            atol=0.01,
        )


def test_assessment_year_alone_does_not_establish_a_new_course():
    # A continuing course still uses £39,796 and £8.73.
    sim = assessments(2027, [50_000])
    np.testing.assert_allclose(sim.calculate("travel_grant", 2027), [1_529], atol=0.01)


def test_2015_step_and_ceiling():
    # £39,796 + 6,210 × £8.97 = £95,499.70. The next step is capped.
    incomes = [
        39_795.99,
        39_796,
        39_796.01,
        39_804.96,
        39_804.97,
        39_804.98,
        95_499.69,
        95_499.70,
        95_499.71,
        95_508.67,
    ]
    sim = assessments(2015, incomes, cost=8_000)
    steps = np.array([0, 0, 0, 0, 1, 1, 6_209, 6_210, 6_210, 6_210])
    np.testing.assert_array_equal(sim.calculate("travel_grant", 2015), 7_697 - steps)
    np.testing.assert_array_equal(
        sim.calculate("student_support_contribution", 2015), steps
    )
    # £3,000 - £303 - floor(£10,204 / £8.97).
    assert assessments(2015, [50_000]).calculate("travel_grant", 2015)[0] == 1_560
