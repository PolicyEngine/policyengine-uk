import itertools
import numpy as np, pytest
from policyengine_uk import Simulation

A = "additional_residential_property_purchased"
N = "non_residential_property_purchased"
T = ["stamp_duty_land_tax", "land_and_buildings_transaction_tax", "land_transaction_tax"]


def sit(homes):
    regions = {}
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (region, inputs) in enumerate(homes):
        s["people"][f"p{i}"] = {"age": {2026: 40}}
        s["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        s["households"][f"h{i}"] = {"members": [f"p{i}"], "region": {2025: region}, "rent": {2025: 0}, **inputs}
    return s


LINES = []


def show(tag, x):
    LINES.append(f"CE {tag} {x}")


def tell():
    lines, LINES[:] = LINES[:], []
    raise AssertionError("\n".join(["", *lines]))


def tax(s, y):
    return [round(float(v), 2) for v in sum(np.asarray(s.calculate(t, y), dtype=float) for t in T)]


def attempt(f):
    try:
        return f()
    except ValueError as e:
        return "ValueError: " + str(e)[:160]


def test_reviewer():
    r = attempt(lambda: tax(Simulation(situation=sit([("LONDON", {A: {"2026-06": 300000}}), ("LONDON", {A: {"2025": 200000, "2026": 200000}})])), 2026))
    show("reviewer mixed", r)
    assert "2026 for a purchase from April 2026" in r
    r = tax(Simulation(situation=sit([("LONDON", {A: {"2026": 300000}}), ("LONDON", {A: {"2025": 200000, "2026": 200000}})])), 2026)
    show("reviewer corrected", r)
    assert r == [20000, 11500]
    for name, v, z in [("property_purchased", True, False), (A, 300000, 0), (N, 400000, 0)]:
        for ys in itertools.chain([()], [("2025",), ("2026",), ("2025", "2026"), ("2025", "2026", "2027", "2028")]):
            r = attempt(lambda: tax(Simulation(situation=sit([("LONDON", {name: {**{y: z for y in ys}, "2026-06": v}})])), 2028))
            show(f"single {name} {ys}", r)
            assert "ValueError" in r
    s = Simulation(situation=sit([("LONDON", {A: {"2026": 300000, "2027": 200000}})]))
    assert tax(s, 2026) == [20000]
    s.set_input(A, "2026-06", [400000])
    for y in (2025, 2026, 2027, 2028):
        r = attempt(lambda: tax(s, y))
        show(f"after June added {y}", r)
        assert "ValueError" in r


@pytest.mark.parametrize("region,want", [("LONDON", 20000), ("SCOTLAND", 28600), ("WALES", 19950), ("NORTHERN_IRELAND", 20000)])
def test_nations(region, want):
    s = Simulation(situation=sit([(region, {A: {"2026": 300000}}), ("LONDON", {})]))
    r = {y: tax(s, y) for y in (2028, 2027, 2026, 2025)}
    show(region, r)
    assert r == {2028: [0, 0], 2027: [0, 0], 2026: [want, 0], 2025: [0, 0]}


PERIODS = ["2026-01", "year:2026", "year:2026-01", "2026-01-01", "day:2026-01-01:10", "month:2026-01:3", "month:2026-01:12", "month:2026-01:24", "month:2026-05:12", "2025-12", "2027-03", "2027-04", "day:2026-06-15", "2026-06-15", "year:2026:2", "month:2025-06:24"]


def test_periods():
    LINES.clear()
    for p in PERIODS:
      show(f"period {p}", attempt(lambda: {y: tax(Simulation(situation=sit([("LONDON", {A: {p: 300000}})])), y)[0] for y in (2025, 2026, 2027, 2028)}))
    tell()


def test_other_routes():
    LINES.clear()
    r = {}
    s = Simulation(situation=sit([("LONDON", {A: 300000})]))
    r["no year"] = {y: tax(s, y) for y in (2025, 2026)}
    s = Simulation(situation=sit([("LONDON", {A: {"2026-06": 300000}})])) if False else Simulation(situation=sit([("LONDON", {A: {"2026": 300000}})]))
    r["month read"] = [float(s.calculate(A, "2026-06")[0]), float(s.calculate(A, "2027-06")[0]), float(s.calculate("stamp_duty_land_tax", "2027-06")[0])]
    s.set_input(A, 2027, [0]); r["zero 2027"] = [tax(s, y) for y in (2026, 2027, 2028)]
    s.set_input(A, 2027, [-5]); r["negative"] = [tax(s, y) for y in (2026, 2027, 2028)]
    s = Simulation(situation=sit([("LONDON", {A: {"2026": 300000}})]))
    s.neutralize = None
    from policyengine_core.reforms import Reform

    class none(Reform):
        def apply(self):
            self.neutralize_variable(A)

    s = Simulation(situation=sit([("LONDON", {A: {"2026": 300000}})]), reform=none)
    r["neutralised"] = [tax(s, y) for y in (2026, 2027)] + [tax(s.baseline, y) for y in (2026, 2027)]
    r["neutralised june"] = attempt(lambda: [tax(Simulation(situation=sit([("LONDON", {A: {"2026-06": 300000}})]), reform=none), y) for y in (2026, 2027)])
    lisa = {"property_purchased": {"2026": True}, "main_residence_value": {"2026": 300000}, "main_residential_property_purchased_is_first_home": {"2026": True}, "main_residential_property_purchased_with_mortgage": {"2026": True}}
    for age in (40, 59):
        h = sit([("LONDON", lisa)])
        h["people"]["p0"].update({"age": {2026: age, 2027: age + 1, 2028: age + 2}, "lifetime_isa_withdrawals": {2026: 10000}, "lifetime_isa_withdrawals_towards_first_home": {2026: 10000}, "lifetime_isa_first_time_buyer": {2026: True}, "lifetime_isa_months_since_first_payment": {2026: 24}})
        s = Simulation(situation=h)
        r[f"lisa {age}"] = [float(s.calculate("lifetime_isa_withdrawal_charge", y)[0]) for y in (2026, 2027, 2028, 2035)]
        s.set_input("lifetime_isa_withdrawals", 2027, [0])
        r[f"lisa {age} reset"] = [float(s.calculate("lifetime_isa_withdrawal_charge", y)[0]) for y in (2026, 2027, 2028)]
    import policyengine_uk
    s = Simulation(situation=sit([("LONDON", {A: {"2026": 300000}})]))
    try:
        s.calculate("no_such_variable", 2026)
    except Exception as e:
        r["missing"] = type(e).__name__
    s = Simulation(situation=sit([("LONDON", {A: {"2026": 300000}}), ("LONDON", {A: {"2027": 200000}})]))
    r["two homes other years"] = [tax(s, y) for y in (2025, 2026, 2027, 2028)]
    for k, v in r.items():
        show(k, v)
    tell()


