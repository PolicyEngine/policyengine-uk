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
    "alone": ([one(X)], 2025), "partnernoage": ([one(X, {"employment_income": {2025: 20000}})], 2025),
    "partnerfirst": ([one({"employment_income": {2025: 20000}}, X)], 2025),
    "partnerempty": ([one(X, {})], 2025), "partner23": ([one(X, {"age": {2023: 60}})], 2025), "partner24": ([one(X, {"age": {2024: 60}})], 2025),
    "partner24sp": ([one(X, ap(2024, {2024: 70}, "NEW"))], 2025), "kidnoage": ([one(X, {"is_child": {2025: True}})], 2025),
    "x2age67": ([one(ap(2024, {2024: 67}, "NEW"), {})], 2025), "x23age67": ([one(ap(2023, {2023: 67}, "NEW"), {})], 2025),
    "xbig": ([one(ap(2024, {2024: 66}, "NEW", 120, private_pension_income={2025: 16000}), {})], 2025),
    "xbigalone": ([one(ap(2024, {2024: 66}, "NEW", 120, private_pension_income={2025: 16000}))], 2025),
    "adult": ([one(X), one({"age": {2025: 40}})], 2025),
    "first": ([one(ap(2024, {2024: 65, 2025: 66}, "NEW"))], 2025),
    "first16": ([one(ap(2015, {2015: 64, 2016: 65}, "BASIC", date_of_birth={2015: 19501101, 2016: 19501101}))], 2016),
    "first17": ([one(ap(2015, {2017: 66}, "BASIC", date_of_birth={2017: 19501101}))], 2017),
    "first17b": ([one(ap(2015, {2015: 64, 2017: 66}, "BASIC"))], 2017),
    "age23": ([one(ap(2024, {2023: 72}, "BASIC"))], 2025), "age25": ([one({"age": {2025: 81}, **rep(2024, 117)})], 2026), "age26": ([one({"age": {2026: 81}, **rep(2024, 117)})], 2026),
}


def test_cases():
    items = []
    for name, (hs, year) in PT.items():
        for v in ("state_pension", "household_net_income"):
            g = get(hs, year, v)
            items.append(f"{name}{'' if v == 'state_pension' else '$'}=" + (g if isinstance(g, str) else "/".join(f"{x:.2f}" for x in g)))
    raise AssertionError("\n".join(show("D", items)))
