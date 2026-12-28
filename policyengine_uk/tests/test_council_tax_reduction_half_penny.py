"""An award of Council Tax Reduction under a national scheme that comes to less
than half a penny a year is nothing, and one of half a penny or more stays.
The last two tests are of homes whose reductions add up to exactly the bill.

Two payments ask only whether a Scottish or Welsh home has a reduction: the
2022 Council Tax Rebate (£150) and the 2026 Household Energy Payment (£100). In
bands E to H, which these homes are in, that is the only way to get either one.

The homes are drawn so that the exact award, worked out here in fractions from
the amounts entered, is next to half a penny. 32-bit arithmetic puts many of them on
the wrong side.
"""

import random
from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import Simulation

HALF_PENNY = Fraction(1, 200)
WITHDRAWAL = Fraction(1, 5)
DIVISORS = {"E": "1.075", "F": "1.125", "G": "1.175", "H": "1.225"}
# Scotland's threshold for a single person without children.
THRESHOLD = 321 * 52
SEPARATE, ORDINARY = "separate", "ordinary"
# A penny of income moves an award by a fifth of a penny, so the ordinary
# reduction has only a few values near half a penny, half a penny among them.
CLOSE = {SEPARATE: Fraction(1, 10_000), ORDINARY: Fraction(1, 1_000)}
KINDS = [
    ("SCOTLAND", SEPARATE),
    ("SCOTLAND", ORDINARY),
    ("WALES", ORDINARY),
    ("ENGLAND", ORDINARY),
]


def pounds(pence):
    return Fraction(pence, 100)


def exact_reductions(home, income):
    """The two reductions before the withdrawal is limited to the award."""
    share = pounds(home["bill"]) / home["sharers"]
    deductions = pounds(home["deductions"]) / home["sharers"]
    separate = share - share / Fraction(DIVISORS[home["band"]]) - deductions
    applicable = pounds(home["applicable"])
    return {
        ORDINARY: share - deductions - WITHDRAWAL * max(0, income - applicable),
        SEPARATE: separate - WITHDRAWAL * max(0, income - THRESHOLD),
    }


def exact_award(home):
    reductions = exact_reductions(home, pounds(home["income"]))
    if home["country"] != "SCOTLAND":
        del reductions[SEPARATE]
    return max(0, *reductions.values())


def draw(rng, country, kind):
    """A home whose income leaves about half a penny of the reduction."""
    home = dict(
        country=country,
        band=rng.choice(sorted(DIVISORS)),
        sharers=rng.choice([1, 1, 2, 3]),
        bill=rng.randint(100_000, 400_000),
        # Whole pence for the home, divided between the sharers.
        deductions=rng.choice([0, 0, rng.randint(1_000, 5_000)]),
        applicable=52 * rng.randint(9_000, 12_000),
    )
    limit = {ORDINARY: pounds(home["applicable"]), SEPARATE: THRESHOLD}[kind]
    maximum = exact_reductions(home, limit)[kind]
    home["income"] = round((limit + (maximum - HALF_PENNY) / WITHDRAWAL) * 100)
    return home


def homes_near_half_a_penny(country, kind, number=40):
    rng = random.Random(f"{country} {kind}")
    below, above = [], []
    while min(len(below), len(above)) < number:
        home = draw(rng, country, kind)
        award = exact_award(home)
        if 0 < award and abs(award - HALF_PENNY) <= CLOSE[kind]:
            (below if award < HALF_PENNY else above).append(home)
    return below[:number] + above[:number]


def simulate(homes, year):
    people, benunits, households = {}, {}, {}
    for h, home in enumerate(homes):
        members = []
        for i in range(home["sharers"]):
            person = f"h{h}_p{i}"
            members.append(person)
            pensioner = home["country"] == "ENGLAND" and i == 0
            people[person] = {
                "age": 75 if pensioner else 40,
                "is_household_head": i == 0,
            }
            route = "" if pensioner else "working_age_"
            benunits[f"h{h}_b{i}"] = {
                "members": [person],
                "would_claim_uc": False,
                "would_claim_pc": False,
                "liable_for_share_of_household_rent": i > 0,
                "would_claim_council_tax_reduction": i == 0,
                f"council_tax_reduction_{route}applicable_amount": (
                    home["applicable"] / 100
                ),
                f"council_tax_reduction_{route}applicable_income": home["income"] / 100,
                "council_tax_reduction_non_dep_deductions": (
                    home["deductions"] / 100 / home["sharers"]
                ),
            }
        households[f"h{h}"] = {
            "members": members,
            "country": home["country"],
            "region": {"ENGLAND": "SOUTH_EAST"}.get(home["country"], home["country"]),
            "council_tax_band": home["band"],
            "council_tax": home["bill"] / 100,
            "tenure_type": "RENT_PRIVATELY",
            "rent": 12_000,
            "savings": 0,
        } | ({"local_authority": "MAIDSTONE"} if home["country"] == "ENGLAND" else {})
    situation = {
        group: {
            name: {k: v if k == "members" else {year: v} for k, v in values.items()}
            for name, values in entities.items()
        }
        for group, entities in (
            ("people", people),
            ("benunits", benunits),
            ("households", households),
        )
    }
    return Simulation(situation=situation)


@pytest.mark.parametrize(
    "year, payment, amount",
    [
        (2022, "ebr_council_tax_rebate", 150),
        (2026, "household_energy_payment", 100),
    ],
)
@pytest.mark.parametrize("kind", KINDS, ids="-".join)
def test_an_award_is_nothing_only_below_half_a_penny(kind, year, payment, amount):
    homes = homes_near_half_a_penny(*kind)
    awards = [exact_award(home) for home in homes]
    simulation = simulate(homes, year)
    reduction = np.asarray(simulation.calculate("council_tax_reduction", year))
    expected = np.array([float(a) if a >= HALF_PENNY else 0 for a in awards])
    np.testing.assert_array_equal(reduction > 0, expected > 0)
    np.testing.assert_allclose(reduction, expected, atol=1e-6)
    paid = np.asarray(simulation.calculate(payment, year))
    # England pays both by band alone, and these bands don't qualify.
    qualifies = (expected > 0) & (kind[0] != "ENGLAND")
    np.testing.assert_array_equal(paid, qualifies * amount)


def share_a_home(council, bills, families):
    """One home for each bill, with the same families. The first is a pensioner's."""
    people, benunits, households = {}, {}, {}
    for h, bill in enumerate(bills):
        members = [f"h{h}_p{i}" for i in range(len(families(bill)))]
        for i, (person, family) in enumerate(families(bill)):
            people[members[i]] = person | {"is_household_head": i == 0}
            benunits[f"h{h}_b{i}"] = {
                "members": [members[i]],
                "would_claim_uc": False,
                "would_claim_pc": False,
                "would_claim_council_tax_reduction": True,
                "liable_for_share_of_household_rent": i > 0,
            } | family
        households[f"h{h}"] = {
            "members": members,
            "country": "ENGLAND",
            "local_authority": council,
            "council_tax": bill / 100,
            "tenure_type": "RENT_PRIVATELY",
            "rent": 12_000,
            "savings": 0,
        }
    situation = {
        group: {
            name: {k: v if k == "members" else {2026: v} for k, v in values.items()}
            for name, values in entities.items()
        }
        for group, entities in (
            ("people", people),
            ("benunits", benunits),
            ("households", households),
        )
    }
    return Simulation(situation=situation)


BILLS = [random.Random(i).randint(100_000, 300_000) for i in range(60)]


def test_nothing_is_left_of_a_bill_that_a_pensioner_in_newham_has_covered():
    """The pensioner's claim leaves the student out and covers the whole bill.
    The student's Newham claim counts both, and gets what is left."""

    def families(bill):
        return [
            ({"age": 75}, {"council_tax_reduction_applicable_income": 0}),
            ({"age": 40, "in_HE": True}, {"newham_council_tax_reduction": 500}),
        ]

    simulation = share_a_home("NEWHAM", BILLS, families)
    awards = np.asarray(simulation.calculate("council_tax_benefit", 2026))
    np.testing.assert_allclose(awards[::2], np.array(BILLS) / 100, atol=1e-3)
    np.testing.assert_array_equal(awards[1::2], 0)


def test_reports_of_exactly_the_bill_stand_where_the_share_may_count_a_student():
    """The first report is over a third of the bill. The two add up to it, and
    32-bit arithmetic puts the total of many of them just above it."""

    def families(bill):
        first = bill * 7 // 10
        return [
            ({"age": 75}, {"council_tax_reduction_applicable_income": 60_000}),
            ({"age": 40, "council_tax_benefit_reported": first / 100}, {}),
            (
                {
                    "age": 25,
                    "in_FE": True,
                    "council_tax_benefit_reported": (bill - first) / 100,
                },
                {},
            ),
        ]

    simulation = share_a_home("MAIDSTONE", BILLS, families)
    reduction = np.asarray(simulation.calculate("council_tax_reduction", 2026))
    np.testing.assert_allclose(reduction, np.array(BILLS) / 100, atol=1e-3)
