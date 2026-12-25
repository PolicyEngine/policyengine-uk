import base64, json, zlib


def pack(rows):
    """Lines short enough for the log, read back by unpack."""
    text = base64.b85encode(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)).decode()
    # Keep blanks and log filters away from the payload.
    lines = [f"Z|{i:03d}|{text[k:k+380]}" for i, k in enumerate(range(0, len(text), 380))]
    assert len(lines) <= 80, len(lines)
    return "T\n" + "\n".join(lines)
import random

import pytest

BASES = {2034: (2034, 2035, 2036, 2040, 2060, 2074, 2080), 2025: (2025, 2030, 2034, 2036, 2045)}


def homes(base, n=70):
    r = random.Random(361600 + base)
    out = []
    for _ in range(n):
        people = []
        for _ in range(r.choice([1, 1, 2])):
            p = {"age": r.choice([40, 57, 62, 66, 68, 75])}
            if r.random() < 0.7:
                p["private_pension_income"] = r.choice([0, 0.01, 900, 4_000, 10_000, 40_000, 120_000])
            if r.random() < 0.5:
                p["state_pension_reported"] = r.choice([0, 6_000, 11_500])
            if r.random() < 0.3:
                p["employment_income"] = r.choice([5_000, 30_000, 99_000])
            people.append(p)
        region, area = r.choice(
            [("LONDON", "MERTON"), ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST"), ("SOUTH_EAST", "OXFORD")]
        )
        out.append({"people": people, "region": region, "area": area, "split": len(people) == 2 and r.random() < 0.3, "rent": r.choice([0, 0, 6_000])})
    return out


def situation(base, years, drawn):
    people, benunits, households = {}, {}, {}
    for i, h in enumerate(drawn):
        names = []
        for j, p in enumerate(h["people"]):
            names.append(f"p{i}_{j}")
            people[names[-1]] = {k: {base: v} for k, v in p.items() if k != "age"}
            people[names[-1]]["age"] = {y: min(p["age"] + y - base, 95) for y in years}
        for k, unit in enumerate([[n] for n in names] if h["split"] else [names]):
            benunits[f"b{i}_{k}"] = {"members": unit}
        households[f"h{i}"] = {
            "members": names,
            "region": {y: h["region"] for y in years},
            "local_authority": {y: h["area"] for y in years},
            "tenure_type": {y: "RENT_PRIVATELY" if h["rent"] else "OWNED_OUTRIGHT" for y in years},
            "rent": {y: h["rent"] for y in years},
            "council_tax": {y: 1_800 for y in years},
        }
    return {"people": people, "benunits": benunits, "households": households}


OUT = ["household_net_income", "pension_credit", "universal_credit", "housing_benefit", "council_tax_benefit"]
RPI = "gov.economic_assumptions.yoy_growth.obr.rpi"
REFORMS = {
    "none": None,
    "high2036": {RPI: {"2036": 0.10}},
    "low2036": {RPI: {"2036": -0.02}},
    "high2030": {RPI: {"2030": 0.08}},
    "all": {RPI: 0.03},
    "late": {RPI: {"2080": 0.04}},
}


def test_table():
    from policyengine_core.parameters import Parameter

    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    rows = {}
    for base, years in BASES.items():
        s = Simulation(situation=situation(base, years, homes(base)))
        for y in years:
            row = {}
            for v in OUT:
                row[v] = [round(float(x) * 100) for x in s.calculate(v, y)]
            row["pp"] = [round(float(x) * 100) for x in s.calculate("private_pension_income", y, map_to="household")]
            row["tax"] = [round(float(x) * 100) for x in s.calculate("household_tax", y)]
            rows[f"{base}>{y}"] = row
    # A short digest of every parameter, to find any that moves.
    import hashlib

    digests = {}
    for p in CountryTaxBenefitSystem().parameters.get_descendants():
        if isinstance(p, Parameter):
            text = repr([(x.instant_str, x.value) for x in p.values_list])
            digests[p.name] = hashlib.md5(text.encode()).hexdigest()
    names = sorted(digests)
    groups = {}
    for name in names:
        key = ".".join(name.split(".")[:4])
        groups.setdefault(key, hashlib.md5()).update((name + digests[name]).encode())
    rows["groups"] = {k: v.hexdigest()[:6] for k, v in groups.items()}
    rows["assume"] = {n.split("economic_assumptions.")[1]: digests[n][:4] for n in names if "economic_assumptions" in n}
    rows["count"] = len(names)
    simple = {
        "people": {"a": {"age": {2034: 70, 2035: 71, 2037: 73, 2040: 76, 2081: 95, 2101: 95}, "private_pension_income": {2034: 10_000}}},
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"]}},
    }
    for key, reform in REFORMS.items():
        s = Simulation(situation=simple, reform=reform)
        rows["R" + key] = [round(float(s.calculate("private_pension_income", y)[0]), 2) for y in (2035, 2037, 2040, 2081, 2101)]
        g = s.tax_benefit_system.parameters.gov.economic_assumptions
        rows["I" + key] = [round(g.yoy_growth.obr.private_pension_index(str(y)), 5) for y in (2031, 2034, 2035, 2036, 2037, 2038, 2074, 2075, 2081)] + [
            max(x.instant_str for x in g.indices.obr.private_pension_index.values_list),
            max(x.instant_str for x in g.indices.obr.consumer_price_index.values_list),
        ]
    pytest.fail(pack(rows), pytrace=False)
