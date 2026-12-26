"""Throwaway: made-up households compared between two commits."""
import hashlib
import warnings
import numpy as np
import pytest
from policyengine_uk import Simulation

PREV = "tax_credits_previous_year_income"
NEW = {PREV, "tax_credits_relevant_income"}
N = 48
NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def draw(year, entries=False, seed=0, given=None):
    r = np.random.default_rng(year + 5000 * seed)
    e = np.random.default_rng(year + 999)
    people, units, homes, kinds = {}, {}, {}, []
    def put(d, k, v):
        d[k] = {year: v}
    for h in range(N):
        home, nation = [], NATIONS[h % 4]
        families = 2 if r.random() < 0.35 else 1
        for f in range(families):
            kind = r.choice(["single", "couple", "lone", "couple_kids", "pensioner"], p=[.1, .1, .35, .35, .1])
            if f == 1 and r.random() < 0.5:
                kind = "grown"
            members, u, tags = [], {}, [kind]
            adults = 2 if kind.startswith("couple") else 1
            for a in range(adults):
                p = {}
                age = {"pensioner": r.integers(67, 85), "grown": r.integers(18, 25)}.get(kind, r.integers(22, 62))
                put(p, "age", int(age))
                if kind == "pensioner":
                    put(p, "state_pension", float(r.integers(2000, 11000)))
                    put(p, "private_pension_income", float(r.integers(0, 12000)))
                else:
                    if r.random() < 0.8:
                        put(p, "employment_income", round(float(r.uniform(2000, 45000)), 2))
                        put(p, "hours_worked", float(r.choice([10, 16, 24, 30, 40])) * 52)
                    if r.random() < 0.15:
                        put(p, "self_employment_income", round(float(r.uniform(1000, 25000)), 2)); tags.append("self")
                    if r.random() < 0.1:
                        put(p, "trading_loss", round(float(r.uniform(500, 9000)), 2)); tags.append("loss")
                    if r.random() < 0.15:
                        put(p, "statutory_sick_pay", round(float(r.uniform(100, 3000)), 2)); tags.append("sick")
                    if r.random() < 0.08:
                        put(p, "statutory_maternity_pay", round(float(r.uniform(500, 7000)), 2)); tags.append("maternity")
                    if r.random() < 0.08:
                        put(p, "esa_income_reported", 3000.0)
                    if r.random() < 0.08:
                        put(p, "pip_dl_category", "STANDARD")
                if r.random() < 0.25:
                    put(p, "savings_interest_income", round(float(r.uniform(50, 2500)), 2)); tags.append("savings")
                if r.random() < 0.1:
                    put(p, "dividend_income", round(float(r.uniform(50, 3000)), 2))
                if r.random() < 0.1:
                    put(p, "property_income", round(float(r.uniform(500, 6000)), 2))
                name = f"h{h}f{f}a{a}"; people[name] = p; members.append(name)
            kids = int(r.integers(1, 5)) if kind in ("lone", "couple_kids") else 0
            for c in range(kids):
                name = f"h{h}f{f}c{c}"; people[name] = {"age": {year: int(r.integers(0, 17))}}
                put(people[name], "childcare_expenses", float(r.choice([0, 0, 1500, 5000])))
                members.append(name)
            tc = kind != "grown" and r.random() < 0.85
            if tc:
                if kids: put(people[members[0]], "child_tax_credit_reported", 1000.0)
                if r.random() < 0.8: put(people[members[0]], "working_tax_credit_reported", 1000.0)
                put(u, "would_claim_CTC", True); put(u, "would_claim_WTC", True); put(u, "would_claim_uc", False)
                if r.random() < 0.2: put(u, "would_claim_IS", True); put(people[members[0]], "income_support_reported", 1000.0)
                if r.random() < 0.6: put(people[members[0]], "housing_benefit_reported", 1000.0); tags.append("hb")
            else:
                tags.append("uc")
            entered = e.random() < 0.5
            last = round(float(e.choice([0, e.uniform(0, 12000), e.uniform(12000, 45000)])), 2)
            if entered and entries:
                put(u, PREV, last)
            if given is not None and given[len(kinds)] >= 0:
                put(u, PREV, float(given[len(kinds)]))
            units[f"h{h}f{f}"] = {"members": members, **u}
            kinds.append((h, nation, tags, entered, last)); home += members
        homes[f"h{h}"] = {"members": home, "country": {year: nation}, "rent": {year: float(r.choice([0, 6000, 9000]))}, "savings": {year: float(r.choice([0, 0, 7000, 20000]))}, "council_tax": {year: 1500.0}, "tenure_type": {year: "RENT_PRIVATELY"}}
    return Simulation(situation={"people": people, "benunits": units, "households": homes}), kinds


def values(sim, year):
    out = {}
    for name, v in sim.tax_benefit_system.variables.items():
        if name in NEW or str(v.definition_period) != "year":
            continue
        try:
            x = sim.calculate(name, year, use_weights=False) if False else sim.calculate(name, year)
            x = np.asarray(getattr(x, "values", x))
            out[name] = (v.entity.key, x.astype(str) if x.dtype == object else x)
        except Exception as err:
            out[name] = ("error", np.array([type(err).__name__]))
    return out


@pytest.mark.parametrize("year", range(2015, 2031))
def test_digest(year):
    warnings.simplefilter("ignore")
    sim, kinds = draw(year)
    got = values(sim, year)
    total = hashlib.sha256()
    for name in sorted(got):
        total.update(name.encode()); total.update(got[name][1].tobytes())
    errors = [n for n in got if got[n][0] == "error"]
    tc = got["tax_credits"][1]
    pytest.fail(f"DIGEST {year} {total.hexdigest()[:20]} variables {len(got)} errors {len(errors)} {errors[:3]} families {len(kinds)} awards {(tc > 0).sum()} sum {tc.sum():.2f}", pytrace=False)


@pytest.mark.parametrize("year", [*range(2015, 2026), 2027, 2030])
def test_entries(year):
    warnings.simplefilter("ignore")
    sim, kinds = draw(year)
    if PREV not in sim.tax_benefit_system.variables:
        pytest.skip("not here")
    base = values(sim, year)
    esim, _ = draw(year, entries=True)
    new = values(esim, year)
    entered = np.array([k[3] for k in kinds]); home = np.array([k[0] for k in kinds]); last = np.array([k[4] for k in kinds])
    now = base["tax_credits_current_year_income"][1].astype(float)
    rise = 5000 if year == 2015 else 2500
    law = []
    for n, p, on in zip(now, last, entered):
        if not on: law.append(n)
        elif n > p: law.append(p if n - p <= rise else n - rise)
        else: law.append(p if p - n <= 2500 else n + 2500)
    rel = np.asarray(esim.calculate("tax_credits_relevant_income", year)).astype(float)
    off = np.abs(rel - np.array(law)).max()
    home_entered = np.array([entered[home == h].any() for h in range(N)])
    moved, stray = {}, []
    for name, (entity, x) in base.items():
        y = new[name][1]
        if entity == "error" or x.dtype.kind in "US": 
            d = x != y
        else:
            d = ~((x == y) | ((x != x) & (y != y)))
        if not d.any(): continue
        moved[name] = int(d.sum())
        if entity == "benunit" and d[~home_entered[home]].any(): stray.append(name)
        if entity == "household" and d[~home_entered].any(): stray.append(name)
    a, b = base["tax_credits"][1], new["tax_credits"][1]
    others = (a != b)[~entered].sum()
    h0, h1 = base["household_net_income"][1], new["household_net_income"][1]
    msg = f"ENTRIES {year} entered {entered.sum()} off {off:.4f} strayhomes {stray[:5]} otherfam {others} award up {((b > a)).sum()} max {(b - a).max():.2f} down {(b < a).sum()} max {(a - b).max():.2f} net up {(h1 > h0).sum()} {(h1 - h0).max():.2f} down {(h1 < h0).sum()} {(h0 - h1).max():.2f}\n"
    names = " ".join(sorted(moved))
    msg += "\n".join("MOVED " + names[i:i + 380] for i in range(0, len(names), 380)) if year in (2015, 2019, 2022, 2023, 2024) or year > 2024 and names else "MOVED n=" + str(len(moved))
    pytest.fail(msg, pytrace=False)


@pytest.mark.parametrize("year", range(2015, 2025))
def test_odd(year):
    warnings.simplefilter("ignore")
    sim, kinds = draw(year)
    if PREV not in sim.tax_benefit_system.variables:
        pytest.skip("not here")
    base, new = values(sim, year), values(draw(year, entries=True)[0], year)
    home = np.array([k[0] for k in kinds])
    award = new["tax_credits"][1] - base["tax_credits"][1]
    net = new["household_net_income"][1] - base["household_net_income"][1]
    rows = []
    for h in range(N):
        s = award[home == h].sum()
        if s * net[h] < 0 or (abs(s) > 1 and abs(net[h]) < 1) or (abs(s) < 1 and abs(net[h]) > 1) or abs(net[h]) > abs(s) + 1:
            parts = [f"{n}:{(new[n][1] - base[n][1])[(home == h) if base[n][0] == 'benunit' else h].sum():.2f}" for n in base if base[n][0] in ("benunit", "household") and base[n][1].dtype.kind == "f" and np.abs((new[n][1] - base[n][1])[(home == h) if base[n][0] == "benunit" else h]).sum() > 0.5 and "hbai" not in n and "real" not in n and "poverty" not in n]
            rows.append(f"ODD home {h} {[k[1:] for k in kinds if k[0] == h]} award {s:.2f} net {net[h]:.2f}\nODD " + " ".join(parts)[:380])
    up = [k[1] for k, a in zip(kinds, award) if a > 0]; down = [k[1] for k, a in zip(kinds, award) if a < 0]
    pytest.fail(f"ODD {year} up {sorted(up)} down {sorted(down)}\n" + "\n".join(rows), pytrace=False)


OUT = "tax_credits working_tax_credit child_tax_credit housing_benefit council_tax_reduction scottish_child_payment best_start_foods best_start_grant cost_of_living_means_tested_payment tax_free_childcare targeted_childcare_entitlement pension_credit income_support winter_heating_payment household_net_income".split()


@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize("year", range(2015, 2025))
def test_table(year, seed):
    warnings.simplefilter("ignore")
    sim, kinds = draw(year, seed=seed)
    now = np.asarray(sim.calculate("tax_credits_current_year_income", year)).astype(float)
    r = np.random.default_rng(year + seed)
    n = len(now)
    given = np.round(np.where(r.random(n) < 0.6, now * r.uniform(0.7, 1.3, n) + r.uniform(-1500, 1500, n), r.uniform(0, 45000, n)), 2)
    given = np.where(r.random(n) < 0.85, np.maximum(given, 0), -1)
    esim, _ = draw(year, seed=seed, given=given)
    rise = 5000 if year == 2015 else 2500
    law = [c if p < 0 else (p if 0 <= c - p <= rise or 0 <= p - c <= 2500 else (c - rise if c > p else c + 2500)) for c, p in zip(now, given)]
    rel = np.asarray(esim.calculate("tax_credits_relevant_income", year)).astype(float)
    off = np.abs(rel - np.array(law)).max()
    rows = [f"TABLE {year} {seed} families {n} entered {(given >= 0).sum()} off {off:.4f} awards {(np.asarray(sim.calculate('tax_credits', year)) > 0).sum()}"]
    for name in OUT:
        if name not in sim.tax_benefit_system.variables:
            rows.append(f"T {name} absent"); continue
        a, b = (np.asarray(s.calculate(name, year)).astype(float) for s in (sim, esim))
        d = b - a
        rows.append(f"T {name} {(d > .005).sum()} {max(d.max(), 0):.2f} {(d < -.005).sum()} {max(-d.min(), 0):.2f}")
        if name == "tax_credits":
            for tag in ["lone", "couple", "couple_kids", "single", "pensioner", "grown", "self", "loss", "sick", "maternity", "savings"] + NATIONS:
                on = np.array([tag in k[2] or tag == k[1] for k in kinds])
                rows.append(f"K {tag} {(d[on] > .005).sum()} {(d[on] < -.005).sum()}")
    rows[1:] = [" ".join(rows[1:])[i:i + 380] for i in range(0, len(" ".join(rows[1:])), 380)]
    pytest.fail("\nZ ".join(rows), pytrace=False)
