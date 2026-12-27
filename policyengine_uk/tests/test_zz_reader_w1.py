"""Throwaway reader test. Prints tables and fails on purpose."""
import hashlib
import random

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

X = "uc_young_adult_housing_costs_excluded"
HAS = X in system.variables
OUT = [
    "uc_housing_costs_element", "uc_maximum_amount", "uc_work_allowance",
    "universal_credit", "benefit_cap_reduction", "housing_benefit",
    "council_tax_benefit", "pension_credit", "child_benefit", "income_tax",
    "household_benefits", "household_tax", "household_net_income",
    "equiv_hbai_household_net_income",
]
GB = ["LONDON", "NORTH_WEST", "SOUTH_EAST", "SCOTLAND", "WALES"]
NAT = {"E": ["LONDON", "NORTH_WEST", "SOUTH_EAST"], "S": ["SCOTLAND"],
       "W": ["WALES"], "N": ["NORTHERN_IRELAND"]}
TEN = ["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"]


def build(homes, year, entry=None, reform=None):
    """homes: list of dicts with region, tenure, rent, ct, families=[{people:[{..}], ..}]"""
    P, B, H = {}, {}, {}
    f = 0
    for h, home in enumerate(homes):
        members = []
        for fam in home["families"]:
            names = []
            for p in fam["people"]:
                n = f"p{len(P)}"
                P[n] = {k: {year: v} for k, v in p.items()}
                names.append(n)
            B[f"b{f}"] = {"members": names, "would_claim_uc": {year: fam.get("claims", True)}}
            if entry is not None and HAS and entry[f] is not None:
                e = entry[f]
                B[f"b{f}"][X] = dict(e) if isinstance(e, dict) else {year: e}
            f += 1
            members += names
        H[f"h{h}"] = {"members": members, "region": {year: home["region"]},
                      "tenure_type": {year: home["tenure"]}, "rent": {year: home["rent"]},
                      "council_tax": {year: home["ct"]}}
    kw = {"reform": reform} if reform else {}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **kw)


def person(age, main=True, **k):
    return {"age": age, "is_claimant_or_partner": main, **k}


def draw_home(r, region):
    def adult(lo, hi):
        kind = r.random()
        k = {}
        if kind < 0.45:
            k["employment_income"] = r.choice([0, 1, 4_655, 4_656, 4_908, 12_000, r.uniform(0, 16_000), r.uniform(0, 60_000)])
        elif kind < 0.6:
            k["self_employment_income"] = r.choice([-3_000, 0, r.uniform(-8_000, 25_000)])
        elif kind < 0.7:
            k["savings_interest_income"] = r.uniform(-50, 3_000)
        if r.random() < 0.08:
            k["current_education"] = "TERTIARY"
        return person(r.choice([lo, hi, r.randint(lo, hi)]), **k)
    fams = []
    for _ in range(1 if r.random() < 0.7 else 2):
        t = r.random()
        if t < 0.5:
            ppl = [adult(18, 21)]
        elif t < 0.6:
            ppl = [adult(16, 17)]
        elif t < 0.75:
            ppl = [adult(18, 24), adult(17, 30)]
        elif t < 0.9:
            ppl = [adult(18, 50)]
        else:
            ppl = [adult(66, 85)]
        if t < 0.9 and r.random() < 0.25:
            ppl += [person(r.randint(0, 15), main=False) for _ in range(r.randint(1, 3))]
        fams.append({"people": ppl, "claims": r.random() < 0.9})
    return {"region": region, "families": fams,
            "tenure": r.choice(TEN + TEN + ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"]),
            "rent": r.choice([0, 1, 5_400, 7_200, r.uniform(500, 24_000)]),
            "ct": r.choice([0, 900, 1_500, 2_200])}


def digest(sim, years, names=OUT):
    h = hashlib.sha256()
    for y in years:
        for n in names:
            a = np.asarray(sim.calculate(n, y))
            h.update(a.tobytes())
    return h.hexdigest()[:10]


def test_a_no_entry():
    lines, total, moved = [f"HAS={HAS}"], 0, 0
    for year in range(2015, 2031):
        r = random.Random(3610_000 + year)
        row = []
        for nat, regions in NAT.items():
            homes = [draw_home(r, r.choice(regions)) for _ in range(30)]
            total += len(homes)
            reform = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 9_000} if year % 4 == 0 else None
            row.append(digest(build(homes, year, reform=reform), [year, year + 1]))
            if HAS:
                n = sum(len(h["families"]) for h in homes)
                if digest(build(homes, year, [False] * n, reform=reform), [year, year + 1]) != row[-1]:
                    moved += 1
        lines.append(f"{year} " + " ".join(row))
    lines.append(f"homes {total}; groups where 'false' differs from no entry: {moved}")
    pytest.fail("\n".join(lines))


# ---- with the entry ----------------------------------------------------------
RATE = {2016: 5.55, 2017: 5.60, 2018: 5.90, 2019: 6.15}  # 18 to 20 hourly minimum wage from April (Oct 2016 for 2016)
DAYS = {2016: 365, 2017: 365, 2018: 365, 2019: 366}


def threshold(y):
    return int(RATE[y] * 16 * 52 / 12 + 1e-9)


def active_months(y, ni):
    """Share of each of the 12 months from 6 April in which the rule was law."""
    from datetime import date, timedelta
    start = date(2017, 9, 27) if ni else date(2017, 4, 1)
    end = date(2018, 12, 31)
    out = []
    for m in range(12):
        a = date(y + (3 + m) // 12, (3 + m) % 12 + 1, 6)
        b = date(y + (4 + m) // 12, (4 + m) % 12 + 1, 6)
        n = (b - a).days
        on = sum(start <= a + timedelta(d) < end for d in range(n))
        out.append((on, n))
    return out


def draw_entry_home(r, y):
    region = r.choice(GB + ["NORTHERN_IRELAND"] * 2)
    t = r.random()
    if t < 0.70:
        kind, ages, kids = "single 18-21", [r.randint(18, 21)], 0
    elif t < 0.78:
        kind, ages, kids = "couple", [r.randint(18, 21), r.randint(18, 30)], 0
    elif t < 0.83:
        kind, ages, kids = "partner 16-17", [r.randint(18, 21), r.randint(16, 17)], 0
    elif t < 0.90:
        kind, ages, kids = "parent", [r.randint(18, 21)], r.randint(1, 2)
    elif t < 0.96:
        kind, ages, kids = "16-17", [r.randint(16, 17)], 0
    else:
        kind, ages, kids = "22+", [r.randint(22, 25)], 0
    low = threshold(y) * 12
    pay = r.choice([0, 0, r.uniform(0, low - 1), r.uniform(0, low - 1), low - 12, low, r.uniform(low, 16_000), 16_000])
    pattern = r.choice(["steady", "steady", "steady", "starts", "ends"]) if pay else "steady"
    k = r.randint(1, 11)
    if pattern == "steady":
        months = [pay / 12] * 12
    elif pattern == "starts":
        months = [0] * k + [pay / (12 - k)] * (12 - k)
    else:
        months = [pay / k] * k + [0] * (12 - k)
    before = r.random() < 0.15 if pattern == "steady" and pay / 12 < threshold(y) else False
    return {
        "region": region, "kind": kind, "ages": ages, "kids": kids, "pay": pay,
        "months": months,
        # six months of protection from pay before the year
        "protected_before": before,
        "turns22": r.randint(1, 11) if ages[0] == 21 and r.random() < 0.4 else None,
        "exception": r.random() < 0.1,  # e.g. can't live with parents, all year
        "saved": r.random() < 0.1,  # had rent help before the rule reached the award (reg 4)
        "rent": r.choice([1_200, 5_400, 7_200, 7_300, r.uniform(1_000, 12_000)]),
        "tenure": r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"]),
        "ct": 0,
    }


def excluded_by_month(h, y):
    """Paragraphs 4A to 4C month by month, for a claimant of that home."""
    alone = h["kind"] in ("single 18-21", "partner 16-17")
    out, run, tail = [], 0, 6 if h["protected_before"] else 0
    for m, pay in enumerate(h["months"]):
        net = pay  # below the tax and NI thresholds near the pay threshold
        ok = alone and not h["exception"] and not h["saved"]
        ok &= h["turns22"] is None or m < h["turns22"]
        if net >= threshold(y):
            run, ok = run + 1, False
            tail = 0
        else:
            if run >= 6:
                tail = 6
            run = 0
            if tail > 0:
                ok, tail = False, tail - 1
        out.append(bool(ok))
    return out


def test_b_with_entry():
    lines = [f"HAS={HAS}"]
    for y in (2016, 2017, 2018, 2019):
        r = random.Random(1226_000 + y)
        homes = [draw_entry_home(r, y) for _ in range(160)]
        sims = [{"region": h["region"], "tenure": h["tenure"], "rent": h["rent"], "ct": h["ct"],
                 "families": [{"people": [person(a, employment_income=h["pay"] if i == 0 else 0) for i, a in enumerate(h["ages"])]
                               + [person(2, main=False)] * h["kids"]}]} for h in homes]
        plain = build(sims, y)
        lines.append(f"{y} no-entry digest {digest(plain, [y, y + 1])}")
        if not HAS:
            continue
        ex = [excluded_by_month(h, y) for h in homes]
        act = [active_months(y, h["region"] == "NORTHERN_IRELAND") for h in homes]
        # the text: true only if excluded in every period that the rule covers
        text = [any(on for on, _ in a) and all(e for e, (on, _) in zip(x, a) if on) for x, a in zip(ex, act)]
        carried = [a == 0 for a in range(0)]
        for label, entry in (("as the text says", [t or None for t in text]), ("true for all", [True] * 160)):
            s = build(sims, y, entry)
            res = {}
            for n in ("uc_housing_costs_element", "universal_credit"):
                m, b = (np.asarray(q.calculate(n, y), float) for q in (plain, s))
                res[n] = (m, b)
            m, b = res["uc_housing_costs_element"]
            um, ub = res["universal_credit"]
            law, ulaw = [], []
            for i, (h, x, a) in enumerate(zip(homes, ex, act)):
                off = sum(on for e, (on, _) in zip(x, a) if e)
                law.append(m[i] * (1 - off / DAYS[y]))
                # UC by month: main's element, less the taper on the month's pay (pay under the threshold bears no tax)
                std = 3021.24 / 12
                tot = 0
                for e, (on, n), pay in zip(x, a, h["months"]):
                    share = on / n if e else 0
                    tot += (1 - share) * max(0, std + m[i] / 12 - 0.63 * pay) + share * max(0, std - 0.63 * pay)
                ulaw.append(tot)
            law, ulaw = np.array(law), np.array(ulaw)
            mv = np.abs(b - m) > 0.005
            far = np.abs(b - law) > np.abs(m - law) + 0.01
            near = np.abs(b - law) < np.abs(m - law) - 0.01
            single = np.array([h["kind"] == "single 18-21" for h in homes])
            t = np.array(text)
            steady = np.array([len(set(h["months"])) == 1 for h in homes]) & single & t
            ufar = steady & (np.abs(ub - ulaw) > np.abs(um - ulaw) + 0.01)
            kinds = sorted({homes[i]["kind"] for i in np.where(mv)[0]})
            lines.append(
                f"{y} {label}: entered {sum(e is True for e in entry)}, moved {mv.sum()} {kinds}, nearer {near.sum()}, "
                f"FURTHER {far.sum()} (text homes {int((far & t).sum())}), max |branch-law| on text homes "
                f"{np.abs(b - law)[t].max() if t.any() else 0:.2f}, UC steady singles {steady.sum()} further {ufar.sum()}, rises {int((b > m + .005).sum())}"
            )
    pytest.fail("\n".join(lines))


def one(entry, y=2017, age=19, rent=7_200, pay=None, region="LONDON", extra=None):
    """One renter: council, London; pay by year; facts given for 2017 and carried by the model."""
    p = {"age": {2017: age, 2018: age + 1}, "is_claimant_or_partner": {2017: True},
         "employment_income": pay or {2017: 0}}
    fam = {"members": ["a"], "would_claim_uc": {2017: True}}
    if entry and HAS:
        fam[X] = entry
    if extra:
        fam.update(extra)
    return {"people": {"a": p}, "benunits": {"f": fam},
            "households": {"h": {"members": ["a"], "region": {2017: region}, "tenure_type": {2017: "RENT_FROM_COUNCIL"},
                                 "rent": {2017: rent, 2018: rent}, "council_tax": {2017: 0}}}}


def show(sim, name, years):
    return [round(float(sim.calculate(name, y)[0]), 2) for y in years]


def test_c_forms():
    lines = [f"HAS={HAS} plain input: {HAS and system.variables[X].is_input_variable()}"]
    for rent, pay in ((7_200, 4_908), (7_300, 12_000), (7_300, 4_896)):
        for e in (None, {2017: True}, {2017: True, 2018: False}, {2017: True, 2018: True}):
            for order in ((2017, 2018), (2018, 2017)):
                s = Simulation(situation=one(e, rent=rent, pay={2017: 0, 2018: pay}))
                got = {y: show(s, "uc_housing_costs_element", [y]) + show(s, "universal_credit", [y]) for y in order}
                if order[0] == 2017:
                    first = got
                assert got == first, (e, got, first)
            lines.append(f"rent {rent} pay18 {pay} entry {e}: 2017 {first[2017]} 2018 {first[2018]}")
    if HAS:
        yrs = range(2015, 2022)
        T, F = True, False
        forms = [{2018: T}, {2017: F}, {2016: T, 2018: T}, {"year:2017:2": T}, {"year:2016:5": T},
                 {"year:2017:3": T, 2018: F}, {"year:2017:2": F, 2018: T}, {"month:2017-01:24": T}, {"month:2017-04:12": T},
                 {"month:2017-04:24": T}, {"2017-05": T}, {"2017-01": T}, {"month:2017-01:12": T},
                 {f"2017-{m:02d}": T for m in range(1, 13)}]
        for f in forms:
            try:
                a = [int(Simulation(situation=one(f)).calculate(X, 2015)[0])]
                s = Simulation(situation=one(f))
                a = [int(s.calculate(X, y)[0]) for y in yrs]
                s = Simulation(situation=one(f))
                b = [int(s.calculate(X, y)[0]) for y in reversed(yrs)][::-1]
                lines.append(f"{str(f)[:60]}: 2015-21 {a} {'same back' if a == b else b}")
            except Exception as err:
                lines.append(f"{str(f)[:60]}: {type(err).__name__} {str(err)[:120]}")
        # the same forms on another yearly input whose answer belongs to one year
        for f in ({"year:2017:2": "QUALIFYING"}, {"2017-05": "QUALIFYING"}, {2017: "QUALIFYING"}):
            s = Simulation(situation=one(None, extra={"uc_migration_claim": f}))
            lines.append(f"uc_migration_claim {f}: {[str(s.calculate('uc_migration_claim', y)[0])[:22] for y in (2017, 2018)]}")
    pytest.fail("\n".join(lines))


def test_d_routes():
    lines = [f"HAS={HAS}"]
    if HAS:
        c = "uc_housing_costs_element"
        s = Simulation(situation=one(None))
        lines.append(f"before set_input {show(s, c, (2017, 2018))}")
        s.set_input(X, 2017, [True])
        lines.append(f"set_input 2017 after a calculation {show(s, c, (2017, 2018))}")
        s.set_input(X, 2018, [True])
        lines.append(f"then 2018 too {show(s, c, (2017, 2018))}")
        s = Simulation(situation=one({2017: True}), reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": 9_000})
        for n, q in (("reform", s), ("baseline", s.baseline), ("clone", s.clone()), ("branch", s.get_branch("x"))):
            lines.append(f"{n} {show(q, c, (2018, 2017))}")
        # families beside others
        def pair(e1, e2, same_home=False):
            sit = one(e1)
            q = one(e2)
            sit["people"]["b"] = q["people"]["a"]
            sit["benunits"]["g"] = {**q["benunits"]["f"], "members": ["b"]}
            sit["households"]["k"] = {**q["households"]["h"], "members": ["b"]}
            z = Simulation(situation=sit)
            return [[round(float(v), 2) for v in z.calculate(c, y)] for y in (2017, 2018)]
        for e1, e2 in (({2017: True}, None), ({2017: True}, {2018: True}), ({"year:2017:2": True}, {2018: True}),
                       ({"year:2017:2": True}, None), ({2017: True, 2018: False}, {2017: False, 2018: True})):
            lines.append(f"pair {e1} | {e2}: {pair(e1, e2)}")
        # a dataset for 2017, projected
        from policyengine_uk.data import UKSingleYearDataset

        def dataset(col, year=2017):
            n = 2
            b = {"benunit_id": [1, 2], "would_claim_uc": [True] * n}
            if col is not None:
                b[X] = col
            return UKSingleYearDataset(
                person=pd.DataFrame({"person_id": [1, 2], "person_benunit_id": [1, 2], "person_household_id": [1, 2],
                                     "age": [19, 20], "is_claimant_or_partner": [True] * n, "employment_income": [0.0, 0.0]}),
                benunit=pd.DataFrame(b),
                household=pd.DataFrame({"household_id": [1, 2], "household_weight": [1.0] * n, "region": ["LONDON"] * n,
                                        "tenure_type": ["RENT_FROM_COUNCIL"] * n, "rent": [7_200.0] * n, "council_tax": [0.0] * n}),
                fiscal_year=year)
        for col in (None, [True, False], [False, True]):
            for order in ((2017, 2018, 2019), (2019, 2018, 2017)):
                try:
                    z = Simulation(dataset=dataset(col))
                    lines.append(f"dataset {col} {order}: " + str({y: [round(float(v), 2) for v in z.calculate(c, y)] for y in order}))
                except Exception as err:
                    lines.append(f"dataset {col}: {type(err).__name__} {str(err)[:150]}")
        z = Simulation(dataset=dataset([True, True], 2018))
        lines.append("dataset 2018 [T,T]: " + str({y: [round(float(v), 2) for v in z.calculate(c, y)] for y in (2018, 2019)}))
        axes = {**one({2017: True}), "axes": [[{"name": "employment_income", "min": 0, "max": 12_000, "count": 3, "period": 2018}]]}
        z = Simulation(situation=axes)
        lines.append(f"axes 2018 housing {z.calculate(c, 2018).tolist()} UC {[round(float(v), 2) for v in z.calculate('universal_credit', 2018)]}; 2017 {z.calculate(c, 2017).tolist()}")
        z = Simulation(situation=one({2017: True}))
        z.calculate(c, 2018)
        f = z.to_input_dataframe()
        lines.append(f"exported columns: {[k for k in f if X in k]}")
        z = Simulation(situation=one({2017: True}, pay={2017: 0, 2018: 1_200}))
        lines.append(f"MTR 2017 {show(z, 'marginal_tax_rate', (2017, 2018))}")
    pytest.fail("\n".join(lines))
