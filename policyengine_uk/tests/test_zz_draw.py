"""Throwaway: made-up homes, main beside the change and beside the law by hand."""
import fcntl, json, os, subprocess, sys
import numpy as np

MAIN = "79a448f351230d814cdda590aab320f93b6bdfc5"
YEARS = [2015, 2017, 2019, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2030]
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
PA = {2015: 10600, 2017: 11500, 2019: 12500}
MA = {2015: 1060, 2017: 1150, 2019: 1250}
UK = {2015: 31785, 2017: 33500, 2019: 37500}
SCOT = {
    2017: [(31500, .2), (150000, .4), (9e9, .45)],
    2019: [(2049, .19), (12444, .2), (30930, .21), (150000, .41), (9e9, .46)],
    2021: [(2097, .19), (12726, .2), (31092, .21), (150000, .41), (9e9, .46)],
    2022: [(2162, .19), (13118, .2), (31092, .21), (150000, .41), (9e9, .46)],
    2023: [(2162, .19), (13118, .2), (31092, .21), (125140, .42), (9e9, .47)],
    2024: [(2306, .19), (13991, .2), (31092, .21), (62430, .42), (125140, .45), (9e9, .48)],
    2025: [(2827, .19), (14921, .2), (31092, .21), (62430, .42), (125140, .45), (9e9, .48)],
    2026: [(3967, .19), (16956, .2), (31092, .21), (62430, .42), (125140, .45), (9e9, .48)],
}
# After 2026-27 the model projects these limits, and the full new State Pension for
# 2028-29. The Pension Tax Allowance is the Budget 2026 rule (£94 and £13,036.40 in 2027-28).
for _y, _a, _b, _c, _d, _e in ((2027, 4102.674989007282, 17535.910540359837, 31092, 62430, 125140), (2028, 4188.839837608949, 17904.201735945888, 31092, 62430, 125140), (2030, 4362.770490124624, 18647.62703064107, 32383.014232500296, 65022.242973594286, 130336.11221713261)):
    SCOT[_y] = [(_a, .19), (_b, .2), (_c, .21), (_d, .42), (_e, .45), (9e9, .48)]
PTA = {2027: (94, 13036.40), 2028: (182, 13478.40)}
KINDS = ["pensioner", "pensioner couple", "couple", "landlord", "trader with child", "saver", "wage with child", "working age pension"]
INPUTS = ["age", "employment_income", "self_employment_income", "self_employment_gross_receipts", "state_pension", "private_pension_income", "personal_pension_contributions"]
W, S, P, V, C = "employment_income", "self_employment_income", "state_pension", "private_pension_income", "personal_pension_contributions"


def scale(year, region, gift):
    if region == "SCOTLAND" and year >= 2017:
        bands = SCOT[year]
        # The gift moves the basic rate limit and every limit above it.
        fixed = 1 if bands[0][1] == .19 else 0
        return [(l + (gift if i >= fixed else 0), r) for i, (l, r) in enumerate(bands)]
    top = 150000 if year < 2023 else 125140
    return [(UK.get(year, 37700) + gift, .2), (top + gift, .4), (9e9, .45)]


def T(taxable, bands):
    tax, low = 0.0, 0.0
    for limit, rate in bands:
        tax += max(0.0, min(taxable, limit) - low) * rate
        low = limit
    return tax


def law(home):
    """Tax, charge and what the tests deduct, for the cheapest lawful choice."""
    y, region, people = home["year"], home["region"], home["people"]
    pa, ma = PA.get(y, 12570), MA.get(y, 1260)
    best = None
    routes = [0, 1] if home["kind"] == "landlord" and y >= 2017 else [0]
    pairs = [None] + ([(0, 1), (1, 0)] if home["married"] else [])
    for route in routes:
        for pair in pairs:
            out = []
            for i, q in enumerate(people):
                if y == 2030:  # the model's fall in pay after the 2029 salary sacrifice cap
                    q = {**q, W: q[W] * (1 - .0016)}
                gross = q["gross"]
                bands = scale(y, region, gross)
                allowance = pa - (ma if pair and pair[0] == i else 0)
                rent = q.get("rent", 0)
                profit = max(0, rent - 1000) if route else rent
                income = q[W] + q[S] + q[P] + q[V] + profit
                taxable = max(0, income - allowance)
                tax = T(taxable, bands)
                reduction = 0 if route else .2 * min(q.get("costs", 0), profit, taxable)
                if q["age"] >= 68 and y in PTA:
                    full, level = PTA[y]
                    reduction += min(tax, max(0, full - max(0, income - level) / 3))
                if pair and pair[1] == i:
                    limit = UK.get(y, 37700) if region != "SCOTLAND" or y < 2018 else [l for l, r in SCOT[y] if r == .21][0]
                    if region == "SCOTLAND" and y == 2017: limit = 31500
                    if taxable > limit + gross:
                        out = None
                        break
                    reduction += .2 * ma
                due = max(0, tax - reduction)
                charge = max(0, .2 * gross - due)
                # The relief of a saver, main takes it off income instead.
                paid = q[C]
                relief = .2 * paid - (tax - T(max(0, income - paid - allowance), bands))
                old_wages = q["age"] >= 68
                counted = q[P] + q[V] + (q[W] if old_wages else 0)
                rest = max(0, allowance - q[S] - (0 if old_wages else q[W]))
                D = min(charge, T(counted, bands) - T(max(0, counted - rest), bands))
                left = max(0, allowance - q[W])
                Dt = min(charge, T(q[S], bands) - T(max(0, q[S] - left), bands))
                out.append(dict(tax=due, charge=charge, D=D, Dt=Dt, relief=relief, main_tax=due - (tax - T(max(0, income - paid - allowance), bands) if paid else 0)))
            if out is None:
                continue
            total = sum(o["tax"] + o["charge"] for o in out)
            if best is None or total < best[0] - 1e-6:
                best = (total, route, pair, out)
    return best


def draw(year):
    rng = np.random.default_rng(3592000 + year)
    u = lambda a, b: round(float(rng.uniform(a, b)), 2)
    flip = lambda p: rng.random() < p
    pa = PA.get(year, 12570)
    homes = []
    for region in REGIONS:
        for kind in KINDS:
            if kind == "landlord" and year >= 2027:
                kind = "couple"
            for _ in range(2):
                n = lambda **k: {**dict.fromkeys(INPUTS, 0), "age": 45, **k}
                h = dict(year=year, region=region, kind=kind, married=False, rent=0, claims=False)
                if kind.startswith("pensioner"):
                    def old():
                        a = n(age=int(rng.integers(72, 80)), state_pension=u(0, 13000), private_pension_income=u(0, 8000) * flip(.5))
                        if flip(.45): a[W] = u(100, 7000)
                        if flip(.25):
                            a[S] = u(1200, 9000); a["self_employment_gross_receipts"] = a[S] + 5000
                        return a
                    people = [old()]
                    if "couple" in kind: people.append(old()); h["married"] = True
                    h["rent"] = u(3000, 9000) * flip(.6); h["claims"] = True
                elif kind in ("couple", "landlord"):
                    people = [n(employment_income=u(pa - 1500, pa + 3000)), n(employment_income=u(pa - 2500, pa + 2500))]
                    h["married"] = True
                    if kind == "landlord":
                        people[0]["rent"] = u(1200, 6000); people[0]["costs"] = u(0, 4000)
                        people[1]["rent"] = people[1]["costs"] = 0
                elif kind == "trader with child":
                    people = [n(age=40, self_employment_income=u(4000, 14000))]
                    people[0]["self_employment_gross_receipts"] = people[0][S] + 5000
                    if flip(.4): people[0][W] = u(1000, 9000)
                    people.append(n(age=int(rng.integers(1, 9)))); h["claims"] = True
                elif kind == "saver":
                    people = [n(employment_income=u(6000, 20000), personal_pension_contributions=u(300, 3500))]
                elif kind == "wage with child":
                    people = [n(age=35, employment_income=u(6000, 20000)), n(age=int(rng.integers(1, 9)))]; h["claims"] = True
                else:
                    people = [n(age=60, private_pension_income=u(6000, 15000))]
                    if flip(.4): people[0][S] = u(1200, 4000); people[0]["self_employment_gross_receipts"] = people[0][S] + 5000
                    if flip(.5): people.append(n(age=58)); h["married"] = True
                    h["rent"] = u(4000, 9000)
                for q in people: q["gross"] = 0.0; q["net"] = 0.0
                h["people"] = people
                adults = [q for q in people if q["age"] > 17]
                if flip(.93):
                    for q in adults[: 1 if flip(.7) else 2]:
                        base = law({**h})
                        due = base[3][people.index(q)]["tax"]
                        way = rng.integers(4)
                        gift = [u(5, 1500), u(500, 12000), round(4 * due, 2), round(4 * due + .04 * int(rng.integers(-1, 2)) + 1000 * flip(.5), 2)][way]
                        q["net"] = max(0, round(gift, 2)); q["gross"] = q["net"] * 1.25
                h["entered_gross"] = bool(flip(.3))
                homes.append(h)
    return homes


OUT = ["income_tax", "pension_credit", "universal_credit", "housing_benefit", "council_tax_benefit", "cost_of_living_means_tested_payment", "household_net_income"]
if True:
    SUPPLY = ["legacy_means_test_deducted_income_tax", "council_tax_reduction_income_tax_on_other_counted_income", "uc_income_tax_on_trade", "uc_income_tax_on_earnings"]


def run(homes, with_law):
    import policyengine_uk
    from policyengine_uk import Simulation
    results = {}
    groups = {}
    for i, h in enumerate(homes):
        groups.setdefault((h["region"], h["entered_gross"], h["kind"] == "landlord"), []).append(i)
    for (region, gross, landlord), idx in groups.items():
        year = homes[0]["year"]
        flat = [(i, j, q) for i in idx for j, q in enumerate(homes[i]["people"])]
        laws = {i: law(homes[i]) for i in idx}

        def sim(extra=None):
            people, bens, hhs = {}, {}, {}
            for k, (i, j, q) in enumerate(flat):
                facts = {name: q[name] for name in INPUTS}
                if gross: facts["gift_aid_grossed_up"] = q["gross"]
                else: facts["gift_aid"] = q["net"]
                if landlord: facts.update(property_income=q["rent"], property_rental_income=q["rent"], property_finance_costs=q["costs"])
                for name, v in (extra or {}).items(): facts[name] = v[k]
                people[f"p{i}_{j}"] = {a: {year: b if isinstance(b, (bool, np.bool_)) else float(b)} for a, b in facts.items()}
            for i in idx:
                h = homes[i]; names = [f"p{i}_{j}" for j in range(len(h["people"]))]
                bens[f"b{i}"] = {"members": names, "is_married": {year: h["married"]}, "would_claim_housing_benefit": {year: h["claims"] and h["people"][0]["age"] > 67}, "would_claim_uc": {year: h["claims"] and h["people"][0]["age"] < 67}}
                hhs[f"h{i}"] = {"members": names, "region": {year: region}, "rent": {year: h["rent"]}, "council_tax": {year: 1400.0}, "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}}
            return Simulation(situation=dict(people=people, benunits=bens, households=hhs))

        s = sim()
        who = np.array([idx.index(i) for i, _, _ in flat])
        read = lambda s, v: np.asarray(s.calculate(v, year), float)
        base = {v: read(s, v) for v in OUT}
        base["income_tax"] = np.bincount(who, base["income_tax"], len(idx))
        for a, i in enumerate(idx): results[i] = {v: base[v][a] for v in OUT}
        if not with_law: continue
        choice = {"makes_marriage_allowance_election": [bool(laws[i][2] and laws[i][2][0] == j) for i, j, _ in flat]}
        if landlord: choice["uses_property_allowance"] = [bool(laws[i][1] and q["rent"] > 0) for i, j, q in flat]
        one = sim(choice)
        added = {v: read(one, v) for v in SUPPLY}
        person = [laws[i][3][j] for i, j, _ in flat]
        pay = {SUPPLY[0]: "D", SUPPLY[1]: "D", SUPPLY[2]: "Dt", SUPPLY[3]: "Dt"}
        # Without a UC claim the tax on trade enters no test, but on main it would lower the tax on a pension in Wales.
        on = {v: np.array([not v.startswith("uc_") or homes[i]["claims"] for i, _, _ in flat]) for v in SUPPLY}
        two = sim({**choice, **{v: added[v] + on[v] * np.array([q[pay[v]] for q in person]) for v in SUPPLY}})
        net, plain, ctr = read(two, OUT[-1]), read(one, OUT[-1]), read(two, "council_tax_benefit")
        tax_one = np.bincount(who, read(one, "income_tax"), len(idx))
        for a, i in enumerate(idx):
            h, (total, _, _, ps) = homes[i], laws[i]
            extra = sum(q["relief"] for q in ps)
            if h["kind"] == "working age pension" and region == "WALES" and ctr[a] > 0:
                extra += min(1400 - ctr[a], .2 * sum(min(q["D"], q["charge"] - q["Dt"]) for q in ps))
            results[i].update(law=net[a] - sum(q["charge"] for q in ps) + extra, law_tax=total, law_ctr=ctr[a], charge=sum(q["charge"] for q in ps),
                plain=plain[a], check=tax_one[a] - sum(q["main_tax"] for q in ps), where=os.path.dirname(policyengine_uk.__file__))
    return results


if __name__ == "__main__":
    year, out = int(sys.argv[1]), sys.argv[2]
    json.dump(run(draw(year), True), open(out, "w"), default=float)
else:
    import pytest

    @pytest.mark.parametrize("year", YEARS)
    def test_draw(year):
        with open("/tmp/lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not os.path.isdir("/tmp/main"):
                subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", MAIN], check=True)
                subprocess.run(["git", "worktree", "add", "-q", "--detach", "/tmp/main", MAIN], check=True)
        out = f"/tmp/main_{year}.json"
        r = subprocess.run([sys.executable, __file__, str(year), out], cwd="/tmp/main", env={**os.environ, "PYTHONPATH": "/tmp/main"}, capture_output=True, text=True)
        if r.returncode: pytest.fail("WORKER " + r.stderr[-1500:], pytrace=False)
        main = {int(k): v for k, v in json.load(open(out)).items()}
        assert main[0]["where"].startswith("/tmp/main"), main[0]["where"]
        homes = draw(year)
        new = run(homes, False)
        lines = []
        for i, h in enumerate(homes):
            m, c = main[i], new[i]; m.pop("where")
            lines.append("ROW|" + json.dumps(dict(k=h["kind"], y=year, r=h["region"][:3], g=h["entered_gross"], rent=h["rent"], m={a: round(b, 3) for a, b in m.items()}, c={a: round(b, 3) for a, b in c.items()},
                p=[{a[:12]: b for a, b in q.items() if b} for q in h["people"]]), separators=(",", ":")))
        half = len(lines) // 2
        pytest.fail("\n".join("".join(part) for part in (lines[:half], lines[half:])), pytrace=False)
