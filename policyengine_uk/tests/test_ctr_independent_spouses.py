"""Merton 2026 para 30 and SI 2012/2885 Sch 1 paras 7 and 8."""

import numpy as np

from policyengine_uk import Simulation


def test_independently_liable_spouses():
    people, units, homes = {}, {}, {}
    expected = []
    owner = "FREEHOLDER"
    licence = "CONTRACTUAL_LICENSEE"
    lease = "NON_INFERIOR_LEASEHOLDER"

    def home(
        award,
        first=owner,
        second=owner,
        earnings=30_000,
        other=None,
        other_award=0,
        hosts="EVERY_JOINT_OCCUPIER",
        pensioners=False,
        reverse=False,
    ):
        i = len(homes)
        a, b, c, d = [f"{x}{i}" for x in "abcd"]
        pair = [b, a] if reverse else [a, b]
        members = pair + ([c] if other else []) + [d]
        for name in pair:
            people[name] = {
                "age": (74 if pensioners else 45) - int(name == b),
                "is_household_head": name == a,
                "council_tax_resident_interest": first if name == a else second,
                "council_tax_liable_only_as_spouse": False,
            }
        claim = {"would_claim_uc": False, "would_claim_council_tax_reduction": True}
        units[a] = dict(claim, members=pair)
        expected.append(award)
        if other:
            people[c] = {"age": 32, "council_tax_resident_interest": other}
            units[c] = dict(
                claim,
                members=[c],
                liable_for_share_of_household_rent=True,
                would_claim_council_tax_reduction=not pensioners,
            )
            expected.append(other_award)
        people[d] = {
            "age": 30,
            "council_tax_resident_interest": "RESIDENT_ONLY",
            "employment_income": earnings,
            "weekly_hours": 37.5 if earnings else 0,
        }
        units[d] = dict(
            members=[d],
            would_claim_uc=False,
            would_claim_council_tax_reduction=False,
            non_dependant_normally_resides_with=hosts,
        )
        expected.append(0)
        homes[a] = dict(
            members=members,
            region="LONDON",
            local_authority="MERTON",
            council_tax=3600 if pensioners else (2520 if other else 1800),
            savings=0,
        )

    # Bill intact, half of 52 x £13.30. A sole owner bears all of it.
    home(1454.20)
    home(1454.20, reverse=True)
    home(1108.40, second="RESIDENT_ONLY")
    home(1108.40, second="UNKNOWN")
    # £2520 / 3 for each claim. Only the two freeholders split £691.60.
    home(494.20, owner, licence, 25220, owner, 494.20)
    home(494.20, licence, owner, 25220, owner, 494.20, reverse=True)
    # Restrict residence to one family. Two owners in that family share
    # the deduction, a licensee partner does not.
    home(494.20, owner, owner, 25220, owner, 840, "HOUSEHOLD_HEAD_FAMILY")
    home(148.40, owner, licence, 25220, owner, 840, "HOUSEHOLD_HEAD_FAMILY")
    home(840, owner, licence, 25220, owner, 148.40, "OTHER_JOINT_OCCUPIERS")
    # Two adults at £5.20 each, divided between two leaseholders.
    home(3329.60, lease, lease, 0, licence, pensioners=True)
    # Paragraph 30(1)-(2). Each lower bound starts the higher band.
    for limit, below, above in [
        (279, 5.20, 10.60),
        (485, 10.60, 13.30),
        (605, 13.30, 15.95),
    ]:
        for penny in (-1, 0, 1):
            weekly = below if penny < 0 else above
            home(1800 - 26 * weekly, earnings=52 * (limit + penny / 100))

    situation = {
        entity: {
            name: {
                key: value if key == "members" else {2026: value}
                for key, value in row.items()
            }
            for name, row in rows.items()
        }
        for entity, rows in dict(
            people=people, benunits=units, households=homes
        ).items()
    }
    awards = Simulation(situation=situation).calculate("council_tax_benefit", 2026)
    np.testing.assert_allclose(awards, expected, atol=0.001, rtol=0)


def test_local_partner_exceptions():
    # £350 a week. Kingston 30A(2),(5) and Newham 30B(2),(5) halve
    # the deduction. Oxford 43 and 45 leave it whole.
    for area, weekly, divisor in [
        ("KINGSTON_UPON_THAMES", 11.50, 2),
        ("NEWHAM", 18.84, 2),
        ("OXFORD", 10.60, 1),
    ]:
        owner = {
            "age": {2026: 45},
            "council_tax_resident_interest": {2026: "FREEHOLDER"},
        }
        simulation = Simulation(
            situation={
                "people": {
                    "a": dict(owner, is_household_head={2026: True}),
                    "b": owner,
                    "d": {
                        "age": {2026: 30},
                        "council_tax_resident_interest": {2026: "RESIDENT_ONLY"},
                        "employment_income": {2026: 350 * 52},
                        "weekly_hours": {2026: 37.5},
                    },
                },
                "benunits": {
                    "couple": {
                        "members": ["a", "b"],
                        "would_claim_uc": {2026: False},
                        "would_claim_council_tax_reduction": {2026: True},
                    },
                    "adult": {"members": ["d"], "would_claim_uc": {2026: False}},
                },
                "households": {
                    "home": {
                        "members": ["a", "b", "d"],
                        "country": {2026: "ENGLAND"},
                        "local_authority": {2026: area},
                        "council_tax": {2026: 1800},
                    }
                },
            }
        )
        name = f"{area.lower()}_council_tax_reduction_non_dep_deductions"
        amount = simulation.calculate(name, 2026)[0]
        np.testing.assert_allclose(amount, weekly * 52 / divisor, atol=0.001, rtol=0)
