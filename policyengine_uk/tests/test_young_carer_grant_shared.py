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


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year, age, first_time, partner, amount, paid_to_first",
    [
        # The partner has grants on 1 June 2020, 2021 and 2022. The first
        # applicant is free from 2 June and turns 19 on 1 July 2023.
        (2023, 19, 20040701, 20040601, 359.65, True),
        # The partner applied on 21 October 2019, 2020 and 2021, so the first
        # applicant is free from 22 October 2022, if still under 19.
        (2022, 18, 20031022, 20031020, 326.65, False),
        (2022, 18, 20031023, 20031020, 326.65, True),
        (2022, 18, 20031024, 20031020, 326.65, True),
    ],
)
def test_first_application_beside_a_partners_grants(
    year, age, first_time, partner, amount, paid_to_first, reverse
):
    pair = [(age, first_time, 20191021), (age, partner)]
    paid = awards(year, pair, True, reverse=reverse)
    expected = [amount * paid_to_first, 0, 0, amount]
    np.testing.assert_allclose(paid, expected, atol=0.001)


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
    [(20051219, 0), (20051220, 0), (20051221, 0.0000), (20051222, 383.7500)],
)
def test_shared_anniversary_against_upper_birthday(born, expected, reverse):
    # Reg 7(4) bars the other partner through 20 December. On 21 December
    # only someone born later is still under 19 and gets reg 12's £383.75.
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


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year, pair, amount, neighbour",
    [
        # After 20 December 2025 the other partner must wait until turning 20.
        (2026, [(19, 20061220), (19, 20061221)], 0.0000, 405.1000),
        # Reg 7(4) pushes the other partner's 5 April anniversary into
        # the next tax year. Both can apply on 6 April for one reg 12 grant.
        (2026, [(19, 20061101, 20250405), (19, 20061201)], 405.1000, 405.1000),
        (2024, [(19, 20050717), (18, 20051228, 20230405)], 383.7500, 383.7500),
    ],
)
def test_other_partners_wait(year, pair, amount, neighbour, reverse):
    paid = awards(year, pair, True, reverse=reverse)
    np.testing.assert_allclose(
        paid, [amount, 0.0000, 0.0000, neighbour], atol=0.001, rtol=0
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_months_left_out_beside_partners_who_enter_them(reverse):
    # Regs 7(4) and 10(3). Left out, the third carer applies in October, after
    # both partners. Written later, six months mean 6 April, before them.
    people = {
        name: {
            "age": {2026: age},
            "care_hours": {2026: 16},
            "is_claimant_or_partner": {2026: True},
            "young_carer_grant_last_application": {2026: 0},
            **entries,
        }
        for name, age, entries in [
            (
                "a",
                16,
                {
                    "date_of_birth": {2026: 20100601},
                    "months_since_last_birthday": {2026: 4},
                },
            ),
            (
                "b",
                16,
                {
                    "date_of_birth": {2026: 20100701},
                    "months_since_last_birthday": {2026: 3},
                },
            ),
            ("c", 17, {}),
        ]
    }
    order = ["c", "b", "a"] if reverse else ["a", "b", "c"]
    people = {name: people[name] for name in order}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "pair": {
                    "members": [name for name in order if name != "c"],
                    "partners_care_for_same_severely_disabled_person": {2026: False},
                },
                "third": {"members": ["c"]},
            },
            "households": {"home": {"members": order, "region": {2026: "SCOTLAND"}}},
        }
    )
    paid = dict(zip(order, sim.calculate("young_carer_grant", 2026)))
    assert [paid[name] for name in "abc"] == pytest.approx(
        [405.1000, 405.1000, 0.0000], abs=0.001
    )
    months = {"a": 4, "b": 3, "c": 6}
    sim.set_input("months_since_last_birthday", 2026, [months[name] for name in order])
    paid = dict(zip(order, sim.calculate("young_carer_grant", 2026)))
    assert [paid[name] for name in "abc"] == pytest.approx(
        [0.0000, 0.0000, 405.1000], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_six_months_before_october(reverse):
    # Regs 7(4) and 10(3). The April carer comes before June and July,
    # while an omitted birthday places the carer after both partners.
    people, units, homes = {}, {}, {}
    for home in ("months", "date", "omitted"):
        a, b, c = [home + suffix for suffix in "abc"]
        pair = [b, a] if reverse else [a, b]
        for name in [*pair, c]:
            people[name] = {
                "age": {2026: 17 if name == c else 16},
                "care_hours": {2026: 16},
                "is_claimant_or_partner": {2026: True},
                "young_carer_grant_last_application": {2026: 0},
            }
        people[a]["date_of_birth"] = {2026: 20100601}
        people[b]["date_of_birth"] = {2026: 20100701}
        if home == "months":
            people[c]["months_since_last_birthday"] = {2026: 6}
        elif home == "date":
            people[c]["date_of_birth"] = {2026: 20090406}
        units[home] = {
            "members": pair,
            "partners_care_for_same_severely_disabled_person": {2026: False},
        }
        units[c] = {"members": [c]}
        homes[home] = {"members": [*pair, c], "region": {2026: "SCOTLAND"}}
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    np.testing.assert_allclose(
        sim.calculate("young_carer_grant", 2026),
        [0.0000, 0.0000, 405.1000] * 2 + [405.1000, 405.1000, 0.0000],
        atol=0.001,
        rtol=0,
    )
