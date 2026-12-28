import base64, json, zlib
import pytest

YEARS = [2002, 2003, 2004, 2005, 2007, 2010, 2013, 2014, 2015, 2018, 2020, 2021, 2023, 2024, 2026, 2027, 2028, 2032]
REGIONS = ["NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SOUTH_WEST"]


def person(year, k):
    """Person number k of a year: a fixed grid, no random draws."""
    rate = 700 if year < 2005 else 500
    old_age = max(67, year - 1949) + (k * 7) % 12
    new_age = 68 + (k % max(1, year - 1953 - 68 + 1)) if year >= 2021 else (67 if year == 2020 else 66)
    kind = "old" if year < 2018 or k % 5 in (0, 2) else "new"
    if k % 13 == 6:
        kind = "young"
    age = {"old": min(old_age, 97), "new": new_age, "young": 22 + k % 38}[kind]
    m = 3 + (k * 11) % 44  # a multiple of the rate
    if kind == "new":
        weeks = [9, 8, 10, 52, 18, 27, 9, 1, 0, None, -3, 77, 208, 9, 45][k % 15]
        half = 450 * (2 * m + 1)
        pence = [600 * m, half // max(1, weeks or 1), half // max(1, weeks or 1) + 1, half // max(1, weeks or 1) - 1, 100 * m, 24130, 1][k % 7]
        pence = min(pence, 40000)
    else:
        limit = rate // 100
        weeks = [limit, limit, limit, limit - 1, limit + 1, 52, None, limit, 26, 0, limit, 104, -1, 51, limit][k % 15]
        pence = rate * min(m, 60) + [0, 1, -1, rate // 2, rate // 2 - 1, 100, -100][(k // 2) % 7]
        if year == 2005 and weeks:
            weeks = min(weeks, 51)
    if k % 17 == 5:
        pence = 0
    if k % 41 == 9:
        pence = -10000
    return dict(kind=kind, age=age, pence=pence, weeks=weeks)


def homes(year, n=30):
    out, k = [], year % 7
    for i in range(n):
        sizes = [(1,), (2,), (1, 1), (2, 1), (1, 2), (2, 2)][(i * 5 + year) % 6]
        units = []
        for size in sizes:
            units.append([person(year, k + j) for j in range(size)])
            k += size
        way = "parts" if i % 4 == 1 else "report"
        for p in (p for unit in units for p in unit):
            p["way"] = way
            if way == "parts":
                p["pence"] = 0 if p["kind"] == "young" else max(p["pence"], 0)
        out.append(dict(region=REGIONS[(i + year) % 5], units=units, way=way))
    return out


def entries(p, year, has):
    over = 25 if p["kind"] == "old" and p["age"] >= 80 and p["pence"] > 0 else 0
    d = {"age": {year: p["age"]}, "gender": {year: "MALE"}}
    if p["way"] == "parts":
        first = min(p["pence"], 9000) * 52 / 100
        rest = p["pence"] * 52 / 100 - first
        old = p["kind"] == "old"
        d["basic_state_pension"] = {year: first if old else 0}
        d["new_state_pension"] = {year: 0 if old else p["pence"] * 52 / 100}
        d["additional_state_pension"] = {year: rest if old else 0}
    else:
        d["state_pension_reported"] = {year: (p["pence"] + over) * 52 / 100}
    if has and p["weeks"] is not None:
        d["state_pension_weeks_deferred"] = {year: p["weeks"]}
    return d


def show(result):
    packed = base64.b85encode(zlib.compress(json.dumps(result, separators=(",", ":")).encode(), 9)).decode()
    tag = next(iter(result))
    lines = [packed[i : i + 1500] for i in range(0, len(packed), 1500)]
    pytest.fail("\n".join(f"ZY{tag}{i:02d}|{x}|" for i, x in enumerate(lines)), pytrace=False)


def ask(sim, name, year):
    try:
        return [round(float(x) * 100, 1) for x in sim.calculate(name, year)]
    except Exception as error:
        return "STOP " + (type(error).__name__ + str(error))[:80].replace("\n", " ")


def has_input():
    from policyengine_uk.system import system

    return "state_pension_weeks_deferred" in system.variables


@pytest.mark.parametrize("half", [0, 1])
def test_grid(half):
    from policyengine_uk import Simulation

    has, result = has_input(), {f"G{half}": 1}
    for year in YEARS[half::2]:
        for way in ("report", "parts"):
            people, units, houses = {}, {}, {}
            for i, h in enumerate(homes(year)):
                if h["way"] != way:
                    continue
                members = []
                for u, unit in enumerate(h["units"]):
                    names = []
                    for j, p in enumerate(unit):
                        people[f"p{i}_{u}_{j}"] = entries(p, year, has)
                        names.append(f"p{i}_{u}_{j}")
                    units[f"b{i}_{u}"] = {"members": names}
                    members += names
                houses[f"h{i}"] = {"members": members, "region": {year: h["region"]}}
            sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
            names = ["state_pension"]
            if year >= 2015:
                names += ["income_tax"]
            if year >= 2022:
                names += ["pension_credit", "household_net_income"]
            got = {name: ask(sim, name, year) for name in names}
            got["type"] = "".join(str(x)[0] for x in sim.calculate("state_pension_type", year))
            result[f"{year} {way}"] = got
    show(result)
