"""SSI 2019/324 regulations 4, 7, 10 and 12, April 2024 and April 2026."""

import numpy as np
import pytest

from policyengine_uk import Simulation


def awards(year, pair, same, third=None, reverse=False):
    # (age in October, birthday, last successful application)
    people, units, homes = {}, {}, {}

    def add(name, age, born=0, last=0, hours=16):
        people[name] = {
            "age": {year: age},
            "date_of_birth": {year: born},
            "young_carer_grant_last_application": {year: last},
            "care_hours": {year: hours},
        }

    partners = dict(zip(("a", "b"), pair))
    for name in reversed(partners) if reverse else partners:
        add(name, *partners[name])
        people[name]["is_claimant_or_partner"] = {year: True}
    units["pair"] = {
        "members": list(people),
        "partners_care_for_same_severely_disabled_person": {year: same},
    }
    if third:
        add("parent", 45, hours=0)
        add("child", *third)
        units["family"] = {"members": ["parent", "child"]}
    homes["home"] = {"members": list(people), "region": {year: "SCOTLAND"}}
    add("other", 17)
    units["single"] = {"members": ["other"]}
    homes["next"] = {"members": ["other"], "region": {year: "SCOTLAND"}}
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    paid = dict(zip(people, sim.calculate("young_carer_grant", year)))
    return [paid.get(name, 0) for name in ("a", "b", "child", "other")]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("born", [20101206, 20101006])
def test_both_partners_before_third_carer(born, reverse):
    # The first-application placeholder and a grant already won on 6 April.
    pair = [(19, 20070406, 20191021), (18, 20080406, 20260406)]
    paid = awards(2026, pair, False, (int(born == 20101006) + 15, born), reverse)
    np.testing.assert_allclose(paid, [405.10, 405.10, 0, 405.10], atol=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_shared_december_window(reverse):
    # The 2023 award precludes a second December 2023 award. On its
    # anniversary only the younger partner is still under 19.
    pair = [(18, 20051201, 20231201), (18, 20051220)]
    paid = awards(2024, pair, True, reverse=reverse)
    np.testing.assert_allclose(paid, [0, 383.75, 0, 383.75], atol=0.001)


def test_two_reported_histories_do_not_identify_previous_recipients():
    pair = [(20, 20060501, 20240501), (20, 20061001, 20251201)]
    np.testing.assert_allclose(
        awards(2026, pair, True), [405.10, 0, 0, 405.10], atol=0.001
    )


@pytest.mark.parametrize("last, expected", [(0, 0), (20250602, 405.10)])
def test_siblings_without_a_recipient_identifier(last, expected):
    names = ["parent", "a", "b"]
    people = {
        "parent": {"age": {2026: 45}},
        "a": {"age": {2026: 21}, "date_of_birth": {2026: 20050601}},
        "b": {
            "age": {2026: 19},
            "date_of_birth": {2026: 20061201},
            "young_carer_grant_last_application": {2026: last},
        },
    }
    for name in ("a", "b"):
        people[name]["care_hours"] = {2026: 16}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": names}},
            "households": {"home": {"members": names, "region": {2026: "SCOTLAND"}}},
        }
    )
    np.testing.assert_allclose(
        sim.calculate("young_carer_grant", 2026), [0, 0, expected], atol=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_shared_assumed_applications(reverse):
    # The elder takes June 2021, 2022 and 2023. The younger can first
    # apply in June 2024 and has a third grant in June 2026.
    pair = [(21, 20050601), (19, 20061201)]
    np.testing.assert_allclose(
        awards(2026, pair, True, reverse=reverse), [0, 405.10, 0, 405.10], atol=0.001
    )
    # Separate histories give the younger four grants by December 2025.
    np.testing.assert_allclose(
        awards(2026, pair, False, reverse=reverse), [0, 0, 0, 405.10], atol=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_earlier_success_for_third_carer(reverse):
    # A third carer could cover both recipients. The entered success on
    # 6 April precedes both partners' 7 April anniversaries.
    pair = [(19, 20070406, 20250407), (18, 20080406, 20250407)]
    paid = awards(2026, pair, False, (16, 20100406, 20260406), reverse)
    np.testing.assert_allclose(paid, [0, 0, 405.10, 405.10], atol=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "born, expected",
    [(20051219, 0), (20051220, 0), (20051221, 383.75)],
)
def test_shared_anniversary_against_upper_birthday(born, expected, reverse):
    # The wait ends on 20 December, but that day must precede birthday 19.
    pair = [(18, 20051201, 20231220), (18, born)]
    paid = awards(2024, pair, True, reverse=reverse)
    np.testing.assert_allclose(paid, [0, expected, 0, 383.75], atol=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_simultaneous_shared_claims_with_defaults(reverse):
    # Both turn 16 on 6 April. Zero last dates give no evidence of an award.
    pair = [(16, 20100406, 0), (16, 20100406, 0)]
    paid = awards(2026, pair, True, reverse=reverse)
    expected = [0, 405.10] if reverse else [405.10, 0]
    np.testing.assert_allclose(paid, [*expected, 0, 405.10], atol=0.001)
