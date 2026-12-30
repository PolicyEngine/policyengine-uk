"""ITEPA 2003 ss 681B-C. Only the recipient and their partner count."""

import pytest

from policyengine_uk import Simulation


def families(cases, joint=False):
    people, units, homes = {}, {}, {}
    for i, (adults, facts) in enumerate(cases):
        members = []
        for j, (age, pay, extra) in enumerate(adults):
            key = f"p{i}_{j}"
            members.append(key)
            people[key] = {
                "age": {2026: age},
                "employment_income": {2026: pay},
                **extra,
            }
        units[str(i)] = {"members": members, **facts}
        homes[str(i)] = {"members": members, "region": {2026: "LONDON"}}
    reform = {"gov.contrib.conservatives.cb_hitc_household": {"2026": True}}
    return Simulation(
        situation=dict(people=people, benunits=units, households=homes),
        reform=reform if joint else None,
    )


BABY = (1, 0, {})
SINGLE = {"relation_type": {2026: "SINGLE"}}


@pytest.mark.parametrize("facts", [{}, {"child_benefit": {2026: 4674.80}}])
def test_separate_awards(facts):
    # SI 2006/965 reg 2. Parents report (27.05 + 2 * 17.90) * 52,
    # daughter reports 27.05 * 52. Only her own £1,406 counts.
    cases, expected = [], []
    for pay, charge in [
        (59_999.99, 0),
        (60_000, 0),
        (60_000.01, 0),
        (79_999.99, 1391),
        (80_000, 1406),
        (80_000.01, 1406),
        (91_000, 1406),
    ]:
        daughter = (
            17,
            pay,
            {
                "child_benefit_reported": {2026: 1406.60},
                "current_education": {2026: "UPPER_SECONDARY"},
            },
        )
        parents = [
            (45, 25_000, {"child_benefit_reported": {2026: 3268.20}}),
            (43, 25_000, {}),
        ]
        children = [(8, 0, {}), (9, 0, {}), BABY]
        cases.append(([*parents, daughter, *children], facts))
        cases.append(([daughter, *parents, *children], facts))
        expected.extend([0, 0, charge, 0, 0, 0, charge, 0, 0, 0, 0, 0])
    assert families(cases).calculate("CB_HITC", 2026) == pytest.approx(
        expected, abs=0.01
    )


def test_single_and_inferred_partner():
    parent = (46, 20_000, {})
    adult = (21, 91_000, {"child_benefit_reported": {2026: 0}})
    cases = [
        ([parent, adult, BABY], SINGLE),
        ([adult, parent, BABY], SINGLE),
        ([parent, adult, BABY], {}),
        ([parent, adult, BABY], {"is_couple": {2026: False}}),
    ]
    assert families(cases).calculate("CB_HITC", 2026) == pytest.approx(
        [0] * 7 + [1406, 0, 0, 1406, 0], abs=0.01
    )


def test_single_pension():
    daughter = (29, 65_000, {"employee_pension_contributions": {2026: 60_000}})
    family = [(50, 20_000, {}), daughter, (5, 0, {})]
    sim = families([(family, SINGLE), (family, {})])
    # FA 2004 s193A. 20% of £7,570, less £351 saved only by a partner.
    assert sim.calculate("low_earners_pension_payment", 2026) == pytest.approx(
        [0, 1514, 0, 0, 1163, 0], abs=0.01
    )


def test_grandparent_report():
    cases = []
    for report in (1406.60, 0):
        members = [
            (68, 15_000, {"child_benefit_reported": {2026: report}}),
            (35, 20_000, {"is_parent": {2026: True}}),
            (36, 90_000, {}),
            BABY,
        ]
        cases.append((members, {"is_married": {2026: True}}))
    assert families(cases).calculate("CB_HITC", 2026) == pytest.approx(
        [0, 0, 0, 0, 0, 0, 1406, 0], abs=0.01
    )


def test_confirmed_pair():
    members = [
        (age, pay, {"is_claimant_or_partner": {2025: age > 40}})
        for age, pay in [(45, 30_000), (43, 20_000), (24, 91_000), (8, 0)]
    ]
    assert families([(members, {})]).calculate("CB_HITC", 2026) == pytest.approx(
        [0] * 4, abs=0.01
    )


def test_separate_payment_and_tie():
    cases = []
    for opt_out in (False, True):
        for defaults in (False, True):
            members = [
                (45, 70_000, 0),
                (43, 70_000, 3268.20),
                (17, 91_000, 1406.60),
                (8, 0, 0),
                (9, 0, 0),
                (1, 0, 0),
            ]
            family = [
                (
                    age,
                    pay,
                    {
                        "child_benefit_reported": {2026: amount},
                        "is_claimant_or_partner": {2026: not defaults and age >= 17},
                    },
                )
                for age, pay, amount in members
            ]
            family[2][2]["current_education"] = {2026: "UPPER_SECONDARY"}
            cases.append((family, {"child_benefit_opts_out": {2026: opt_out}}))
    sim = families(cases)
    # The recipient wins a tie. Only the daughter's charge reaches 100%,
    # so the parents keep their award even when opting out (s 681E).
    assert sim.calculate("child_benefit", 2026) == pytest.approx(
        [4674.80, 4674.80, 3268.20, 3268.20], abs=0.01
    )
    assert sim.calculate("CB_HITC", 2026) == pytest.approx(
        [0, 1634, 1406, 0, 0, 0] * 2 + [0, 1634, 0, 0, 0, 0] * 2, abs=0.01
    )
