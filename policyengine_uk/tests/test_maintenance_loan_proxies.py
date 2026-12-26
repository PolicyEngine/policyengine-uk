from copy import deepcopy

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation


def test_maintenance_loan_in_higher_education_uses_prior_year_current_education():
    sim = Simulation(
        situation={
            "people": {
                "student": {
                    "age": {2024: 18, 2025: 19},
                    "current_education": {2024: "TERTIARY"},
                }
            },
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2025: "ENGLAND"}}
            },
        }
    )

    result = sim.calculate("maintenance_loan_in_higher_education", 2025)

    assert bool(result[0]) is True


def test_maintenance_loan_in_higher_education_uses_current_year_in_he():
    sim = Simulation(
        situation={
            "people": {
                "student": {
                    "age": {2025: 19},
                    "in_HE": {2025: True},
                }
            },
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2025: "ENGLAND"}}
            },
        }
    )

    result = sim.calculate("maintenance_loan_in_higher_education", 2025)

    assert bool(result[0]) is True


def test_maintenance_loan_current_year_current_education_overrides_in_he():
    sim = Simulation(
        situation={
            "people": {
                "student": {
                    "age": {2025: 19},
                    "current_education": {2025: "POST_SECONDARY"},
                    "in_HE": {2025: True},
                }
            },
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2025: "ENGLAND"}}
            },
        }
    )

    result = sim.calculate("maintenance_loan_in_higher_education", 2025)

    assert bool(result[0]) is False


def test_maintenance_loan_in_higher_education_uses_prior_year_in_he():
    sim = Simulation(
        situation={
            "people": {
                "student": {
                    "age": {2024: 18, 2025: 19},
                    "in_HE": {2024: True},
                }
            },
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2025: "ENGLAND"}}
            },
        }
    )

    result = sim.calculate("maintenance_loan_in_higher_education", 2025)

    assert bool(result[0]) is True


def test_maintenance_loan_in_higher_education_handles_mixed_population_inputs():
    sim = Simulation(
        situation={
            "people": {
                "student_with_current_education": {
                    "age": {2025: 19},
                    "current_education": {2025: "TERTIARY"},
                },
                "student_with_in_he": {
                    "age": {2025: 19},
                    "in_HE": {2025: True},
                },
            },
            "benunits": {
                "benunit_1": {"members": ["student_with_current_education"]},
                "benunit_2": {"members": ["student_with_in_he"]},
            },
            "households": {
                "household": {
                    "members": [
                        "student_with_current_education",
                        "student_with_in_he",
                    ],
                    "country": {2025: "ENGLAND"},
                }
            },
        }
    )

    result = sim.calculate("maintenance_loan_in_higher_education", 2025)

    assert bool(result[0]) is True
    assert bool(result[1]) is True


# Explicit evidence means supplied inputs. These checks used to ask whether a
# value was stored, which is true once anything has calculated the variable,
# so the answer depended on what had been calculated first.

PARENTAL_HOUSEHOLD = {
    "people": {
        "parent": {
            "age": {2025: 52},
            "current_education": {2025: "NOT_IN_EDUCATION"},
            "adjusted_net_income": {2025: 30_000},
            "is_household_head": {2025: True},
        },
        "student": {
            "age": {2025: 20},
            "current_education": {2025: "TERTIARY"},
            "adjusted_net_income": {2025: 2_000},
            "is_household_head": {2025: False},
        },
    },
    "benunits": {
        "parent_benunit": {"members": ["parent"]},
        "student_benunit": {"members": ["student"]},
    },
    "households": {
        "household": {
            "members": ["parent", "student"],
            "country": {2025: "ENGLAND"},
            "region": {2025: "NORTH_WEST"},
        }
    },
}


@pytest.mark.parametrize(
    "first",
    [(), ("tenure_type",), ("benunit_is_renting",), ("housing_benefit",)],
)
def test_the_default_tenure_is_not_evidence_of_renting_in_any_order(first):
    # No tenure is entered, so the proxy must not read the default
    # (RENT_PRIVATELY) as renting, even after something has calculated it.
    sim = Simulation(situation=PARENTAL_HOUSEHOLD)
    for variable in first:
        sim.calculate(variable, 2025)
    assert list(sim.calculate("maintenance_loan_living_arrangement", 2025)) == [
        "AWAY_OUTSIDE_LONDON",
        "LIVING_WITH_PARENTS",
    ]
    assert list(sim.calculate("maintenance_loan_household_income", 2025)) == [
        30_000,
        32_000,
    ]


@pytest.mark.parametrize("supplied_year", [2024, 2022])
def test_an_entered_tenure_carries_forward_as_evidence(supplied_year):
    # A tenure supplied for any earlier year carries forward, not only last
    # year's.
    situation = deepcopy(PARENTAL_HOUSEHOLD)
    situation["households"]["household"]["tenure_type"] = {
        supplied_year: "RENT_PRIVATELY"
    }
    sim = Simulation(situation=situation)
    assert list(sim.calculate("maintenance_loan_living_arrangement", 2025)) == [
        "AWAY_OUTSIDE_LONDON",
        "AWAY_OUTSIDE_LONDON",
    ]


@pytest.mark.parametrize("first", [(), ("current_education",), ("child_benefit",)])
def test_age_based_enrolment_is_not_higher_education_evidence_in_any_order(first):
    # A 19-year-old with no education input is imputed TERTIARY by
    # current_education; that fallback is not evidence, whether or not it
    # has been calculated already.
    sim = Simulation(
        situation={
            "people": {"student": {"age": {2025: 19}}},
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2025: "ENGLAND"}}
            },
        }
    )
    for variable in first:
        sim.calculate(variable, 2025)
    assert bool(sim.calculate("maintenance_loan_in_higher_education", 2025)[0]) is False


@pytest.mark.parametrize("first", [(), (2025,), (2027, 2025)])
def test_prior_year_evidence_is_the_latest_entered_year(first):
    # current_education was entered for 2024 only. 2026's prior-year evidence
    # is that entry, whether or not 2025 has been calculated.
    sim = Simulation(
        situation={
            "people": {
                "student": {
                    "age": {2024: 18, 2025: 19, 2026: 20},
                    "current_education": {2024: "TERTIARY"},
                }
            },
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2026: "ENGLAND"}}
            },
        }
    )
    for year in first:
        sim.calculate("current_education", year)
        sim.calculate("maintenance_loan_in_higher_education", year)
    assert bool(sim.calculate("maintenance_loan_in_higher_education", 2026)[0]) is True


def test_current_year_in_he_outranks_an_earlier_enrolment():
    # The documented order: current-year in_HE comes before prior-year
    # current_education, including one carried forward from an earlier year.
    sim = Simulation(
        situation={
            "people": {
                "student": {
                    "age": {2024: 18, 2025: 19},
                    "current_education": {2024: "POST_SECONDARY"},
                    "in_HE": {2025: True},
                }
            },
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2025: "ENGLAND"}}
            },
        }
    )
    sim.calculate("current_education", 2025)
    assert bool(sim.calculate("maintenance_loan_in_higher_education", 2025)[0]) is True


SINGLE_PERSON = {
    "people": {"person": {"age": {2025: 30}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}


def without_education(situation):
    situation = deepcopy(situation)
    for person in situation["people"].values():
        person.pop("current_education", None)
    return situation


# Evidence supplied after the proxies were calculated: (situation, variable,
# year, value). The supplied value must reach the results as if it had been
# in the situation from the start.
LATE_EVIDENCE = {
    "in_HE on a branch": (SINGLE_PERSON, "in_HE", 2025, [True]),
    "an earlier enrolment": (
        without_education(PARENTAL_HOUSEHOLD),
        "current_education",
        2024,
        ["NOT_IN_EDUCATION", "TERTIARY"],
    ),
    "an earlier tenure": (PARENTAL_HOUSEHOLD, "tenure_type", 2024, ["RENT_PRIVATELY"]),
}


@pytest.mark.parametrize("case", list(LATE_EVIDENCE))
def test_evidence_supplied_after_a_calculation_matches_a_fresh_simulation(case):
    situation, variable, year, value = LATE_EVIDENCE[case]
    outputs = (
        "maintenance_loan_in_higher_education",
        "maintenance_loan_living_arrangement",
        "maintenance_loan_household_income",
    )
    if case == "in_HE on a branch":
        late = Simulation(situation=situation).get_branch("changed")
        fresh = Simulation(situation=situation).get_branch("changed")
        outputs = outputs[:1]
    else:
        late = Simulation(situation=situation)
        fresh = Simulation(situation=situation)
    before = [np.asarray(late.calculate(name, 2025)) for name in outputs]
    late.set_input(variable, year, value)
    fresh.set_input(variable, year, value)
    after = [np.asarray(late.calculate(name, 2025)) for name in outputs]
    expected = [np.asarray(fresh.calculate(name, 2025)) for name in outputs]
    for name, got, want in zip(outputs, after, expected):
        assert np.array_equal(got, want), name
    # The evidence changes something, so the test would see a stale result.
    assert any(not np.array_equal(b, a) for b, a in zip(before, after))


PROXY_OUTPUTS = (
    "maintenance_loan_in_higher_education",
    "maintenance_loan_living_arrangement",
    "maintenance_loan_household_income",
)
PRIOR_CALCULATIONS = (
    "current_education",
    "in_HE",
    "tenure_type",
    "benunit_is_renting",
    *PROXY_OUTPUTS,
)


PROXY_YEARS = range(2023, 2029)


def proxy_situation(student_inputs, tenure):
    """PARENTAL_HOUSEHOLD with every input other than the ones under test
    supplied for every year, and no education input for the parent, so the
    student's education years are only the ones drawn."""
    situation = deepcopy(PARENTAL_HOUSEHOLD)
    for person in situation["people"].values():
        person.pop("current_education")
        for name, values in person.items():
            person[name] = {year: values[2025] for year in PROXY_YEARS}
    situation["people"]["student"].update(student_inputs)
    household = situation["households"]["household"]
    for name in ("country", "region"):
        household[name] = {year: household[name][2025] for year in PROXY_YEARS}
    if tenure is not None:
        household["tenure_type"] = tenure
    return situation


@settings(
    max_examples=20,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    student_inputs=st.fixed_dictionaries(
        {},
        optional={
            "current_education": st.dictionaries(
                st.sampled_from(range(2024, 2027)),
                st.sampled_from(["TERTIARY", "POST_SECONDARY", "NOT_IN_EDUCATION"]),
                max_size=2,
            ),
            "in_HE": st.dictionaries(
                st.sampled_from(range(2024, 2027)), st.booleans(), max_size=2
            ),
        },
    ),
    tenure=st.one_of(
        st.none(),
        st.dictionaries(
            st.sampled_from(PROXY_YEARS),
            st.sampled_from(["RENT_PRIVATELY", "OWNED_OUTRIGHT"]),
            min_size=1,
            max_size=3,
        ),
    ),
    first=st.lists(
        st.tuples(
            st.sampled_from(PRIOR_CALCULATIONS), st.sampled_from(range(2024, 2028))
        ),
        max_size=5,
    ),
    target=st.sampled_from(range(2025, 2028)),
)
def test_proxy_outputs_do_not_depend_on_what_was_calculated_first(
    student_inputs, tenure, first, target
):
    situation = proxy_situation(student_inputs, tenure)
    fresh = Simulation(situation=situation)
    ordered = Simulation(situation=situation)
    for variable, year in first:
        ordered.calculate(variable, year)
    for variable in PROXY_OUTPUTS:
        assert np.array_equal(
            np.asarray(fresh.calculate(variable, target)),
            np.asarray(ordered.calculate(variable, target)),
        ), variable
    # Differential: the evidence order in the variable's documentation.
    assert list(fresh.calculate("maintenance_loan_in_higher_education", target)) == [
        False,
        expected_in_higher_education(student_inputs, target),
    ]


def expected_in_higher_education(inputs, year):
    """maintenance_loan_in_higher_education for the student, written out
    independently: supplied current-year non-default current_education, then
    supplied current-year in_HE, then the latest earlier supplied non-default
    current_education, then the latest earlier supplied in_HE."""
    education = inputs.get("current_education", {})
    in_he = inputs.get("in_HE", {})
    if education.get(year, "NOT_IN_EDUCATION") != "NOT_IN_EDUCATION":
        return education[year] == "TERTIARY"
    if in_he.get(year, False):
        return True
    earlier = [y for y in education if y < year]
    if earlier and education[max(earlier)] != "NOT_IN_EDUCATION":
        return education[max(earlier)] == "TERTIARY"
    earlier = [y for y in in_he if y < year]
    return bool(earlier) and in_he[max(earlier)]


def test_a_current_year_default_enrolment_falls_back_to_the_earlier_one():
    # NOT_IN_EDUCATION is the default, so a current-year one is not evidence
    # and the earlier TERTIARY is, as before this change.
    sim = Simulation(
        situation={
            "people": {
                "student": {
                    "age": {2024: 18, 2025: 19},
                    "current_education": {2024: "TERTIARY", 2025: "NOT_IN_EDUCATION"},
                }
            },
            "benunits": {"benunit": {"members": ["student"]}},
            "households": {
                "household": {"members": ["student"], "country": {2025: "ENGLAND"}}
            },
        }
    )
    assert bool(sim.calculate("maintenance_loan_in_higher_education", 2025)[0])


def test_a_tenure_supplied_for_the_year_itself_is_evidence():
    situation = deepcopy(PARENTAL_HOUSEHOLD)
    situation["households"]["household"]["tenure_type"] = {2025: "RENT_PRIVATELY"}
    sim = Simulation(situation=situation)
    assert list(sim.calculate("maintenance_loan_living_arrangement", 2025)) == [
        "AWAY_OUTSIDE_LONDON",
        "AWAY_OUTSIDE_LONDON",
    ]
