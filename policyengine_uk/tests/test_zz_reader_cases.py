"""Single households worked out by hand."""
import warnings
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_reader import build, get, show

pytestmark = [pytest.mark.usefixtures("cloned_uk_tax_benefit_system"), pytest.mark.filterwarnings("ignore")]


def one(*people, **k):
    return {"people": list(people), **k}


def split(y, share, addon, kind):
    return {"state_pension_flat_share": {y: share}, "state_pension_addon_weekly_base": {y: addon}, "state_pension_split_type": {y: kind}}


def rep(y, amount):
    return {"state_pension_reported": {y: amount}}


AP = {"age": {2026: 78}, **rep(2025, 2600), **split(2025, 0, 50, "BASIC")}
F25 = {"age": {2025: 70}, **rep(2025, 11973)}
PT = {
    "pt1": ([one({"age": {2026: 78}, **rep(2025, 2600), **split(2025, 0, 50, "BASIC")})], 2026),
    "pt1new": ([one({"age": {2026: 72}, **rep(2025, (115.125 + 25) * 52), **split(2025, 0.5, 25, "NEW")})], 2026),
    "pt1mix": ([one(AP, {"age": {2025: 70, 2026: 71}, **rep(2025, 11973)}), one({"age": {2024: 81}, **rep(2024, 169.75 * 52)}), one(AP)], 2026),
    "pt1mixR": ([one(AP), one({"age": {2024: 81}, **rep(2024, 169.75 * 52)}), one({"age": {2025: 70, 2026: 71}, **rep(2025, 11973)}, AP)], 2026),
    "three": ([one({"age": {2026: 90}, **rep(2023, 156.45 * 52)}), one({"age": {2026: 72}, **rep(2024, 11502.4)}), one({"age": {2026: 79}, **rep(2025, 226.45 * 52)})], 2026),
    "threehome": ([one({"age": {2026: 90}, **rep(2023, 156.45 * 52)}, {"age": {2026: 72}, **rep(2024, 11502.4)}, {"age": {2026: 79}, **rep(2025, 226.45 * 52)})], 2026),
    "r1990": ([one({"age": {2015: 92}, **rep(1990, 46.90 * 52)})], 2015),
    "r1995": ([one({"age": {1995: 66, 2026: 97}, **rep(1995, 58.85 * 52)})], 2026),
    "r1995sp": ([one({"age": {2015: 86}, **rep(1995, 75.5 * 26), **split(1995, 0.5, 0, "BASIC")}), one(F25)], 2015),
    "pt4": ([one({"age": {2025: 74}, "date_of_birth": {2024: 19510101}, **rep(2024, 2600), **split(2024, 0, 50, "BASIC")})], 2025),
    "pt4nosplit": ([one({"age": {2025: 74}, "date_of_birth": {2024: 19510101}, **rep(2024, 219.5 * 52)})], 2025),
    "wk2015": ([one({"age": {2026: 86}, **rep(2015, 6029.4 + 13), "state_pension_weeks_deferred": {2015: 400}})], 2026),
    "wk2025": ([one({**F25, "state_pension_weeks_deferred": {2025: 52}}), one({"age": {2026: 70}})], 2026),
    "wk2024r2025w": ([one({"age": {2024: 70}, **rep(2024, 11502.4), "state_pension_weeks_deferred": {2025: 52}})], 2026),
    "wkpartner": ([one({**F25, "state_pension_weeks_deferred": {2025: 52}}, {"age": {2025: 70}, **rep(2026, 9000)})], 2026),
    "wkolder": ([one({"age": {2026: 72}, **rep(2025, 11973), "state_pension_weeks_deferred": {2023: 52}})], 2026),
    "row1": ([one(F25)], 2026), "row3": ([one({"age": {2009: 70, 2026: 87}, **rep(2009, 4953)})], 2026),
    "row4": ([one({"age": {2026: 82}, **rep(2025, 273)})], 2026),
    "row5": ([one({"age": {2024: 78}, **rep(2024, 2600), **split(2024, 0, 50, "BASIC")})], 2025),
    "row6": ([one({"age": {2015: 75}, **rep(2015, 6029.4), "state_pension_weeks_deferred": {2015: 400}})], 2016),
    "row8": ([one({"age": {1994: 65, 2015: 86}, **rep(1994, 2982.2)})], 2015),
    "zero": ([one({"age": {2025: 70}, "state_pension_reported": {2025: 11973, 2026: 0}})], 2026),
    "zeroself": ([one({"age": {2025: 70}, "state_pension_reported": {2025: 0, 2026: 12547.6}})], 2026),
    "incdef": ([one({"age": {2025: 78}, **rep(2025, 176.45 * 52 + 520), "state_pension_increase_in_payment": {2025: 520, 2026: -1}})], 2026),
    "incno": ([one({"age": {2025: 78}, **rep(2025, 176.45 * 52 + 520), "state_pension_increase_in_payment": {2025: 520}})], 2026),
    "inc0": ([one({"age": {2025: 78}, **rep(2025, 176.45 * 52 + 520), "state_pension_increase_in_payment": {2025: 520, 2026: 0}})], 2026),
    "dob0": ([one({"age": {2026: 82}, "date_of_birth": {2025: 0, 2026: 0}, **rep(2025, 9188.4)})], 2026),
    "wk0": ([one({**F25, "state_pension_weeks_deferred": {2025: 52, 2026: 0}})], 2026),
    "spdef": ([one({"age": {2025: 78}, **rep(2025, 226.45 * 52), **split(2025, 0, 0, "NOT_SUPPLIED")})], 2026),
    "spnone": ([one({"age": {2025: 78}, **rep(2025, 226.45 * 52), **split(2025, 0, 0, "NONE")})], 2026),
    "sp26def": ([one({"age": {2025: 78}, **rep(2025, 2600), "state_pension_flat_share": {2025: 0, 2026: 0}, "state_pension_addon_weekly_base": {2025: 50, 2026: 0}, "state_pension_split_type": {2025: "BASIC", 2026: "NOT_SUPPLIED"}})], 2026),
    "months6": ([one({"age": {2024: 73, 2025: 74}, "months_since_last_birthday": {2024: 6, 2025: 6}, **rep(2024, 2600), **split(2024, 0, 50, "BASIC")})], 2025),
    "months6no": ([one({"age": {2024: 73, 2025: 74}, **rep(2024, 2600), **split(2024, 0, 50, "BASIC")})], 2025),
    "q1": ([one({"age": {2025: 81}, **rep(2024, 117)})], 2026),
    "q1b": ([one({"age": {2024: 80, 2025: 81, 2026: 82}, **rep(2024, 117)})], 2026),
    "q1c": ([one({"age": {2026: 82}, **rep(2024, 117)})], 2026),
    "q2": ([one({"age": {2016: 66}, **rep(2015, 2600), **split(2015, 0, 50, "BASIC")})], 2017),
    "q2b": ([one({"age": {2015: 65, 2017: 67}, **rep(2015, 2600), **split(2015, 0, 50, "BASIC")})], 2017),
    "q3": ([one({"age": {2026: 75}, **rep(2015, 2600), **split(2015, 0, 50, "BASIC")})], 2026),
    "frac": ([one({"age": {2024: 73.55, 2025: 74.55}, **rep(2024, 2600), **split(2024, 0, 50, "BASIC")})], 2025),
    "fracage": ([one({"age": {2026: 82.5}, **rep(2025, 9188.4)})], 2026),
    "comp": ([one({"age": {2026: 80}, **rep(2025, 9175.4), "basic_state_pension": {2026: 9000}})], 2026),
    "comp25": ([one({"age": {2026: 79}, **rep(2025, 9175.4), "basic_state_pension": {2025: 9000}})], 2026),
    "type25": ([one({"age": {2025: 70}, **rep(2025, 230.25 * 52), "state_pension_type": {2025: "BASIC"}})], 2026),
    "month": ([one({"age": {2025: 70}, "state_pension_reported": {"2025-05": 997.75}})], 2026),
    "later": ([one({"age": {2025: 70}, **rep(2026, 9000)})], 2025),
    "badshare": ([one({**F25, **split(2025, 1.5, 0, "NEW")})], 2026),
    "badaddon": ([one({**F25, **split(2025, 1, -5, "NEW")})], 2026),
    "baddob": ([one({"age": {2026: 76}, "date_of_birth": {2025: 19500231}, **rep(2025, 9175.4)})], 2026),
    "dobclash": ([one({"age": {2026: 82}, "date_of_birth": {2025: 19500601}, **rep(2025, 9188.4)})], 2026),
    "dobclash25": ([one({"age": {2025: 81, 2026: 82}, "date_of_birth": {2025: 19500601}, **rep(2025, 9188.4)})], 2026),
    "dobclash24": ([one({"age": {2024: 80, 2026: 82}, "date_of_birth": {2024: 19500601}, **rep(2025, 9188.4)})], 2026),
    "noage": ([one({"date_of_birth": {2025: 19440601}, **rep(2025, 9188.4)})], 2026),
    "neg": ([one({"age": {2025: 70}, **rep(2025, -100)})], 2026),
    "negsp": ([one({"age": {2025: 70}, **rep(2025, -100), **split(2025, 0, 0, "NEW")})], 2026),
    "half": ([one({"age": {2024: 78}, **rep(2024, 2600), "state_pension_addon_weekly_base": {2024: 50}})], 2025),
    "young": ([one({"age": {2025: 60, 2026: 61}, **rep(2025, 9000)})], 2026),
}


def test_cases():
    items = []
    for name, (hs, year) in PT.items():
        g = get(hs, year)
        items.append(f"{name}=" + (g if isinstance(g, str) else "/".join(f"{x:.2f}" for x in g)))
    raise AssertionError("\n".join(show("C", items)))


def test_boundary():
    items = []
    for sex, line in (("MALE", 1951), ("FEMALE", 1953)):
        for day in (405, 406, 407):
            born = line * 10000 + day
            for kind, share, addon in (("BASIC", 0, 50), ("NEW", 0, 50), ("BASIC", 0.5, 25)):
                rate = 169.5 if kind == "BASIC" else 221.2
                for dates in ((2023,), (2024,), (2025,), (2026,), (2023, 2025), ()):
                    p = {"age": {y: y - line for y in range(2023, 2027)}, "gender": {y: sex for y in range(2023, 2027)},
                         **rep(2024, (share * rate + addon) * 52), **split(2024, share, addon, kind)}
                    if dates:
                        p["date_of_birth"] = {d: born for d in dates}
                    a, b = get([one(p)], 2025), get([one(p, {"age": {2026: 70, 2025: 69}})], 2026)
                    items.append("/".join(x[:60] if isinstance(x, str) else f"{x[0]:.0f}" for x in (a, b)))
        for d1, d2 in ((405, 406), (406, 405), (407, 405)):
            p = {"age": {y: y - line for y in range(2023, 2027)}, "gender": {y: sex for y in range(2023, 2027)},
                 "date_of_birth": {2023: line * 10000 + d1, 2025: line * 10000 + d2}, **rep(2024, 2600), **split(2024, 0, 50, "BASIC")}
            q = {k: v for k, v in p.items() if k != "date_of_birth"}
            for hs in ([one(p)], [one(p, q)], [one(q), one(p)]):
                x = get(hs, 2025)
                items.append("2d:" + (x[:60] if isinstance(x, str) else "/".join(f"{v:.0f}" for v in x)))
    raise AssertionError("\n".join(show("B", items)))


def test_pension_credit():
    items = []
    def pc(hs, y, name="guarantee_credit"):
        g = get(hs, y, name)
        return g if isinstance(g, str) else "/".join(f"{x:.2f}" for x in g)
    for y in (2023, 2024, 2025, 2026):
        hs = [one({"age": {y: 70}, "unclaimed_state_pension": {y: 5200}, "pension_credit_protected_weeks": {y: w}}) for w in (0, 1, 15, 16, 17, 52, 60)]
        items.append(f"prot{y}=" + pc(hs, y))
    for y in (2025, 2026):
        for n in ("ENGLAND", "NORTHERN_IRELAND", "SCOTLAND", "WALES"):
            kid = {"age": {y: 7}, "pension_credit_child_lives_away": {y: True}}
            kid0 = {"age": {y: 7}}
            old = {"age": {y: 79}, "unclaimed_state_pension": {y: 11440}, "pension_credit_lump_sum_pension": {y: 5200}}
            items.append(f"{n[:2]}{y}=" + pc([one({"age": {y: 70}}, kid, nation=n), one({"age": {y: 70}}, kid0, nation=n), one({"age": {y: 70}}, kid, kid0, nation=n), one(old, nation=n), one({**old, "age": {y: 70}}, nation=n)], y))
            items.append("net=" + pc([one({"age": {y: 70}}, kid, nation=n)], y, "household_net_income") + ":" + pc([one({"age": {y: 70}}, kid0, nation=n)], y, "household_net_income"))
    raise AssertionError("\n".join(show("P", items)))


def test_others():
    items = []
    def put(name, call):
        try:
            x = call()
            items.append(f"{name}=" + "/".join(f"{float(v):.2f}" for v in x))
        except Exception as e:
            items.append(f"{name}=STOP {type(e).__name__} {str(e)[:90]}")
    mixed = [one({"age": {2026: 90}, **rep(2023, 156.45 * 52)}, {"age": {2026: 72}, **rep(2024, 11502.4)}), one(AP, {"age": {2026: 40}, "employment_income": {2026: 30000}})]
    for v in ("marginal_tax_rate", "household_net_income", "pension_credit", "income_tax"):
        put(v, lambda: build(mixed, 2026).calculate(v, 2026))
    def seq(years):
        sim = build(mixed, 2026)
        return [x for y in years for x in sim.calculate("state_pension", y)]
    put("up", lambda: seq((2023, 2024, 2025, 2026, 2027)))
    put("down", lambda: seq((2027, 2026, 2025, 2024, 2023)))
    def axes():
        g = {"g": {"members": ["a", "b"]}}
        return Simulation(situation={"people": {"a": {"age": {2025: 70}, **rep(2025, 11973), "employment_income": {2026: None}}, "b": {"age": {2026: 82}, **rep(2024, 169.75 * 52)}}, "benunits": g, "households": g,
            "axes": [[{"name": "employment_income", "min": 0, "max": 20000, "count": 3, "period": 2026}]]}).calculate("state_pension", 2026)
    put("axes", axes)
    put("reform", lambda: build(mixed, 2026, reform={"gov.dwp.state_pension.basic_state_pension.amount": {"2026-01-01.2026-12-31": 200}}).calculate("state_pension", 2026))
    put("reform2", lambda: build(mixed, 2026, reform={"gov.dwp.state_pension.basic_state_pension.amount": {"2026-01-01.2027-12-31": 200}}).calculate("household_net_income", 2026))
    none = [one({"age": {2025: a, 2026: a + 1}, "employment_income": {2026: inc}}, nation=n) for a, inc, n in ((66, 0, "ENGLAND"), (80, 5000, "WALES"), (30, 20000, "SCOTLAND"), (70, -500, "NORTHERN_IRELAND"))]
    none += [one({"age": {2026: 80}, "basic_state_pension": {2026: 9000}, "state_pension_weeks_deferred": {2025: 52}}), one({"age": {2026: 80}, "state_pension": {2026: 9000}}), one({"age": {2026: 5}, "savings_interest_income": {2026: 400}}, {"age": {2026: 35}})]
    put("none", lambda: build(none, 2026).calculate("household_net_income", 2026))
    put("noneSP", lambda: build(none, 2026).calculate("state_pension", 2026))
    for i, h in enumerate(none):
        put(f"none{i}", lambda: build([h], 2026).calculate("household_net_income", 2026))
    def rebuilt(hs, y):
        import copy
        s = {"people": {}, "benunits": {}, "households": {}}
        for i, h in enumerate(hs):
            names = [f"p{i}_{j}" for j in range(len(h["people"]))]
            s["people"].update(zip(names, copy.deepcopy(h["people"])))
            s["benunits"][f"b{i}"] = {"members": names}
            s["households"][f"h{i}"] = {"members": names, "region": {y: "LONDON"}}
        sim = Simulation(situation={"people": {"one": {"age": {y: 35}}}}).clone(clone_tax_benefit_system=False)
        sim.build_from_situation(s)
        sim.input_variables = sim.get_known_variables()
        sim.calculated_periods = []
        return sim.calculate("state_pension", y)
    x = {"age": {2024: 66}, **rep(2024, 2600), **split(2024, 0, 50, "NEW")}
    z = {"age": {2023: 80, 2025: 82}, "date_of_birth": {2025: 19430601}, **rep(2024, 169.75 * 52)}
    for nm, hs in (("x", [one(x)]), ("xz", [one(x), one(z)]), ("zx", [one(z), one(x)])):
        put("plain_" + nm, lambda: build(hs, 2025).calculate("state_pension", 2025))
        put("rebuilt_" + nm, lambda: rebuilt(hs, 2025))
    raise AssertionError("\n".join(show("O", items)))
