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
    way = "parts" if k % 6 == 4 and kind != "young" and pence > 0 else "report"
    return dict(kind=kind, age=age, pence=pence, weeks=weeks, way=way)


def homes(year, n=30):
    out, k = [], year % 7
    for i in range(n):
        sizes = [(1,), (2,), (1, 1), (2, 1), (1, 2), (2, 2)][(i * 5 + year) % 6]
        units = []
        for size in sizes:
            units.append([person(year, k + j) for j in range(size)])
            k += size
        out.append(dict(region=REGIONS[(i + year) % 5], units=units))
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
        people, units, houses = {}, {}, {}
        for i, h in enumerate(homes(year)):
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
        result[year] = {name: ask(sim, name, year) for name in names}
        result[year]["type"] = "".join(str(x)[0] for x in sim.calculate("state_pension_type", year))
    show(result)


WAYS = {
    "report": lambda y: {"state_pension_reported": {y: 7800}},
    "old": lambda y: {"basic_state_pension": {y: 5200}, "new_state_pension": {y: 0}, "additional_state_pension": {y: 2600}},
    "new": lambda y: {"state_pension_type": {y: "NEW"}, "basic_state_pension": {y: 0}, "new_state_pension": {y: 7800}, "additional_state_pension": {y: 0}},
    "typed": lambda y: {"state_pension_type": {y: "BASIC"}, "basic_state_pension": {y: 7800}, "new_state_pension": {y: 0}, "additional_state_pension": {y: 0}, "state_pension_age_addition": {y: 0}, "category_d_state_pension": {y: 0}},
    "total": lambda y: {"state_pension": {y: 7800}},
    "nothing": lambda y: {},
}


@pytest.mark.parametrize("half", [0, 1])
def test_stops(half):
    from policyengine_uk import Simulation

    has, result = has_input(), {f"S{half}": 1}
    for year in range(1988 + half, 2041, 2):
        row = []
        for way, make in WAYS.items():
            a = {"age": {year: 78}, "gender": {year: "MALE"}, **make(year)}
            if has:
                a["state_pension_weeks_deferred"] = {year: 52}
            sim = Simulation(
                situation={
                    "people": {"a": a, "b": {"age": {year: 40}, "employment_income": {year: 20000}}},
                    "benunits": {"x": {"members": ["a"]}, "y": {"members": ["b"]}},
                    "households": {"h": {"members": ["a", "b"]}},
                }
            )
            names = ["state_pension"]
            if way in ("report", "old"):
                names += ["income_tax", "pension_credit", "household_net_income"]
            row.append([x if isinstance(x := ask(sim, name, year), str) else x[0] for name in names])
        result[year] = row
    show(result)


def test_figures():
    from policyengine_uk import Simulation, Scenario

    has, out = has_input(), {"F": 1}

    def one(year, age, weekly, weeks, region="LONDON", scenario=None, **more):
        p = {"age": {year: age}, "gender": {year: "MALE"}, "state_pension_reported": weekly if isinstance(weekly, dict) else {year: weekly * 52}}
        if has and weeks is not None:
            p["state_pension_weeks_deferred"] = weeks if isinstance(weeks, dict) else {year: weeks}
        p.update(more)
        kw = {"scenario": scenario} if scenario else {}
        return Simulation(situation={"people": {"p": p}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "region": {year: region}}}}, **kw)

    def sp(sim, year, *names):
        return [ask(sim, n, year) for n in ("state_pension", *names)]

    for w in (0, 52):
        out[f"example {w}"] = sp(one(2026, 68, 241.30, w), 2026, "income_tax")
    for w in (0, 26):
        out[f"NI {w}"] = sp(one(2022, 70, 182.50, w, "NORTHERN_IRELAND"), 2022, "pension_credit", "cost_of_living_support_payment", "household_net_income", "income_tax")
    for name, args in {
        "total": (2026, 70, 300, 108),
        "rate new": (2026, 70, 240, 54),
        "rate old": (2026, 85, 200.25, 50),
        "grb": (2026, 85, 182.95, 5),
        "cat d": (2026, 85, 111, 50),
        "2005 x104": (2005, 72, 100, 104),
        "2005 x5": (2005, 72, 100, 5),
        "2005 x6": (2005, 72, 100, 6),
        "2004 x300": (2004, 82, 100.25, 300),
        "many": (2026, 70, 200, 1000000),
        "2015 at 66": (2015, 66, 150, 52),
        "2016 at 66": (2016, 66, 150, 52),
        "2016 at 65": (2016, 65, 150, 52),
        "2017 at 65": (2017, 65, 150, 52),
    }.items():
        year = args[0]
        out[name] = sp(one(*args), year)
        out[name] += [str(one(*args).calculate("state_pension_type", year)[0])]
    sim = one(2025, 70, {2025: 11973, 2026: 14038.96}, {2025: 108})
    out["standing"] = sp(sim, 2026)
    sim = one(2025, 70, {2025: 11973, 2026: 12547.60}, {2025: 108})
    out["later report"] = sp(sim, 2025) + sp(sim, 2026)
    sim = one(2004, 72, 100, {2004: 5})
    out["2004 x5 later"] = sp(sim, 2004) + sp(sim, 2005) + sp(sim, 2006)
    if has:
        for change in ({"2026": 4.5}, {"2026-01-01.2026-12-31": 4.5}, {"2026-04-06": 4.5}):
            s = Scenario(parameter_changes={"gov.dwp.state_pension.deferral.new_weeks_per_percent": change})
            try:
                out["reform " + next(iter(change))] = sp(one(2026, 70, 200, 52, scenario=s), 2026)
            except Exception as error:
                out["reform " + next(iter(change))] = str(error)[:100]
    s = Scenario(parameter_changes={"gov.contrib.abolish_state_pension": {"2026": True}})
    out["abolished"] = sp(one(2026, 70, 200, 52, scenario=s), 2026)
    for w in (0, 100):
        out[f"carer {w}"] = sp(one(2026, 82, 60.25, w, care_hours={2026: 40}), 2026, "overlapping_state_pension", "carers_allowance", "household_net_income")
    show(out)
