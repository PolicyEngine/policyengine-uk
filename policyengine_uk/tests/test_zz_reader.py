import copy
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_reader_gen import homes

pytestmark = [pytest.mark.usefixtures("cloned_uk_tax_benefit_system"), pytest.mark.filterwarnings("ignore")]


def build(hs, year, **options):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(hs):
        names = [f"p{i}_{j}" for j in range(len(h["people"]))]
        s["people"].update(zip(names, copy.deepcopy(h["people"])))
        s["benunits"][f"b{i}"] = {"members": names}
        s["households"][f"h{i}"] = {"members": names, "country": {year: h.get("nation", "ENGLAND")}}
    return Simulation(situation=s, **options)


def get(hs, year, name="state_pension", **options):
    try:
        return [float(x) for x in build(hs, year, **options).calculate(name, year)]
    except Exception as e:
        return f"STOP {type(e).__name__} {str(e)[:110]}"


def show(tag, items, width=330):
    lines, line = [], ""
    for item in items:
        if len(line) + len(item) > width:
            lines.append(line); line = ""
        line += item + ","
    lines.append(line)
    return [f"DIAG {tag}.{i} {x}" for i, x in enumerate(lines)]


@pytest.mark.parametrize("seed,year,fixed,mode", [(11, 2025, False, "first"), (12, 2026, False, "first"), (13, 2016, False, "first"), (14, 2015, False, "first"), (15, 2025, False, None), (16, 2026, True, None), (17, 2025, True, None), (18, 2016, False, None)])
def test_drawn(seed, year, fixed, mode):
    hs = homes(seed, 110, year, fixed, mode)
    law = [b["law"] for h in hs for b in h["truth"]]
    got = get(hs, year)
    if isinstance(got, str):
        raise AssertionError(f"DIAG A{seed}.0 {got}")
    raise AssertionError("\n".join(show(f"A{seed}", [str(round((a - b) * 100)) for a, b in zip(got, law)])))


def one(*people, **k):
    return {"people": list(people), **k}


def split(y, share, addon, kind):
    return {"state_pension_flat_share": {y: share}, "state_pension_addon_weekly_base": {y: addon}, "state_pension_split_type": {y: kind}}


def rep(y, amount):
    return {"state_pension_reported": {y: amount}}


def ap(r, ages, kind, amount=50, **more):
    return {"age": ages, **rep(r, amount * 52), **split(r, 0, amount, kind), **more}


Z = {"age": {2023: 80, 2025: 82}, "date_of_birth": {2025: 19430601}, **rep(2024, 169.75 * 52)}
W = {"age": {2023: 30, 2025: 32}, "date_of_birth": {2025: 19930601}}
W2 = {"age": {2023: 30}, "date_of_birth": {2025: 19930601}}
W3 = {"age": {2024: 31, 2025: 32}, "date_of_birth": {2025: 19930601}}
W4 = {"age": {2023: 30, 2025: 32}, "employment_income": {2025: 20000}}
X = ap(2024, {2024: 66}, "NEW")
PT = {
    "X": ([one(X)], 2025), "XZ": ([one(X), one(Z)], 2025), "XW": ([one(X), one(W)], 2025), "WX": ([one(W), one(X)], 2025),
    "XW2": ([one(X), one(W2)], 2025), "XW3": ([one(X), one(W3)], 2025), "XW4": ([one(X), one(W4)], 2025),
    "XfullW": ([one(ap(2024, {2024: 66, 2025: 67}, "NEW")), one(W)], 2025),
    "X150W": ([one(ap(2024, {2024: 66}, "NEW", 150)), one(W)], 2025),
    "XcoupleW": ([one(X, ap(2024, {2024: 67}, "NEW")), one(W)], 2025),
    "XB": ([one(ap(2016, {2016: 65}, "BASIC", gender={2016: "MALE", 2017: "MALE"})), one({"age": {2015: 30, 2017: 32}, "date_of_birth": {2017: 19850601}})], 2017),
    "XBalone": ([one(ap(2016, {2016: 65}, "BASIC"))], 2017),
    "h1": ([one(ap(2024, {2024: 65, 2025: 66}, "NEW"))], 2025),
    "h1d": ([one(ap(2024, {2024: 65, 2025: 66}, "NEW", date_of_birth={2024: 19590101, 2025: 19590101}))], 2025),
    "h1c": ([one(ap(2024, {2025: 66}, "NEW"))], 2025),
    "h1half": ([one({"age": {2024: 65, 2025: 66}, **rep(2024, (22.12 + 60) * 52), **split(2024, 0.1, 60, "NEW")})], 2025),
    "h1r24c24": ([one(ap(2024, {2024: 65}, "NEW"))], 2024),
    "h2": ([one(ap(2015, {2015: 64, 2017: 66}, "BASIC"))], 2017), "h2c": ([one(ap(2015, {2017: 66}, "BASIC"))], 2017),
    "h2d": ([one(ap(2015, {2015: 64, 2017: 66}, "BASIC", date_of_birth={2015: 19501101, 2017: 19501101}))], 2017),
    "h2d16": ([one(ap(2015, {2015: 64, 2016: 65}, "BASIC", date_of_birth={2015: 19501101, 2016: 19501101}))], 2016),
    "h2b15": ([one(ap(2014, {2014: 64, 2015: 65}, "BASIC"))], 2015), "h2b16": ([one(ap(2014, {2014: 64, 2016: 66}, "BASIC"))], 2016),
    "wk2003": ([one({"age": {2015: 85}, **rep(2003, 77.45 * 52), "state_pension_weeks_deferred": {2003: 104}})], 2015),
    "wk2006": ([one({"age": {2015: 75}, **rep(2006, 84.25 * 52), "state_pension_weeks_deferred": {2006: 104}})], 2015),
    "wkap": ([one({"age": {2026: 78}, **rep(2024, 219.5 * 52), "state_pension_weeks_deferred": {2024: 52}})], 2026),
    "catd": ([one({"age": {2026: 85}, **rep(2025, 9188.4), "state_pension_use_assessed_category_d": {2026: True}})], 2026),
    "rerep": ([one({"age": {2023: 79, 2026: 82}, "state_pension_reported": {2023: 9000, 2025: 9188.4}})], 2026),
    "midage": ([one({"age": {2025: 81}, **rep(2024, 117)})], 2026), "mid2": ([one(ap(2024, {2023: 72}, "BASIC"))], 2025),
    "gradonly": ([one({"age": {2024: 81, 2026: 83}, **rep(2024, 117)})], 2026),
    "midrec": ([one(ap(2023, {2024: 66}, "NEW"))], 2025),
    "fam": ([one({"age": {2024: 67, 2025: 68}, **rep(2024, 11502.4)}, W)], 2025),
}


def test_cases():
    items = []
    for name, (hs, year) in PT.items():
        g = get(hs, year)
        items.append(f"{name}=" + (g if isinstance(g, str) else "/".join(f"{x:.2f}" for x in g)))
    kid = {"age": {2024: 7}}
    for name, hs in {"kid24": [one({"age": {2024: 70}}, kid)], "kid26": [one({"age": {2026: 70}}, {"age": {2026: 7}})], "ap13560": [one(dict(age={2024: 78, 2025: 79}, **rep(2024, 7051.2)))]}.items():
        y = 2026 if name == "kid26" else 2025 if name == "ap13560" else 2024
        for v in ("household_net_income", "guarantee_credit", "child_benefit", "state_pension"):
            g = get(hs, y, v)
            items.append(f"{name}{v[:6]}=" + (g if isinstance(g, str) else "/".join(f"{x:.2f}" for x in g)))
    raise AssertionError("\n".join(show("C", items)))
