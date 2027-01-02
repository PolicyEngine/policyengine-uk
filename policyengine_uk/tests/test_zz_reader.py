import copy
import pytest
from policyengine_uk import Simulation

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
X = ap(2024, {2024: 66}, "NEW")
ADULT = {"age": {2025: 40}}
KID = {"age": {2025: 9}}
OLDX = {"private_pension_income": {2025: 16000}}
H = lambda r, c, kind, a=50, **m: one({"age": {r: 65 if kind == "NEW" else 64, c: c - r + (65 if kind == "NEW" else 64)}, **rep(r, a * 52), **split(r, 0, a, kind), **m})
REAL = {"age": {2015: 64, 2016: 65}, "date_of_birth": {2015: 19501101, 2016: 19501101}, **rep(2015, (0.3531 * 115.95 + 92.95) * 52), **split(2015, 0.3531, 92.95, "BASIC")}
PT = {
    "alone": ([one(X)], 2025), "adult": ([one(X), one(ADULT)], 2025), "adultfirst": ([one(ADULT), one(X)], 2025),
    "family": ([one(X), one(ADULT, KID)], 2025), "adult24": ([one(X), one({"age": {2024: 39, 2025: 40}})], 2025),
    "adultonly24": ([one(X), one({"age": {2024: 39}})], 2025), "noage": ([one(X), one({"employment_income": {2025: 20000}})], 2025),
    "two": ([one(X), one({"age": {2025: 70}, **rep(2025, 11973)})], 2025),
    "xdob": ([one({**X, "date_of_birth": {2024: 19580601}}), one(ADULT)], 2025),
    "xfull": ([one({**X, "age": {2024: 66, 2025: 67}}), one(ADULT)], 2025),
    "xpp": ([one({**X, **OLDX}), one(ADULT)], 2025), "xppalone": ([one({**X, **OLDX})], 2025),
    "x3": ([one(ap(2023, {2023: 67}, "NEW")), one(ADULT)], 2025), "x3alone": ([one(ap(2023, {2023: 67}, "NEW"))], 2025),
    "first": ([H(2024, 2025, "NEW", **OLDX)], 2025), "real": ([one({**REAL, "private_pension_income": {2016: 16000}})], 2016),
    "first16": ([H(2015, 2016, "BASIC", date_of_birth={2015: 19501101, 2016: 19501101}, private_pension_income={2016: 16000})], 2016),
    "woman": ([one({"age": {2014: 61, 2015: 62}, "gender": {2014: "FEMALE", 2015: "FEMALE"}, "date_of_birth": {2014: 19521001 - 0, 2015: 19521001}, **rep(2014, 2600), **split(2014, 0, 50, "BASIC")})], 2015),
    "woman16": ([one({"age": {2015: 62, 2016: 63}, "gender": {2015: "FEMALE", 2016: "FEMALE"}, "date_of_birth": {2015: 19530101, 2016: 19530101}, **rep(2015, 2600), **split(2015, 0, 50, "BASIC")})], 2016),
    "kid24": ([one({"age": {2024: 70}}, {"age": {2024: 7}, "pension_credit_child_lives_away": {2024: True}})], 2024),
    "kid24b": ([one({"age": {2024: 70}}, {"age": {2024: 7}, "pension_credit_child_lives_away": {2024: True}, "child_benefit": {2024: 0}})], 2024),
}


def test_cases():
    items = []
    for name, (hs, year) in PT.items():
        for v in ("state_pension", "household_net_income"):
            g = get(hs, year, v)
            items.append(f"{name}{'' if v == 'state_pension' else '$'}=" + (g if isinstance(g, str) else "/".join(f"{x:.2f}" for x in g)))
    raise AssertionError("\n".join(show("D", items)))
