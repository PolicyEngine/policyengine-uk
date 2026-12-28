"""Made-up shared homes: the model's Council Tax Reduction beside a sum by hand.

Every amount below comes from the dated regulations or the council's scheme."""

import json
import random
import sys
from bisect import bisect_right

E26 = ([279, 485, 605], [5.20, 10.60, 13.30, 15.95])
E25 = ([266, 463, 577], [5.00, 10.20, 12.80, 15.35])
S26 = ([286, 497, 614], [5.55, 10.95, 13.90, 16.55])
S25 = ([273, 474, 586], [5.35, 10.55, 13.40, 15.95])
S22 = ([228, 396, 490], [4.45, 8.80, 11.15, 13.30])
W26 = ([279, 485, 605], [6.70, 13.35, 16.80, 20.05])
W25 = ([266, 463, 577], [6.25, 12.45, 15.65, 18.70])
N26 = ([183, 316, 394], [7.54, 14.96, 18.84, 22.61])
N25 = ([183, 316, 394], [7.26, 14.41, 18.15, 21.78])
K26 = ([279, 485, 605], [5.64, 11.50, 14.43, 17.31])
# (year, council): country, working-age scale and rate, pensioner scale
PLACES = {
    (2026, "MERTON"): ("ENGLAND", E26, 1, E26),
    (2026, "KINGSTON_UPON_THAMES"): ("ENGLAND", K26, 1, E26),
    (2026, "NEWHAM"): ("ENGLAND", N26, 0.7, E26),
    (2025, "NEWHAM"): ("ENGLAND", N25, 0.8, E25),
    (2026, "OXFORD"): ("ENGLAND", E26, 1, E26),
    (2026, "MAIDSTONE"): ("ENGLAND", None, 1, E26),
    (2025, "MAIDSTONE"): ("ENGLAND", None, 1, E25),
    (2026, "CITY_OF_EDINBURGH"): ("SCOTLAND", S26, 1, S26),
    (2025, "CITY_OF_EDINBURGH"): ("SCOTLAND", S25, 1, S25),
    (2022, "CITY_OF_EDINBURGH"): ("SCOTLAND", S22, 1, S22),
    (2026, "CARDIFF"): ("WALES", W26, 1, W26),
    (2025, "CARDIFF"): ("WALES", W25, 1, W25),
    (2026, "BELFAST"): ("NORTHERN_IRELAND", None, 0, None),
}
ALL, HEAD, OTHER = "EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"
KINDS = [
    "one family",
    "adult with all",
    "adult with some",
    "adult in an owner's unit",
    "adult in an owner's unit with it alone",
    "couple with all",
    "lodger",
    "relative lodging",
    "student owner",
    "student owner, adult with the student alone",
    "student's school leaver",
    "claiming family's school leaver",
    "spouse only",
    "spouse only, not entered",
    "rent sharer not liable",
    "blind owner",
    "entered interests",
    "lodger and adult",
]


def make(rng, n, year, council, kind):
    country, working, rate, pension = PLACES[year, council]
    old = working is None and country == "ENGLAND"
    limits = (working or pension or E26)[0]
    pay = rng.choice(
        [0, 100]
        + [x for v in limits for x in (v - 0.01, v, v + 0.01)]
        + [rng.randint(150, 900)]
    )
    bill = rng.choice([900, 1_200, 1_800, 2_600, 3_500])
    families = 1 if kind == "one family" else rng.choice([2, 2, 3])
    if kind in ("spouse only", "spouse only, not entered", "rent sharer not liable"):
        families = 2
    if kind.startswith("student"):
        old = False
        if working is None and country == "ENGLAND":
            return None
    method = rng.choice(["flag", "rent"])
    if kind in ("entered interests", "spouse only, not entered", "rent sharer not liable"):
        if country != "ENGLAND":
            return None
        method = "interest"
    people, units, owners = {}, {}, []
    p = lambda s: f"{s}_{n}"
    student_at = rng.randrange(families) if kind.startswith("student") else None
    if kind == "student's school leaver":
        student_at = 1
    for i in range(families):
        couple = rng.random() < 0.35 and i != student_at
        if kind.startswith("spouse only"):
            couple = i == 0
        is_old = old or (rng.random() < 0.2 and i != student_at and council != "OXFORD")
        ages = [72, 74] if is_old else [42, 44]
        unit = {
            "members": [],
            "would_claim_council_tax_reduction": True,
            "would_claim_uc": False,
            "would_claim_pc": False,
        }
        if i and method == "rent":
            unit["liable_for_share_of_household_rent"] = True
        for j in range(1 + couple):
            name = p(f"owner{i}{'ab'[j]}")
            person = {
                "age": ages[j],
                "is_household_head": i == 0 and j == 0,
                "is_claimant_or_partner": True,
            }
            if method == "flag":
                person["council_tax_reduction_liable_person"] = True
            only = kind.startswith("spouse only") and j == 1
            if method == "interest":
                person["council_tax_resident_interest"] = (
                    "RESIDENT_ONLY" if only else "FREEHOLDER"
                )
            if only and kind == "spouse only":
                person["council_tax_liable_only_as_spouse"] = True
            if i == student_at:
                person["in_HE"] = True
            if kind == "blind owner" and i == families - 1 and j == 0:
                person["is_blind"] = True
            people[name] = person
            unit["members"].append(name)
            owners.append(
                dict(
                    family=i,
                    student=i == student_at,
                    old=is_old,
                    spouse=only,
                    blind=kind == "blind owner" and i == families - 1,
                )
            )
        unit["is_married"] = couple
        units[p(f"family{i}")] = unit
    others = []  # (weekly pay, hours, families lived with, unit families paid)
    every = set(range(families))

    def adult(name, weekly, in_unit=None, age=25, claimant=True, **extra):
        people[p(name)] = {
            "age": age,
            "is_claimant_or_partner": claimant,
            "employment_income": round(weekly * 52, 2),
            "weekly_hours": 35 if weekly else 0,
            **extra,
        }
        if method == "flag":
            people[p(name)]["council_tax_reduction_liable_person"] = False
        if method == "interest":
            people[p(name)]["council_tax_resident_interest"] = "RESIDENT_ONLY"
        if in_unit is None:
            units[p(name)] = {
                "members": [p(name)],
                "would_claim_uc": False,
                "would_claim_pc": False,
                "is_married": False,
            }
        else:
            units[p(f"family{in_unit}")]["members"].append(p(name))

    if kind in ("one family", "adult with all", "student owner", "blind owner",
                "entered interests", "lodger and adult") or kind.startswith("spouse only"):
        adult("adult", pay)
        others.append((pay, every))
    if kind == "adult with some":
        where = rng.choice([HEAD, OTHER])
        adult("adult", pay)
        units[p("adult")]["non_dependant_normally_resides_with"] = where
        others.append((pay, {0} if where == HEAD else every - {0}))
    if kind.startswith("adult in an owner's unit"):
        at = rng.randrange(families)
        adult("adult", pay, in_unit=at, claimant=False)
        lives = every
        if kind.endswith("alone"):
            if families == 3 and at:
                return None
            units[p(f"family{at}")]["non_dependant_normally_resides_with"] = (
                OTHER if at else HEAD
            )
            lives = {at}
        others.append((pay, lives))
    if kind == "couple with all":
        adult("adult", pay)
        adult("partner", 0)
        units[p("adult")]["members"].append(p("partner"))
        del units[p("partner")]
        units[p("adult")]["is_married"] = True
        others.append((pay, every))
    if kind in ("lodger", "lodger and adult", "relative lodging"):
        relative = kind == "relative lodging"
        adult(
            "lodger",
            pay,
            pays_rent_to_householder=True,
            householder_rent_agreement_type="COMMERCIAL",
            householder_relationship="CLOSE_RELATIVE" if relative else "NOT_CLOSE_RELATIVE",
        )
        others.append((pay, every if relative else every - {0}))
    if kind == "student owner, adult with the student alone":
        if families == 3 and student_at:
            return None
        adult("adult", pay)
        units[p("adult")]["non_dependant_normally_resides_with"] = (
            OTHER if student_at else HEAD
        )
        others.append((pay, {student_at}))
    if kind.endswith("school leaver"):
        at = 1
        if kind.startswith("claiming") and country == "SCOTLAND":
            return None
        adult(
            "leaver", 0, in_unit=at, age=18, claimant=False,
            current_education="NOT_IN_EDUCATION",
            is_before_child_benefit_terminal_date=True,
        )
        units[p("family1")]["would_claim_child_benefit"] = False
        others.append((0, every - {at}))
    if kind == "rent sharer not liable":
        # The second family shares the rent but only the head is liable.
        for o, name in zip(owners, list(people)):
            if o["family"] == 1:
                people[name]["council_tax_resident_interest"] = "RESIDENT_ONLY"
                people[name]["age"] = 42
        for name in people:
            if name.startswith("owner0"):
                people[name]["council_tax_resident_interest"] = (
                    "STATUTORY_SECURE_OR_INTRODUCTORY_TENANT"
                )
        units[p("family1")]["liable_for_share_of_household_rent"] = True
        owners = [o for o in owners if o["family"] == 0]
        others.append((0, {0}))
    home = {
        "members": list(people),
        "country": country,
        "local_authority": council,
        "council_tax": bill,
        "savings": 0,
    }

    # The sum by hand, one claim at a time.
    awards, deductions = {}, {}
    for f in range(families):
        own = [o for o in owners if o["family"] == f]
        awards[f] = deductions[f] = 0.0
        if not own or country == "NORTHERN_IRELAND":
            continue
        pensioner = own[0]["old"]
        newham = council == "NEWHAM" and not pensioner
        oxford = council == "OXFORD" and not pensioner
        scale = pension if pensioner else working
        if scale is None:
            continue
        # A student sharing the bill is outside the scheme, but not in Newham.
        if own[0]["student"] and families > 1 and council != "NEWHAM":
            continue

        def divisor(group, deduction):
            counted = [o for o in group if newham or not o["student"]]
            if {o["family"] for o in counted} <= {f}:
                return 1
            if oxford:
                return len(counted) - (len(own) - 1)
            if deduction:
                counted = [o for o in counted if not o["spouse"]]
            return len(counted)

        total = 0.0
        for weekly, lives in others:
            if f not in lives:
                continue
            thresholds, rates = scale
            weekly_rate = rates[bisect_right(thresholds, weekly)] if weekly else rates[0]
            hosts = [o for o in owners if o["family"] in lives]
            total += 52 * weekly_rate / divisor(hosts, True)
        if own[0]["blind"]:
            total = 0.0
        deductions[f] = total
        awards[f] = max(
            0.0, bill / divisor(owners, False) * (1 if pensioner else rate) - total
        )
    capped = min(sum(awards.values()), bill) if country != "NORTHERN_IRELAND" else 0
    return dict(
        kind=kind, year=year, council=council, people=people, units=units, home=home,
        expected=[awards[f] for f in range(families)], total=capped, pay=pay, method=method,
        order=[p(f"family{f}") for f in range(families)],
    )


def homes():
    rng = random.Random(3123)
    out, n = [], 0
    for _ in range(3):
        for kind in KINDS:
            for year, council in PLACES:
                for _ in range(10):
                    home = make(rng, n, year, council, kind)
                    if home:
                        out.append(home)
                        n += 1
                        break
    return out


def run():
    import numpy as np

    import policyengine_uk
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    known = CountryTaxBenefitSystem().variables
    result = {"path": policyengine_uk.__file__, "homes": []}
    every = homes()
    # An input set for some people gives everybody else its default value, so
    # homes with different ways of entering liability need separate simulations.
    result["homes"] = [None] * len(every)
    for year, method in sorted({(h["year"], h["method"]) for h in every}):
        chosen = [
            (n, h)
            for n, h in enumerate(every)
            if (h["year"], h["method"]) == (year, method)
        ]
        dated = lambda facts: {
            k: v if k == "members" else {str(year): v}
            for k, v in facts.items()
            if k == "members" or k in known
        }
        people, units, houses = {}, {}, {}
        for i, (_, h) in enumerate(chosen):
            people.update({k: dated(v) for k, v in h["people"].items()})
            units.update({k: dated(v) for k, v in h["units"].items()})
            houses[f"home_{i}"] = dated(h["home"])
        sim = Simulation(
            situation={"people": people, "benunits": units, "households": houses}
        )
        per_claim = np.asarray(
            sim.calculate("simulated_council_tax_reduction_benunit", year)
        )
        total = np.asarray(
            sim.calculate("council_tax_reduction", year, map_to="household")
        )
        place = {name: i for i, name in enumerate(units)}
        for i, (n, h) in enumerate(chosen):
            claims = [float(per_claim[place[u]]) for u in h["order"]]
            result["homes"][n] = [claims, float(total[i])]
    with open(sys.argv[1], "w") as f:
        json.dump(result, f)


if __name__ == "__main__":
    run()
