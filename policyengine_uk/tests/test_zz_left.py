"""Throwaway: made-up homes, printed for comparison with main. Not for merging."""
import base64, json, random, zlib

YEARS = [2015, 2018, 2020, 2022, 2024, 2025, 2026]
PLACES = [
    ("ENGLAND", "SOUTH_EAST", "MAIDSTONE"),
    ("SCOTLAND", "SCOTLAND", "GREATER_GLASGOW"),
    ("WALES", "WALES", "CARDIFF"),
    ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
]
SITE = "has_qualifying_site_or_mooring_liability"
SOCIAL = "qualifying_site_or_mooring_provider_is_social"
NEW = (SITE, SOCIAL)


def claims(kind):
    return {
        "would_claim_pc": False,
        "would_claim_uc": kind == "uc",
        "claims_universal_credit": kind == "uc",
        "would_claim_housing_benefit": kind in ("hb", "old"),
        "legacy_benefits_closed": False,
    }


def person(age, **facts):
    return {"age": age, "state_pension": 0, **facts}


def family(kind, draw, year, couple=None, child=None):
    """uc: working age on Universal Credit; hb: working age with a continuing
    Housing Benefit award; old: pension age; none: claims nothing."""
    age = 72 if kind == "old" else 42
    couple = draw.random() < 0.3 if couple is None else couple
    child = draw.random() < 0.25 if child is None else child
    people = [person(age) for _ in range(1 + couple)]
    if kind == "hb":
        people[0]["housing_benefit_reported"] = 1_000
    if child and kind != "none":
        people.append(person(8))
    return {"kind": kind, "people": people, "facts": {"is_married": couple, **claims(kind)}}


def kinds(year):
    return ["uc", "uc", "old"] + (["hb"] if year < 2026 else [])


def owners(year, draw, count):
    """Homes that a site payment belongs to, without income."""
    for n in range(count):
        place = PLACES[n % 4]
        rent = draw.choice([1_200, 2_600, 2_600.39, 3_120, 3_900.01])
        size = draw.choice([1, 1, 2, 2, 3])
        friends = draw.choice([0, 1, 1, 2])
        fams = []
        for _ in range(size):
            k = draw.choice(kinds(year))
            if k == "uc" and place[0] == "NORTHERN_IRELAND" and year < 2018:
                k = "old"
            f = family(k, draw, year)
            f["facts"][SITE] = True
            fams.append(f)
        amounts = draw.choice([None, "split", "split", "whole", "part", "zero"])
        # Private site payments here are below every one-bedroom allowance.
        social = draw.random() < 0.6
        for i, f in enumerate(fams):
            f["facts"][SOCIAL] = social
            if amounts:
                f["facts"]["benunit_rent"] = {
                    "split": round(rent / size, 2),
                    "whole": rent,
                    "part": round(rent * (i + 1) / 6, 2),
                    "zero": rent if i == 0 else 0,
                }[amounts]
        for _ in range(friends):
            f = family("none", draw, year, couple=False)
            if amounts:
                f["facts"]["benunit_rent"] = 0
            fams.append(f)
        yield {
            "group": "owner", "year": year, "place": place, "rent": rent,
            "tenure": draw.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"]),
            "bedrooms": draw.choice([None, 1, 2, 3, 4, 6]),
            "head": draw.randrange(len(fams)), "families": fams,
        }


def twins(year, draw, count):
    """The same home twice: an owner who pays a council for the site, and a
    council tenant. With income, disability and other adults' pay."""
    for n in range(count):
        place = PLACES[n % 4]
        k = "old" if year < 2018 and place[0] == "NORTHERN_IRELAND" else draw.choice(kinds(year))
        f = family(k, draw, year)
        for p in f["people"]:
            if p["age"] == 72:
                p["state_pension"] = draw.choice([0, 6_000.40, 9_500, 12_000])
                p["private_pension_income"] = draw.choice([0, 0, 1_500, 4_000])
            elif p["age"] == 42 and k == "uc":
                p["employment_income"] = draw.choice([0, 0, 5_000, 9_000, 16_000])
        fams = [f]
        for _ in range(draw.choice([0, 1, 1, 2])):
            g = family("none", draw, year, couple=False)
            g["people"][0]["employment_income"] = draw.choice([0, 0, 12_000, 30_000])
            fams.append(g)
        rent = draw.choice([2_600, 5_200, 5_200.39, 7_800])
        bedrooms = draw.choice([None, 1, 2, 3, 4]) if k == "uc" else None
        base = {
            "group": "twin", "year": year, "place": place, "rent": rent,
            "bedrooms": bedrooms, "head": 0,
        }
        for tenure in ("OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"):
            copy = json.loads(json.dumps(fams))
            if tenure == "OWNED_OUTRIGHT":
                copy[0]["facts"].update({SITE: True, SOCIAL: True})
            yield {**base, "tenure": tenure, "families": copy}


def others(year, draw, count):
    """Homes without the new inputs, some with declared liability."""
    for n in range(count):
        place = PLACES[n % 4]
        size = draw.choice([1, 2, 2, 3])
        fams = [family(draw.choice(kinds(year) + ["none"]), draw, year) for _ in range(size)]
        rent = draw.choice([0, 2_600, 5_200.39, 7_800, 11_000])
        for i, f in enumerate(fams):
            if f["kind"] in ("uc", "none"):
                f["people"][0]["employment_income"] = draw.choice([0, 4_000, 15_000])
            if i and draw.random() < 0.3:
                f["people"][0]["rent_paid_as_lodger"] = 1_500
            elif i and draw.random() < 0.3:
                f["facts"]["liable_for_share_of_household_rent"] = True
        declared = n % 3 == 2
        if declared:
            for f in fams:
                f["facts"]["benunit_is_rent_liable"] = draw.random() < 0.6
        yield {
            "group": "declared" if declared else "other", "year": year, "place": place,
            "rent": rent,
            "tenure": draw.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "RENT_FROM_HA", "OWNED_OUTRIGHT"]),
            "bedrooms": draw.choice([None, 1, 2, 4]), "head": 0, "families": fams,
        }


def homes(year):
    draw = random.Random(2965_000 + year)
    return [*owners(year, draw, 64), *twins(year, draw, 28), *others(year, draw, 48)]


LIABLE = "benunit_is_rent_liable"


def with_entries(year, entered):
    """The same homes with no liability entered, or with True for about half of
    the families that owe a payment and the others left out."""
    draw = random.Random(77 + year)
    drawn = homes(year)
    for home in drawn:
        for j, f in enumerate(home["families"]):
            f["facts"].pop(LIABLE, None)
            owes = (
                f["facts"].get("benunit_rent", 1) > 0
                if f["facts"].get(SITE)
                else home["tenure"].startswith("RENT") and home["rent"] > 0 and j == home["head"]
                or f["facts"].get("liable_for_share_of_household_rent", False)
                or "rent_paid_as_lodger" in f["people"][0]
            )
            if owes and draw.random() < 0.5 and entered:
                f["facts"][LIABLE] = True
    return drawn


def results(year, entered):
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    known = CountryTaxBenefitSystem().variables
    drawn = with_entries(year, entered)
    # A value for one family makes the others in the simulation read as zero
    # or false, so each set of inputs has its own simulation.
    out, groups = {}, {}
    for i, home in enumerate(drawn):
        key = any("benunit_rent" in f["facts"] for f in home["families"])
        groups.setdefault(key, []).append(i)
    for members in groups.values():
        people, benunits, households = {}, {}, {}
        for i in members:
            home, names = drawn[i], []
            for j, f in enumerate(home["families"]):
                mine = [f"p{i}_{j}_{m}" for m in range(len(f["people"]))]
                for m, (name, facts) in enumerate(zip(mine, f["people"])):
                    people[name] = {
                        **{k: {year: v} for k, v in facts.items()},
                        "is_household_head": {year: j == home["head"] and m == 0},
                    }
                benunits[f"b{i}_{j}"] = {
                    "members": mine,
                    **{k: {year: v} for k, v in f["facts"].items() if k in known},
                }
                names += mine
            country, region, brma = home["place"]
            household = {
                "country": country, "region": region, "brma": brma,
                "tenure_type": home["tenure"], "rent": home["rent"],
                "accommodation_type": "MOBILE" if home["group"] in ("owner", "twin") else "HOUSE_DETACHED",
            }
            if home["bedrooms"]:
                household["num_bedrooms"] = home["bedrooms"]
            households[f"h{i}"] = {"members": names, **{k: {year: v} for k, v in household.items()}}
        sim = Simulation(situation={"people": people, "benunits": benunits, "households": households})

        def pence(name):
            return [round(float(x) * 100) for x in sim.calculate(name, year)]

        hb, uc = pence("housing_benefit"), pence("universal_credit")
        element = pence("uc_housing_costs_element")
        eligible = [int(x) for x in sim.calculate("housing_benefit_eligible", year)]
        pc = pence("pension_credit")
        net = pence("hbai_household_net_income")
        at = 0
        for h, i in enumerate(members):
            size = len(drawn[i]["families"])
            rows = [
                [hb[b], element[b] * (uc[b] > 0), uc[b], pc[b], eligible[b]]
                for b in range(at, at + size)
            ]
            at += size
            out[i] = [rows, net[h]]
    return [out[i] for i in range(len(drawn))]


def test_print():
    import pytest

    text = json.dumps([[results(year, e) for year in YEARS] for e in (False, True)], separators=(",", ":"))
    packed = base64.b85encode(zlib.compress(text.encode(), 9)).decode()
    size = 380
    lines = [packed[i : i + size] for i in range(0, len(packed), size)]
    pytest.fail("\n".join(f"Y{n:03d} {line}" for n, line in enumerate(lines)), pytrace=False)
