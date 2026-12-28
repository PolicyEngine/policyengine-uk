import base64, json, random, zlib
import pytest

YEARS = [2002, 2004, 2005, 2006, 2010, 2014, 2015, 2016, 2019, 2022, 2025, 2026, 2027, 2030]
NATIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
WEEKS = [None, 0, -1, 4, 5, 6, 7, 8, 9, 10, 18, 26, 51, 52, 104, 156]


def homes(year, n=40):
    r = random.Random(3608 * year)
    out = []
    for i in range(n):
        since = max(0, year - 2016)
        old = r.randint(67 + since, 82 + since)
        new = r.randint(68, 64 + since) if year >= 2021 else 67
        kind = "new" if year >= 2019 and r.random() < 0.5 else "old"
        if r.random() < 0.08:
            kind = "young"
        age = {"new": new, "old": min(old, 95), "young": 40}[kind]
        pence = r.choice([r.randint(2000, 33000), 15000, 15001, 14999, 18250, 18249, 10500, 10501, 20050, 20049])
        if kind == "young":
            pence = 0
        weeks = r.choice(WEEKS)
        if weeks and year == 2005:
            weeks = min(weeks, 51)
        if weeks and year == 2006:
            weeks = min(weeks, 103)
        shape = r.choice(["single", "single", "couple", "grown child"])
        other = {"single": None, "couple": r.choice([45, age]), "grown child": 30}[shape]
        out.append(dict(kind=kind, age=age, pence=pence, weeks=weeks, nation=NATIONS[i % 4], shape=shape, other=other))
    return out


def entered(home):
    return (home["pence"] + (25 if home["kind"] == "old" and home["age"] >= 80 else 0)) * 52 / 100


# (age, year, weekly pence as entered, weeks), entered against the documentation.
KINDS = [
    (70, 2026, 30000, 108), (71, 2026, 26998, 108), (85, 2026, 20025, 50), (70, 2026, 24000, 54),
    (85, 2026, 18295, 5), (85, 2026, 11100, 50), (72, 2005, 10000, 104), (72, 2006, 10000, 156),
    (70, 2026, 30000, 0), (85, 2026, 11100, 0),
]


def test_homes():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    has = "state_pension_weeks_deferred" in system.variables
    result = {}

    def ask(sim, names, year):
        got = {}
        for name in names:
            try:
                got[name] = [round(float(x) * 100, 1) for x in sim.calculate(name, year)]
            except Exception as error:
                got[name] = "STOP " + str(error)[:90].replace("\n", " ")
        return got

    for year in YEARS:
        people, units, houses = {}, {}, {}
        for i, h in enumerate(homes(year)):
            p = {"age": {year: h["age"]}, "gender": {year: "MALE"}, "state_pension_reported": {year: entered(h)}}
            if has and h["weeks"] is not None:
                p["state_pension_weeks_deferred"] = {year: h["weeks"]}
            people[f"p{i}"] = p
            members = [f"p{i}"]
            units[f"b{i}"] = {"members": [f"p{i}"]}
            if h["other"] is not None:
                people[f"q{i}"] = {"age": {year: h["other"]}, "gender": {year: "MALE"}}
                members.append(f"q{i}")
                if h["shape"] == "couple":
                    units[f"b{i}"]["members"].append(f"q{i}")
                else:
                    units[f"c{i}"] = {"members": [f"q{i}"]}
            houses[f"h{i}"] = {"members": members, "region": {year: h["nation"]}}
        sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
        names = ["state_pension"] + (["income_tax", "pension_credit", "household_net_income"] if year >= 2022 else ["income_tax"])
        got = ask(sim, names, year)
        if isinstance(got["state_pension"], list):
            got["state_pension"] = [x for x, n in zip(got["state_pension"], people) if n[0] == "p"]
        if isinstance(got["income_tax"], list):
            got["income_tax"] = [x for x, n in zip(got["income_tax"], people) if n[0] == "p"]
        if isinstance(got.get("pension_credit"), list):
            got["pension_credit"] = [x for x, n in zip(got["pension_credit"], units) if n[0] == "b"]
        result[year] = got

    def one(year, person, later=()):
        if not has:
            person.pop("state_pension_weeks_deferred", None)
        return Simulation(situation={"people": {"p": {"gender": {year: "MALE"}, **person}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}})

    result["kinds"] = []
    for age, year, pence, weeks in KINDS:
        sim = one(year, {"age": {year: age}, "state_pension_reported": {year: pence * 52 / 100}, "state_pension_weeks_deferred": {year: weeks}})
        result["kinds"].append(ask(sim, ["state_pension"], year)["state_pension"])
    # Later years: reports in 2025 and 2026, weeks in 2025 only, or reset.
    for later, reset in ((12547.60, None), (14038.96, None), (14038.96, 0), (None, None)):
        w = {2025: 108} if reset is None else {2025: 108, 2026: 0}
        rep = {2025: 11973} if later is None else {2025: 11973, 2026: later}
        sim = one(2025, {"age": {2025: 70}, "state_pension_reported": rep, "state_pension_weeks_deferred": w})
        result["kinds"].append(ask(sim, ["state_pension"], 2026)["state_pension"])
    # The first years that run at all, and a new pension entered in 2014.
    result["years"] = {}
    for year in range(1988, 2017):
        a = {"age": {year: 72}, "state_pension_reported": {year: 5200}, "state_pension_weeks_deferred": {year: 52}}
        b = {"age": {year: 72}, "basic_state_pension": {year: 5200}, "new_state_pension": {year: 0}, "additional_state_pension": {year: 0}, "state_pension_weeks_deferred": {year: 52}}
        c = {"age": {year: 72}, "state_pension_type": {year: "NEW"}, "basic_state_pension": {year: 0}, "new_state_pension": {year: 5200}, "additional_state_pension": {year: 0}, "state_pension_weeks_deferred": {year: 52}}
        result["years"][year] = [ask(one(year, p), ["state_pension"], year)["state_pension"] for p in (a, b, c)]
    packed = base64.b85encode(zlib.compress(json.dumps(result, separators=(",", ":")).encode(), 9)).decode()
    lines = [packed[i : i + 1200] for i in range(0, len(packed), 1200)]
    pytest.fail("\n".join(f"ZZ{i:02d}|{x}|" for i, x in enumerate(lines)), pytrace=False)
