"""Throwaway table for a reading of #3291. Not for merging."""
import hashlib, json, random
from collections import Counter
import pytest
from policyengine_uk import Simulation

CONF = "uc_is_in_pregnancy_or_post_confinement_period"
FACTS = {"lifetime_isa_withdrawals": 0, "lifetime_isa_withdrawals_towards_first_home": 0, "best_start_pregnancy_weeks": 0,
         "best_start_foods_pregnancy_paid_weeks": 0, CONF: False}
BABIES = "best_start_expected_babies"
OUT = ["lifetime_isa_withdrawal_charge", "best_start_pregnancy_and_baby_payment", "best_start_foods", "universal_credit",
       "scottish_child_payment", "council_tax_benefit", "housing_benefit", "pension_credit", "benefit_cap_reduction",
       "cost_of_living_support_payment", "targeted_childcare_entitlement", "uc_earned_income", "household_benefits", "household_tax", "household_net_income"]
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND", "NORTH_WEST", "WALES"]
N = 30


def draw(y, mode, seed=52000, n=N, facts=True):
    """mode: blank = facts entered for y only, by those who have one; carried = entered again for every later year;
    law = later years entered as nothing, but the UC pregnancy goes on in 2020 and 2021; none = no facts."""
    r = random.Random(seed + y)
    people, units, homes = {}, {}, {}
    later = range(y + 1, 2031)

    def put(row, name, value, default):
        if mode == "none":
            return
        if mode == "blank":
            if value != default:
                row[name] = {y: value}
            return
        d = {y: value}
        for z in later:
            keep = mode == "carried" or (name == CONF and z in (2020, 2021))
            d[z] = value if keep else default
        row[name] = d

    for h in range(n):
        members = []
        for f in range(r.choice([1, 1, 1, 2])):
            mine = []
            for a in range(r.choice([1, 2, 2])):
                k = f"p{h}_{f}_{a}"
                kind = r.choice(["se", "se", "se", "emp", "none"])
                p = people[k] = {
                    "age": {y: r.choice([17, 18, 19, 22, 25, 30, 38, 39, 40, 59, 60, 67, 81])},
                    "self_employment_income": {y: r.choice([-2000, 0, 0.01, 4000, 7000, 9000, 16000, 30000]) if kind == "se" else 0},
                    "employment_income": {y: r.choice([5000, 10000, 18000, 45000]) if kind == "emp" else 0},
                    "hours_worked": {y: r.choice([0, 800, 1900]) if kind != "none" else 0},
                }
                if kind == "se" and r.random() < 0.7:
                    p["employment_status"] = {y: "FT_SELF_EMPLOYED"}
                w = r.choice([0, 0, 1000, 8000, 20000])
                put(p, "lifetime_isa_withdrawals", w, 0)
                put(p, "lifetime_isa_withdrawals_towards_first_home", r.choice([0, 0, w]), 0)
                put(p, "best_start_pregnancy_weeks", r.choice([0, 24, 25, 30]) if a == 0 else 0, 0)
                put(p, "best_start_foods_pregnancy_paid_weeks", r.choice([0, 0, 16, 28]) if a == 0 else 0, 0)
                put(p, CONF, a == 0 and r.random() < 0.6, False)
                mine.append(k)
            for c in range(r.choice([0, 0, 1, 2])):
                k = f"c{h}_{f}_{c}"
                people[k] = {"age": {y: r.choice([0, 2, 4, 8, 13, 15])}, "childcare_expenses": {y: r.choice([0, 0, 3000])}}
                for name, d in FACTS.items():
                    put(people[k], name, d, d)
                mine.append(k)
            u = units[f"b{h}_{f}"] = {"members": mine, "would_claim_uc": {y: r.random() < 0.9}}
            put(u, BABIES, r.choice([1, 1, 2]), 1)
            members += mine
        homes[f"h{h}"] = {"members": members, "region": {y: r.choice(REGIONS)}, "council_tax": {y: r.choice([0, 1000, 1500, 2200])}, "rent": {y: r.choice([0, 6000, 9600])}}
    return {"people": people, "benunits": units, "households": homes}


def table(sim, years):
    return {f"{z}|{o}": [int(round(float(x) * 100)) for x in sim.calculate(o, z, map_to="household")] for z in years for o in OUT}


def dig(t):
    return hashlib.sha256(json.dumps(t, sort_keys=True).encode()).hexdigest()[:10]


@pytest.mark.parametrize("y", range(2018, 2028))
def test_draw(y):
    years = sorted({y, y + 1, y + 2, y + 3} | {z for z in (2020, 2021, 2022, 2023) if z > y})
    kw = {"reform": {"gov.dwp.universal_credit.means_test.reduction_rate": {f"{y}-01-01.2100-12-31": 0.4}}} if y == 2027 else {}
    b, c, l = (table(Simulation(situation=draw(y, m), **kw), years) for m in ("blank", "carried", "law"))
    none = table(Simulation(situation=draw(y, "none", seed=61000), **kw), years)
    here = table(Simulation(situation=draw(y, "none", seed=61000), **kw), years[::-1])
    far, diff, moved, homes, zz = [], Counter(), Counter(), set(), Counter()
    for k in b:
        z, o = k.split("|")
        for h, (x, m, w) in enumerate(zip(b[k], c[k], l[k])):
            if x != w:
                diff[o] += 1
            if x != m:
                moved[z] += 1
                homes.add(h)
            if abs(x - w) > abs(m - w) + 1:
                far.append((h, z, o, m, x, w))
    pytest.fail(f"D{y} blank {dig(b)} carried {dig(c)} law {dig(l)} none {dig(none)} back {dig(none)==dig(here)} | blank-v-law {sum(diff.values())} | homes moved v carried {len(homes)} by year {dict(moved)} | further {len(far)} {far[:4]}", pytrace=False)


def named(region, folk, rent, ct, y, flag=None):
    people = {}
    for i, p in enumerate(folk):
        q = {"age": {y: p["age"]}}
        if "se" in p:
            q.update(self_employment_income={y: p["se"]}, hours_worked={y: 1900}, employment_status={y: "FT_SELF_EMPLOYED"})
            if flag:
                q[CONF] = flag
        if "emp" in p:
            q.update(employment_income={y: p["emp"]}, hours_worked={y: 1820})
        people[f"p{i}"] = q
    m = list(people)
    return {"people": people, "benunits": {"b": {"members": m, "would_claim_uc": {y: True}}},
            "households": {"h": {"members": m, "region": {y: region}, "rent": {y: rent}, "council_tax": {y: ct}}}}


TRADER = ("WALES", [dict(age=30, se=4000)], 6000, 1500)
COUPLE = ("WALES", [dict(age=30, se=-1000), dict(age=30, emp=10000)], 9600, 1500)
T40 = ("WALES", [dict(age=40, se=7000)], 6000, 1500)
SHOW = ["universal_credit", "council_tax_benefit", "household_net_income"]


def show(sim, z):
    return "/".join(f"{sim.calculate(o, z, map_to='household')[0]:.2f}" for o in SHOW)


@pytest.mark.parametrize("name", ["TRADER", "COUPLE", "T40"])
def test_named(name):
    home = globals()[name]
    pytest.fail(f"N {name} no entry " + " ".join(f"{y}:{show(Simulation(situation=named(*home, y)), y)}" for y in (2019, 2020, 2021, 2022)), pytrace=False)


@pytest.mark.parametrize("e", [2018, 2019, 2020, 2021])
def test_entry(e):
    lines = []
    for lab, flag in (("one", {e: True}), ("law", {**{e: True}, **{z: z in (2020, 2021) for z in range(e + 1, 2026)}})):
        for nation in ("WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON"):
            home = (nation, *T40[1:])
            years = range(e, 2025)
            fwd = Simulation(situation=named(*home, e, flag))
            a = [show(fwd, z) for z in years]
            back = Simulation(situation=named(*home, e, flag))
            b = [show(back, z) for z in reversed(years)][::-1]
            copy = Simulation(situation=named(*home, e, flag))
            copy.calculate("universal_credit", 2023)
            copy = copy.get_branch("x").clone()
            c = [show(copy, z) for z in years]
            lines.append(f"E{e} {lab} {nation[:5]} same order {a == b} branch {a == c} " + (" ".join(f"{z}:{v}" for z, v in zip(years, a)) if nation == "WALES" else dig(a)))
    pytest.fail("\n".join(lines), pytrace=False)
