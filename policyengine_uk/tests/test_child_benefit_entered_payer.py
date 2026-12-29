"""ITEPA 2003 ss. 681B-C. Amounts use one child's award, rounded down."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_child_benefit_charge_parents_only import simulate


@pytest.mark.parametrize(
    "year, award, pay, charge",
    [
        (2015, 1076.40, 55_000, 538),  # £20.70 × 52, then 50%.
        (2023, 1248, 60_000, 1248),  # £24 × 52, then 100%.
        (2026, 1406.60, 59_999, 0),
        (2026, 1406.60, 60_000, 0),
        (2026, 1406.60, 60_001, 0),  # No complete £200 yet.
        (2026, 1406.60, 79_999, 1391),  # 99% of £1,406.
        (2026, 1406.60, 80_000, 1406),
        (2026, 1406.60, 80_001, 1406),
    ],
)
def test_reporter_at_charge_limits(year, award, pay, charge):
    family = [
        dict(age=41, employment_income=30_000),
        dict(
            age=17,
            employment_income=pay,
            child_benefit_reported=award,
            current_education="NOT_IN_EDUCATION",
        ),
        dict(age=1),
    ]
    result, _ = simulate(year, [("LONDON", [family])], ["CB_HITC"])
    assert result["CB_HITC"] == pytest.approx([0, charge, 0], abs=0.01)


@pytest.mark.parametrize("age, report, charge", [(15, 1, 0), (16, 1, 1406), (17, 0, 0)])
def test_reporter_age_and_positive_amount(age, report, charge):
    people = {
        "adult": {"age": {2026: 45}},
        "earner": {
            "age": {2026: age},
            "employment_income": {2026: 90_000},
            "child_benefit_reported": {2026: report},
        },
        "baby": {"age": {2026: 1}},
    }
    # Fix payment to isolate liability from the September rule for a 16-year-old.
    unit = {"members": list(people), "child_benefit": {2026: 1406.60}}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": unit},
            "households": {"home": {"members": list(people)}},
        }
    )
    assert sim.calculate("CB_HITC", 2026) == pytest.approx([0, charge, 0], abs=0.01)


@pytest.mark.parametrize("years", [(2025,), (2026,), (2025, 2026)])
def test_only_this_familys_current_roles_override_report_and_couple(years):
    people = {}
    units = {}
    for name in ("entered", "omitted"):
        members = [name + suffix for suffix in ("a", "b", "c")]
        units[name] = {"members": members, "is_couple": {2026: True}}
        for key, age in zip(members, (41, 17, 1)):
            facts = {"age": {2026: age}}
            if age == 17:
                facts.update(
                    employment_income={2026: 91_000},
                    current_education={2026: "NOT_IN_EDUCATION"},
                    child_benefit_reported={2026: 1406.60},
                )
            if name == "entered":
                facts["is_claimant_or_partner"] = {y: age == 41 for y in years}
            people[key] = facts
    sim = Simulation(
        situation={
            "people": people,
            "benunits": units,
            "households": {"home": {"members": list(people)}},
        }
    )
    sim.calculate("is_claimant_or_partner", 2026)
    charge = 0 if 2026 in years else 1406
    assert sim.calculate("CB_HITC", 2026) == pytest.approx(
        [0, charge, 0, 0, 1406, 0], abs=0.01
    )


def test_equal_incomes_two_reports_and_lone_parent():
    elder = dict(age=41, employment_income=70_000)
    younger = dict(
        age=17,
        employment_income=70_000,
        child_benefit_reported=1406.60,
        current_education="NOT_IN_EDUCATION",
    )
    both = dict(elder, child_benefit_reported=1406.60)
    families = [[elder, younger], [both, younger], [both]]
    result, _ = simulate(
        2026, [("WALES", [[*adults, dict(age=1)]]) for adults in families], ["CB_HITC"]
    )
    # At 50% the sole reporter pays £703. With two reports the elder wins the tie.
    assert result["CB_HITC"] == pytest.approx([0, 703, 0, 703, 0, 0, 703, 0], abs=0.01)


@pytest.mark.parametrize("year", [2025, 2026])
def test_other_familys_roles_do_not_mark_this_family(year):
    people = {
        "other": {"age": {2026: 40}, "is_claimant_or_partner": {year: True}},
        "older": {"age": {2026: 46}, "employment_income": {2026: 30_000}},
        "younger": {"age": {2026: 21}, "employment_income": {2026: 91_000}},
        "child": {"age": {2026: 2}},
    }
    units = {
        "first": {"members": ["other"]},
        "second": {"members": ["older", "younger", "child"]},
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": units,
            "households": {"home": {"members": list(people)}},
        }
    )
    assert sim.calculate("CB_HITC", 2026) == pytest.approx([0, 0, 1406, 0], abs=0.01)


@pytest.mark.parametrize(
    "eldest, peer, couple, charge",
    [
        (55, 36, True, 1406),
        (54, 36, True, 0),
        (68, 36, False, 0),
        (68, 20, True, 1406),
        (68, 19, True, 0),
    ],
)
def test_entered_couple_with_one_marked_parent(eldest, peer, couple, charge):
    # The model presumes a generation gap at 20 years and a young child at 16.
    people = {
        "older": {"age": {2026: eldest}},
        "parent": {"age": {2026: 35}, "is_parent": {2026: True}},
        "peer": {"age": {2026: peer}, "employment_income": {2026: 90_000}},
        "baby": {"age": {2026: 1}},
    }
    unit = {"members": list(people), "is_couple": {2026: couple}}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": unit},
            "households": {"home": {"members": list(people)}},
        }
    )
    assert sim.calculate("CB_HITC", 2026) == pytest.approx([0, 0, charge, 0], abs=0.01)


@pytest.mark.parametrize("report_year, paid", [(2025, 1406.60), (2026, 0)])
def test_only_this_years_report_keeps_the_family_opted_out(report_year, paid):
    # Above £80,000 a full charge keeps an opt-out in force. Otherwise the
    # older adult has no income and payment resumes at £27.05 × 52.
    people = {
        "adult": {"age": {2026: 41}},
        "recipient": {
            "age": {2026: 17},
            "current_education": {2026: "NOT_IN_EDUCATION"},
            "employment_income": {2026: 91_000},
            "child_benefit_reported": {report_year: 1406.60},
        },
        "baby": {"age": {2026: 1}},
    }
    unit = {"members": list(people), "child_benefit_opts_out": {2026: True}}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": unit},
            "households": {"home": {"members": list(people)}},
        }
    )
    assert sim.calculate("child_benefit", 2026) == pytest.approx([paid], abs=0.01)


# At 19 it depends on when the course began, so only the entry settles it.
@pytest.mark.parametrize(
    "age, entered",
    [
        (16, True),
        (17, True),
        (18, True),
        (19, True),
        (16, False),
        (17, False),
        (18, False),
    ],
)
@pytest.mark.parametrize("partner", [True, False])
def test_a_student_beside_a_grandparent_is_not_the_parents_partner(
    age, entered, partner
):
    # ITEPA 2003 s. 681G: a child at school is nobody's partner, however near
    # in age to the marked parent, and doesn't hide the partner either.
    student = {
        "age": {2026: age},
        "employment_income": {2026: 91_000},
        "current_education": {2026: "UPPER_SECONDARY"},
    }
    people = {
        "older": {"age": {2026: 54}, "employment_income": {2026: 20_000}},
        "parent": {
            "age": {2026: 30},
            "is_parent": {2026: True},
            "employment_income": {2026: 25_000},
        },
        "student": student,
        "baby": {"age": {2026: 1}},
    }
    if partner:
        people["partner"] = {"age": {2026: 31}, "employment_income": {2026: 85_000}}
    if entered:
        for name, facts in people.items():
            facts["is_hbai_dependent_child"] = {2026: name in ("student", "baby")}
    unit = {
        "members": list(people),
        "is_couple": {2026: True},
        "child_benefit": {2026: 1406.60},
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": unit},
            "households": {"home": {"members": list(people)}},
        }
    )
    expected = [0, 0, 0, 0] + [1406] * partner
    assert sim.calculate("CB_HITC", 2026) == pytest.approx(expected, abs=0.01)
