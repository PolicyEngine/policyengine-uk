"""Throwaway: made-up homes, printed to compare with sums by hand. Not for merging."""

import base64, itertools, json, zlib

YEARS = [2016, 2017, 2019, 2021, 2023, 2025, 2026]
PLACES = [
    ("ENGLAND", "YORKSHIRE", "BARNSLEY"),
    ("SCOTLAND", "SCOTLAND", "LOTHIAN"),
    ("WALES", "WALES", "SWANSEA"),
    ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
]
SITE = "has_qualifying_site_or_mooring_liability"
SOCIAL = "qualifying_site_or_mooring_provider_is_social"
LIABLE = "benunit_is_rent_liable"
TENANT = "is_liable_for_household_rent"
# Lowest weekly HB deduction and monthly UC contribution, from the regulations.
HB = {
    2016: 1465,
    2017: 1480,
    2019: 1560,
    2021: 1595,
    2023: 1810,
    2025: 1965,
    2026: 2040,
}
UC = {
    2016: 6937,
    2017: 7006,
    2019: 7389,
    2021: 7553,
    2023: 8573,
    2025: 9302,
    2026: 9655,
}


def fam(kind, adults=1, kids=(), age=None, **facts):
    age = age or (74 if kind == "old" else 33)
    people = [{"age": age} for _ in range(adults)] + [{"age": k} for k in kids]
    return {"kind": kind, "adults": adults, "people": people, "facts": facts}


def home(
    group,
    year,
    place,
    fams,
    rent,
    head=0,
    beds=None,
    tenure="OWNED_OUTRIGHT",
    acc="MOBILE",
):
    return dict(
        group=group,
        year=year,
        place=place,
        families=fams,
        rent=rent,
        head=head,
        bedrooms=beds,
        tenure=tenure,
        acc=acc,
    )


def cases(year):
    out = []
    add = lambda *a, **k: out.append(home(a[0], year, a[1], *a[2:], **k))
    n = 0
    hb, uc = HB[year] * 52 / 100, UC[year] * 12 / 100

    def kind(place, i):
        return "old" if i % 2 or (place == 3 and year < 2018) else "uc"

    # One owner, the head or not, beside an adult just below and above the ages.
    for i, (friend, head) in enumerate(
        itertools.product((None, 17, 18, 20, 21, 60), (0, 1))
    ):
        if friend is None and head:
            continue
        p = i % 4
        for k in ("uc", "old"):
            if k == "uc" and p == 3 and year < 2018:
                continue
            f = [
                fam(
                    k,
                    1 + i % 2,
                    (5,) if i % 3 == 0 and k == "uc" else (),
                    **{SITE: True, SOCIAL: False},
                )
            ]
            if friend:
                f.append(fam("none", age=friend))
            add("one", p, f, 2_340.60, head=head)
    # Amounts a penny round the deduction and the 50p a week minimum.
    for i, d in enumerate((-0.01, 0, 0.01)):
        p = (i + year) % 4
        add("edge", p, [fam("old", **{SITE: True}), fam("none")], round(hb + d, 2))
        add("edge", p, [fam("old", **{SITE: True}), fam("none")], round(hb + 26 + d, 2))
        add("edge", p, [fam("old", **{SITE: True})], round(26 + d, 2))
        add(
            "edge",
            (i + year) % 3,
            [fam("uc", **{SITE: True}), fam("none")],
            round(uc + d, 2),
        )
    # Two or three owners, with amounts a penny round the bill, nothing and negative.
    for i, (a, b, bill) in enumerate(
        (
            (1_500, 900, 2_400),
            (1_500, 900, 2_399.99),
            (1_500, 900, 2_399.98),
            (1_500, 900, 2_400.01),
            (2_400, 2_400, 2_400),
            (2_400, 0, 2_400),
            (0, 2_400, 2_400),
            (2_400, -300, 2_400),
            (0, 0, 2_400),
            (1_500, 900, 0),
            (-5, -5, 2_400),
            (0.01, 2_400, 2_400),
        )
    ):
        for j in (0, 1):
            p = (i + j + year) % 4
            f = [
                fam(kind(p, j), 1 + (i % 3 == 0), benunit_rent=a, **{SITE: True}),
                fam(kind(p, j + 1), 1 + (i % 4 == 1), benunit_rent=b, **{SITE: True}),
            ]
            if i % 2:
                f.append(fam("none", benunit_rent=0))
            add("two", p, f, bill, head=(i + j) % len(f))
    for i in range(4):  # no amounts: a part for each person
        f = [
            fam(kind(i, 0), 2, **{SITE: True}),
            fam(kind(i, 1), 1, **{SITE: True}),
            fam("none"),
        ]
        add("two", i, f, 2_700, head=i % 3)
    # An owner who also lodges with the head: amounts a penny round the lodging.
    for i, (d, terms) in enumerate(
        itertools.product((-0.01, 0, 0.01, 1_800), ("COMMERCIAL", "NON_COMMERCIAL"))
    ):
        p = (i + year) % 4
        o = fam(kind(p, i // 2), benunit_rent=round(1_300.10 + d, 2), **{SITE: True})
        o["people"][0].update(
            rent_paid_as_lodger=1_300.10, householder_rent_agreement_type=terms
        )
        add("lodge", p, [fam("none", benunit_rent=0), o], 1_800)
    # A social provider and spare bedrooms.
    for i, (beds, extra) in enumerate(
        itertools.product((1, 2, 3, 4, 7), ("alone", "couple+child", "friend", "owner"))
    ):
        p = (i + i // 4) % 4
        if p == 3 and year < 2018:
            p = 0
        f = [
            fam(
                "uc",
                2 if "couple" in extra else 1,
                (9,) if "child" in extra else (),
                **{SITE: True, SOCIAL: True},
            )
        ]
        if extra == "friend":
            f.append(fam("none"))
        if extra == "owner":
            f.append(fam("uc", **{SITE: True, SOCIAL: True}))
        add("social", p, f, 3_640, beds=beds, head=len(f) - 1)
    # Entries of who is liable, in owned homes.
    for i, (own, other) in enumerate(itertools.product((True, False), (True, False))):
        for j in (0, 1):
            p = (i + j) % 4
            add(
                "said",
                p,
                [
                    fam(kind(p, j), **{SITE: True, LIABLE: own}),
                    fam("none", **{LIABLE: other}),
                ],
                2_080,
            )
            f = [fam(kind(p, j), **{SITE: True}), fam("none")]
            f[0]["people"][0][TENANT] = own
            f[1]["people"][0][TENANT] = other
            add("tenant", p, f, 2_080, head=j)
    # Homes without the new inputs: rent of nothing, below nothing and odd pence.
    tenures = (
        "RENT_PRIVATELY",
        "RENT_FROM_COUNCIL",
        "RENT_FROM_HA",
        "OWNED_WITH_MORTGAGE",
    )
    for i, (rent, shape) in enumerate(
        itertools.product(
            (-50, 0, 0.01, 3_333.33),
            ("alone", "sharer", "lodger", "tenant", "amounts", "declared"),
        )
    ):
        p = (i + i // 4) % 4
        f = [fam(kind(p, i), 1 + i % 2), fam(kind(p, i + 1), age=None)]
        if shape == "alone":
            f = f[:1]
        if shape == "sharer":
            f[1]["facts"]["liable_for_share_of_household_rent"] = True
        if shape == "lodger":
            f[1]["people"][0]["rent_paid_as_lodger"] = 1_100.55
        if shape == "tenant":
            for q in f:
                q["people"][0][TENANT] = q is f[0]
        if shape == "amounts":
            for q, a in zip(f, (rent, 700)):
                q["facts"]["benunit_rent"] = a
        if shape == "declared":
            for q in f:
                q["facts"][LIABLE] = True
        add(
            "plain",
            p,
            f,
            rent,
            tenure=tenures[(i + i // 6 + year) % 4],
            beds=(None, 3)[i % 2],
            acc="HOUSE_DETACHED",
        )
    # A rented home whose tenant also enters the site payment: the same as without it.
    for i, t in enumerate(tenures[:3]):
        for site in (False, True):
            add(
                "rented",
                i,
                [fam(kind(i, i), **({SITE: True} if site else {})), fam("none")],
                2_222,
                tenure=t,
            )
    return out


def claims(kind):
    return {
        "would_claim_pc": False,
        "would_claim_uc": kind == "uc",
        "claims_universal_credit": kind == "uc",
        "would_claim_housing_benefit": kind == "old",
        "legacy_benefits_closed": False,
    }


def simulate(homes, year, known, reform=None):
    from policyengine_uk import Simulation

    people, benunits, households = {}, {}, {}
    for i, h in homes:
        names = []
        for j, f in enumerate(h["families"]):
            mine = [f"p{i}_{j}_{m}" for m in range(len(f["people"]))]
            for m, (name, facts) in enumerate(zip(mine, f["people"])):
                people[name] = {
                    "state_pension": {year: 0},
                    "is_household_head": {year: j == h["head"] and m == 0},
                    **{k: {year: v} for k, v in facts.items()},
                }
            benunits[f"b{i}_{j}"] = {
                "members": mine,
                "is_married": {year: f["adults"] > 1},
                **{
                    k: {year: v}
                    for k, v in {**claims(f["kind"]), **f["facts"]}.items()
                    if k in known
                },
            }
            names += mine
        country, region, brma = PLACES[h["place"]]
        facts = {
            "country": country,
            "region": region,
            "brma": brma,
            "tenure_type": h["tenure"],
            "rent": h["rent"],
            "accommodation_type": h["acc"],
        }
        if h["bedrooms"]:
            facts["num_bedrooms"] = h["bedrooms"]
        households[f"h{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in facts.items()},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def results(year):
    from policyengine_uk import CountryTaxBenefitSystem

    known = CountryTaxBenefitSystem().variables
    drawn, out, groups = cases(year), {}, {}
    for i, h in enumerate(drawn):
        entered = {
            k for f in h["families"] for q in [f["facts"], *f["people"]] for k in q
        }
        key = tuple(sorted(entered & {"benunit_rent", LIABLE, TENANT}))
        groups.setdefault(key, []).append(i)
    for members in groups.values():
        sim = simulate([(i, drawn[i]) for i in members], year, known)
        pence = lambda name: [round(float(x) * 100) for x in sim.calculate(name, year)]
        hb, element, uc, cap = map(
            pence,
            (
                "housing_benefit",
                "uc_housing_costs_element",
                "universal_credit",
                "uc_LHA_cap",
            ),
        )
        eligible = [int(x) for x in sim.calculate("housing_benefit_eligible", year)]
        net = pence("hbai_household_net_income")
        at = 0
        for h, i in enumerate(members):
            size = len(drawn[i]["families"])
            out[i] = [
                [
                    [hb[b], element[b] * (uc[b] > 0), uc[b], cap[b], eligible[b]]
                    for b in range(at, at + size)
                ],
                net[h],
            ]
            at += size
    return [out[i] for i in range(len(drawn))]


def test_print():
    import pytest

    text = json.dumps([results(year) for year in YEARS], separators=(",", ":"))
    packed = base64.b85encode(zlib.compress(text.encode(), 9)).decode()
    lines = [packed[i : i + 380] for i in range(0, len(packed), 380)]
    pytest.fail(
        "\n".join(f"Z{n:03d} {line}" for n, line in enumerate(lines)), pytrace=False
    )


def test_left_out():
    """A tenant left out beside another home's or family's True."""
    import pytest
    from policyengine_uk import CountryTaxBenefitSystem

    known, out = CountryTaxBenefitSystem().variables, []
    for year in (2019, 2026):
        for tenure in ("RENT_PRIVATELY", "RENT_FROM_COUNCIL"):
            for value in (None, True, False):
                fams = [
                    fam(k, **({LIABLE: value} if value is not None else {}))
                    for k in ("uc", "old")
                ]
                hs = [
                    home("x", year, 0, [f], 2_600, tenure=tenure, acc="HOUSE_DETACHED")
                    for f in fams
                ]
                hs += [
                    home(
                        "x",
                        year,
                        0,
                        [fam(k)],
                        2_600,
                        tenure=tenure,
                        acc="HOUSE_DETACHED",
                    )
                    for k in ("uc", "old")
                ]
                sim = simulate(list(enumerate(hs)), year, known)
                sums = sim.calculate("housing_benefit", year) + sim.calculate(
                    "uc_housing_costs_element", year
                ) * (sim.calculate("universal_credit", year) > 0)
                out.append(
                    f"QQ {year} {tenure} entered={value} for homes 1-2, 3-4 left out: {[round(float(v), 2) for v in sums]}"
                )
    pytest.fail("\n".join(out), pytrace=False)
