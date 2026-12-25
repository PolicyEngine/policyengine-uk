"""Disregarded residents don't count towards the council tax discount.

LGFA 1992 s.11 and Schedule 1, s.79 for Scotland, and the 2026 Regulations for
Wales from April 2026: one counted resident gives 25%, residents who are all
disregarded give 50%, and a dwelling with no resident follows its own rule.
"""

import random

import pytest

from policyengine_uk import Simulation

CATEGORY = "council_tax_liability_disregard_category"
OTHER = "has_other_council_tax_discount_disregard"
RATE = "council_tax_discount_rate"
REGIONS = ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
# The discount where nobody is resident, which Wales ended in April 2026.
# Scotland's is left out here: issue #3303 covers it.
NO_RESIDENT = {
    2015: {"SOUTH_EAST": 0.5, "WALES": 0.5},
    2025: {"SOUTH_EAST": 0.5, "WALES": 0.5},
    2026: {"SOUTH_EAST": 0.5, "WALES": 0},
}
# Each kind of person: inputs, whether resident (18 or over), whether counted.
KINDS = {
    "adult": ({"age": 40}, True, True),
    "aged 18": ({"age": 18, "current_education": "TERTIARY"}, True, True),
    "aged 17": ({"age": 17}, False, False),
    "17-year-old student": ({"age": 17, CATEGORY: "STUDENTS_ETC"}, False, False),
    "student": ({"age": 20, CATEGORY: "STUDENTS_ETC"}, True, False),
    "impaired": ({"age": 70, CATEGORY: "SEVERELY_MENTALLY_IMPAIRED"}, True, False),
    "verified ordinary": ({"age": 30, CATEGORY: "NOT_DISREGARDED"}, True, True),
    "unverified student": (
        {"age": 20, "current_education": "TERTIARY"},
        True,
        True,
    ),
    "carer": ({"age": 50, OTHER: True}, True, False),
}


def simulate(homes, year, reform=None):
    """One simulation of many homes, each person in their own benefit unit."""
    people, benunits, households = {}, {}, {}
    for h, (region, kinds) in enumerate(homes):
        members = []
        for m, kind in enumerate(kinds):
            name = f"p{h}_{m}"
            members.append(name)
            people[name] = {k: {year: v} for k, v in KINDS[kind][0].items()}
            benunits[f"b{h}_{m}"] = {"members": [name]}
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def expected(region, kinds, year):
    if region == "NORTHERN_IRELAND":
        return 0
    residents = sum(KINDS[kind][1] for kind in kinds)
    counted = sum(KINDS[kind][2] for kind in kinds)
    if residents == 0:
        return NO_RESIDENT[year].get(region)
    return {0: 0.5, 1: 0.25}.get(counted, 0)


@pytest.mark.parametrize("year", [2015, 2025, 2026])
def test_drawn_homes_get_the_discount_for_their_counted_residents(year):
    draw = random.Random(year)
    homes = [
        (draw.choice(REGIONS), draw.choices(list(KINDS), k=draw.randint(1, 4)))
        for _ in range(300)
    ]
    rates = simulate(homes, year).calculate(RATE, year)
    for (region, kinds), rate in zip(homes, rates):
        due = expected(region, kinds, year)
        if due is not None:
            assert rate == due, (region, kinds)


def test_order_and_neighbours_do_not_change_the_discount():
    homes = [
        ("SOUTH_EAST", ["adult", "student"]),
        ("SOUTH_EAST", ["student", "adult"]),
        ("SOUTH_EAST", ["adult", "adult"]),
    ]
    together = list(simulate(homes, 2026).calculate(RATE, 2026))
    assert together == [0.25, 0.25, 0]
    alone = [simulate([home], 2026).calculate(RATE, 2026)[0] for home in homes]
    assert alone == together


def test_reforms_move_the_all_disregarded_discount():
    root = "gov.local_authorities.council_tax.discounts."
    homes = [("SCOTLAND", ["student", "student"]), ("SOUTH_EAST", ["student"])]
    for reform, rates in [
        ({root + "appropriate_percentage.scotland": {"2026": 0.4}}, [0.8, 0.5]),
        ({root + "all_disregarded_multiple": {"2026": 3}}, [0.75, 0.75]),
    ]:
        result = simulate(homes, 2026, reform).calculate(RATE, 2026)
        assert list(result) == pytest.approx(rates)


@pytest.mark.parametrize("year", [2015, 2025, 2026])
@pytest.mark.parametrize("region", ["SOUTH_EAST", "WALES", "SCOTLAND"])
def test_child_benefit_disregard_needs_another_persons_entitlement(region, year):
    """Schedule 1 para 3 and SSAA 1992 ss.13 and 13A.

    A claim is needed; an election not to be paid leaves the entitlement; and
    an 18-year-old at school with no one entitled in respect of them counts.
    """
    pupil = {"age": 18, "current_education": "UPPER_SECONDARY"}
    parent = {"age": 45, "employment_income": 200_000}
    cases = {
        "claims": ([parent, pupil], {}, 0.25),
        "claims, opted out": ([parent, pupil], {"child_benefit_opts_out": True}, 0.25),
        "no claim": ([parent, pupil], {"would_claim_child_benefit": False}, 0),
        "no parent": ([pupil], {}, 0.25),
        "two pupils": ([parent, pupil, pupil], {}, 0.25),
        "couple": ([parent, parent, pupil], {}, 0),
    }
    people, benunits, households = {}, {}, {}
    for name, (members, unit, _) in cases.items():
        ids = [f"{name} {i}" for i in range(len(members))]
        for person, inputs in zip(ids, members):
            people[person] = {k: {year: v} for k, v in inputs.items()}
        benunits[name] = {"members": ids} | {k: {year: v} for k, v in unit.items()}
        households[name] = {"members": ids, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    rates = Simulation(situation=situation).calculate(RATE, year)
    assert dict(zip(cases, rates)) == {name: case[2] for name, case in cases.items()}
