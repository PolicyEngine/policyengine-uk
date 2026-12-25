"""Homes exempt from council tax because of who lives there (issue #3302).

England and Wales: SI 1992/558 article 3 Classes N, S, U and X, and regulation
29 of WSI 2026/8 for Wales from April 2026. Scotland: SI 1997/728 Schedule 1
paragraphs 10, 18 and 23.
"""

import random

import pytest

from policyengine_uk import Simulation

EXEMPT = "is_council_tax_exempt_dwelling"
NET = "simulated_council_tax_less_discounts"
CATEGORY = "council_tax_liability_disregard_category"
STUDENT = "is_relevant_person_for_council_tax_exemption"
REGIONS = ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
KINDS = {
    "adult": {"age": 40},
    "just 18": {"age": 18},
    "child": {"age": 17},
    "student": {"age": 20, STUDENT: True},
    "impaired": {"age": 60, CATEGORY: "SEVERELY_MENTALLY_IMPAIRED"},
    # An apprentice shares the students' disregard but not their exemption.
    "apprentice": {"age": 20, CATEGORY: "STUDENTS_ETC"},
}


def simulate(homes, year, reform=None):
    """Homes as (region, kinds). The first two people share a benefit unit."""
    people, benunits, households = {}, {}, {}
    for h, (region, kinds) in enumerate(homes):
        members = [f"p{h}_{m}" for m in range(len(kinds))]
        for name, kind in zip(members, kinds):
            people[name] = {k: {year: v} for k, v in KINDS[kind].items()}
        benunits[f"b{h}"] = {"members": members[:2]}
        if members[2:]:
            benunits[f"b{h}_second"] = {"members": members[2:]}
        households[f"h{h}"] = {
            "members": members,
            "region": {year: region},
            "council_tax_band_d_amount": {year: 1_800},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def exempt(region, kinds):
    kinds = set(kinds)
    if region == "NORTHERN_IRELAND":
        return False
    if region == "SCOTLAND":
        return kinds <= {"child", "student", "impaired"}
    return (
        kinds == {"child"}  # Class S
        or (kinds <= {"student", "child"})  # Class N: residents are 18 or over
        or (kinds <= {"student", "impaired"})  # Class U
    )


CASES = [
    (["child"], True, True),
    (["child", "child"], True, True),
    (["just 18"], False, False),
    (["child", "just 18"], False, False),
    (["student"], True, True),
    (["student", "student", "child"], True, True),
    (["student", "adult"], False, False),
    (["impaired"], True, True),
    (["impaired", "impaired"], True, True),
    (["impaired", "student"], True, True),
    (["impaired", "child"], False, True),
    (["impaired", "student", "child"], False, True),
    (["impaired", "adult"], False, False),
    (["apprentice"], False, False),
    (["apprentice", "student"], False, False),
    (["adult", "adult", "student", "child"], False, False),
]


@pytest.mark.parametrize("year", [2015, 2022, 2025, 2026, 2030])
def test_each_mix_of_people_in_each_nation(year):
    homes = [(region, kinds) for region in REGIONS for kinds, _, _ in CASES]
    simulation = simulate(homes, year)
    results = list(simulation.calculate(EXEMPT, year))
    england_and_wales = [case[1] for case in CASES]
    scotland = [case[2] for case in CASES]
    assert results == england_and_wales * 2 + scotland + [False] * len(CASES)
    # Nothing is charged on an exempt home, and only there or in Northern
    # Ireland; the gross amount stays.
    net = simulation.calculate(NET, year)
    for (region, _), is_exempt, tax in zip(homes, results, net):
        assert (tax == 0) == (is_exempt or region == "NORTHERN_IRELAND")


@pytest.mark.parametrize("year", [2016, 2026])
def test_drawn_homes(year):
    draw = random.Random(year)
    homes = [
        (draw.choice(REGIONS), draw.choices(list(KINDS), k=draw.randint(1, 5)))
        for _ in range(300)
    ]
    simulation = simulate(homes, year)
    results = simulation.calculate(EXEMPT, year)
    rates = simulation.calculate("council_tax_discount_rate", year)
    gross = simulation.calculate("simulated_council_tax", year)
    net = simulation.calculate(NET, year)
    for i, home in enumerate(homes):
        assert results[i] == exempt(*home), home
        due = 0 if exempt(*home) else gross[i] * (1 - rates[i])
        assert net[i] == pytest.approx(due, abs=0.01), home


def test_neighbours_and_order_do_not_matter():
    homes = [
        ("SCOTLAND", ["impaired", "child"]),
        ("SCOTLAND", ["child", "impaired"]),
        ("WALES", ["student", "adult"]),
    ]
    together = list(simulate(homes, 2026).calculate(EXEMPT, 2026))
    assert together == [True, True, False]
    assert together == [simulate([h], 2026).calculate(EXEMPT, 2026)[0] for h in homes]


def test_age_reforms_move_only_their_own_test():
    """Classes S and paragraph 18 state their own age, apart from "resident"."""
    root = "gov.local_authorities.council_tax."
    homes = [
        (region, kinds)
        for region in ("SOUTH_EAST", "SCOTLAND")
        for kinds in (["child"], ["just 18"], ["student", "child"], ["student"])
    ]
    for reform, england, scotland in [
        (
            {root + "discounts.resident_minimum_age": {"2026": 16}},
            [1, 0, 0, 1],
            [1, 0, 1, 1],
        ),
        (
            {root + "discounts.resident_minimum_age": {"2026": 21}},
            [1, 0, 0, 1],
            [1, 0, 1, 1],
        ),
        (
            {root + "exemptions.young_occupant_age_limit": {"2026": 19}},
            [1] * 4,
            [1] * 4,
        ),
    ]:
        results = simulate(homes, 2026, reform).calculate(EXEMPT, 2026)
        assert list(results) == england + scotland, reform


def test_years_before_the_scottish_order_still_calculate():
    simulation = simulate([(region, ["adult"]) for region in REGIONS], 1994)
    assert list(simulation.calculate(NET, 1994)) == [1_350, 1_350, 1_350, 0]


def test_welsh_bands_before_2005():
    """Section 5(1): 6:7:8:9:11:13:15:18 before band I came in."""
    homes = [("WALES", ["adult", "adult"])] * 3
    simulation = simulate(homes, 2004)
    simulation.set_input("council_tax_band", 2004, ["A", "D", "H"])
    net = simulation.calculate(NET, 2004)
    assert list(net) == pytest.approx([1_200, 1_800, 3_600], abs=0.01)


@pytest.mark.parametrize("year", [2015, 2025, 2026])
def test_a_student_living_with_others_also_counts_for_the_discount(year):
    """One counted adult gives 25%; a home where all are disregarded, 50%."""
    cases = {
        ("adult", "student"): 0.25,
        ("adult", "adult", "student"): 0,
        ("adult", "student", "impaired"): 0.25,
        ("apprentice", "student"): 0.5,
    }
    homes = [
        (region, list(kinds))
        for region in ("SOUTH_EAST", "WALES", "SCOTLAND")
        for kinds in cases
    ]
    simulation = simulate(homes, year)
    rates = simulation.calculate("council_tax_discount_rate", year)
    assert list(rates) == list(cases.values()) * 3
    assert not simulation.calculate(EXEMPT, year).any()
    net = simulation.calculate(NET, year)
    assert list(net) == pytest.approx([1_800 * (1 - r) for r in rates])
