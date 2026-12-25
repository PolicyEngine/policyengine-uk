import copy
import warnings

import numpy as np
import pytest

from policyengine_uk import Simulation

V = "council_tax_reduction_local_working_age_child_amounts"
COUNCILS = ["MERTON", "KINGSTON_UPON_THAMES", "NEWHAM", "WESTMINSTER"]
CHILD = {2016: 66.90, 2017: 66.90, 2019: 66.90, 2020: 68.27, 2022: 70.80, 2023: 77.78, 2024: 83.24, 2025: 84.66, 2026: 87.88}


def home(year, families, council="NEWHAM", tax=1800.0, **house):
    """families: list of (adults, children, unit) with dicts of plain values"""
    people, units, members = {}, {}, []
    y = lambda d: {k: {year: v} for k, v in d.items()}
    for f, (adults, kids, unit) in enumerate(families):
        mine = []
        for a, p in enumerate(adults):
            people[f"f{f}a{a}"] = y({"is_household_head": f == 0 and a == 0, **p})
            mine.append(f"f{f}a{a}")
        for c, p in enumerate(kids):
            people[f"f{f}c{c}"] = y({"is_household_head": False, **p})
            mine.append(f"f{f}c{c}")
        u = {"would_claim_uc": False, "would_claim_council_tax_reduction": True, **unit}
        if f:
            u.setdefault("liable_for_share_of_household_rent", True)
        units[f"f{f}"] = {"members": mine, **y(u)}
        members += mine
    h = {"region": "LONDON", "local_authority": council, "tenure_type": "RENT_PRIVATELY", "council_tax": tax, "savings": 0.0, **house}
    return {"people": people, "benunits": units, "households": {"h": {"members": members, **y(h)}}}


def run(situation, year, reform=None, names=("council_tax_benefit",)):
    n = len(situation["benunits"])
    out = []
    for main in (True, False):
        sim = Simulation(situation=copy.deepcopy(situation), reform=reform)
        if main:
            sim.set_input(V, year, np.zeros(n))
        out.append([np.asarray(sim.calculate(v, year), dtype=float).round(2).tolist() for v in names])
    return out if len(names) > 1 else [o[0] for o in out]


OLD = ([{"age": 75}], [], {})
STUDENT = ([{"age": 40, "in_HE": True, "private_pension_income": 7000.0}], [{"age": 6}], {})
SINGLE = ([{"age": 25}], [], {"would_claim_uc": True})
UC_PARENT = ([{"age": 30}], [{"age": 5}], {"would_claim_uc": True})


def test_reviewers_home():
    assert run(home(2025, [OLD, STUDENT, SINGLE]), 2025) == [[900, 0, 480], [900, 450, 450]]
    # 2019: a 90% scheme, so 540 before and 450 after
    assert run(home(2019, [OLD, STUDENT, SINGLE]), 2019) == [[900, 0, 540], [900, 450, 450]]


def test_show():
    lines = []

    def show(label, situation, year, reform=None):
        b, a = run(situation, year, reform)
        lines.append(f"{label} {year}: before {b} after {a}")

    for y in (2016, 2018, 2024, 2025, 2026, 2027, 2030):
        show("review home", home(y, [OLD, STUDENT, SINGLE]), y)
    show("review home, tax 0", home(2025, [OLD, STUDENT, SINGLE], tax=0.0), 2025)
    for c in ("MERTON", "KINGSTON_UPON_THAMES", "WESTMINSTER"):
        show("review home " + c, home(2025, [OLD, STUDENT, SINGLE], c), 2025)
    show("single not on UC", home(2025, [OLD, STUDENT, ([{"age": 25}], [], {})]), 2025)
    show("UC lone parent", home(2025, [OLD, STUDENT, UC_PARENT]), 2025)
    show("no pensioner", home(2025, [SINGLE, STUDENT, SINGLE]), 2025)
    show("student first", home(2025, [STUDENT, SINGLE, OLD]), 2025)
    notst = ([{"age": 40, "private_pension_income": 7000.0}], [{"age": 6}], {})
    show("parent not a student", home(2025, [OLD, notst, SINGLE]), 2025)
    show("two student parents", home(2025, [OLD, STUDENT, STUDENT]), 2025)
    near = ([{"age": 40, "private_pension_income": 4826.6}], [{"age": 6}], {})
    show("own claim rises, award falls", home(2025, [OLD, STUDENT, near]), 2025)
    show("pensioner doesn't claim", home(2025, [([{"age": 75}], [], {"would_claim_council_tax_reduction": False}), STUDENT, SINGLE]), 2025)
    neg = ([{"age": 40, "in_HE": True, "private_pension_income": 7000.0, "self_employment_income": -3000.0}], [{"age": 6}], {})
    show("student with a trading loss", home(2025, [OLD, neg, SINGLE]), 2025)
    law = home(2025, [OLD, STUDENT, SINGLE])
    for p, cat in (("f0a0", "NOT_DISREGARDED"), ("f1a0", "STUDENTS_ETC"), ("f2a0", "NOT_DISREGARDED")):
        law["people"][p]["council_tax_resident_interest"] = {2025: "STATUTORY_SECURE_OR_INTRODUCTORY_TENANT"}
        law["people"][p]["council_tax_liability_disregard_category"] = {2025: cat}
    show("interests entered", law, 2025)
    # reforms
    kids4 = ([{"age": 40, "private_pension_income": 12000.0}], [{"age": a} for a in (1, 2, 3, 4)], {})
    amt = lambda s, y, r=None: (lambda sim: float(sim.calculate(V, y)[0]))(Simulation(situation=copy.deepcopy(s), reform=r))
    s = home(2025, [kids4], tax=2000.0)
    r = {"gov.dwp.tax_credits.child_tax_credit.limit.child_count": {"2025-01-01.2026-12-31": 3}}
    r2 = {"gov.local_authorities.newham.council_tax_reduction.working_age.applicable_amount.child_limit": {"2025-01-01.2026-12-31": 4}}
    lines.append(f"four children Newham 2025 child amounts / 4402.32: {amt(s, 2025)/4402.32:.4f}; CTC limit 3: {amt(s, 2025, r)/4402.32:.4f}; Newham limit 4: {amt(s, 2025, r2)/4402.32:.4f}")
    merton = home(2026, [([{"age": 40, "employment_income": 12000.0, "weekly_hours": 12.0}], [{"age": 7}], {})], "MERTON", 2000.0, tenure_type="OWNED_OUTRIGHT")
    show("Merton worked household", merton, 2026)
    warnings.warn("figures\n" + "\n".join("ZZ " + l for l in lines))


@pytest.mark.parametrize("year", sorted(CHILD))
def test_single_family_homes(year):
    """Child amounts worked again from the schemes' words, all four councils in one simulation, plus homes elsewhere."""
    r = np.random.default_rng(year)
    people, units, houses, want, where_ = {}, {}, {}, [], []
    places = [("LONDON", c) for c in COUNCILS] * 4 + [("LONDON", "OXFORD"), ("WALES", "NEWHAM"), ("SCOTLAND", "MERTON"), ("NORTHERN_IRELAND", "WESTMINSTER"), ("SOUTH_EAST", "MAIDSTONE"), ("LONDON", "HACKNEY")]
    for h in range(300):
        region, council = places[h % len(places)]
        n = int(r.integers(0, 6))
        born = sorted({int(f"{int(r.integers(max(2012, year - 14), year + 1)):04d}{int(r.integers(1, 4)):02d}{int(r.integers(1, 28)):02d}") for _ in range(n)})
        if year >= 2018 and r.random() < 0.6 and n:
            born = sorted(set(born[:-1]) | {int(r.choice([20170401, 20170402, 20170405, 20170406]))})
        pensioner = r.random() < 0.15
        people[f"h{h}p"] = {"age": {year: 78 if pensioner else 40}, "private_pension_income": {year: float(r.integers(-1, 14) * 1500 if r.random() < 0.9 else 0)}}
        if people[f"h{h}p"]["private_pension_income"][year] < 0:
            people[f"h{h}p"]["private_pension_income"][year] = 0.0
        ms = [f"h{h}p"]
        order = list(born)
        r.shuffle(order)
        for i, b in enumerate(order):
            people[f"h{h}c{i}"] = {"age": {year: max(0, year - b // 10000)}, "date_of_birth": {year: int(b)}}
            ms.append(f"h{h}c{i}")
        units[f"h{h}"] = {"members": ms, "would_claim_uc": {year: bool(r.random() < 0.2)}, "would_claim_council_tax_reduction": {year: True}}
        houses[f"h{h}"] = {"members": ms, "region": {year: region}, "local_authority": {year: council}, "tenure_type": {year: "OWNED_OUTRIGHT"}, "council_tax": {year: float(r.choice([0, 900, 2000]))}, "savings": {year: 0.0}}
        k = len(born)
        limited = k
        if council == "KINGSTON_UPON_THAMES" and year >= 2017:
            limited = sum(1 for i, b in enumerate(born) if i < 2 or b <= 20170401)
        if council == "NEWHAM" and 2017 <= year <= 2025:
            limited = sum(1 for i, b in enumerate(born) if i < 2 or b < 20170406)
        fam = 17.45 if k and (year <= 2016 or (year == 2017 and council == "WESTMINSTER")) else 0
        ours = region == "LONDON" and council in COUNCILS and not pensioner
        want.append(52 * (limited * CHILD[year] + fam) if ours else 0)
        where_.append((region, council, pensioner, k))
    s = {"people": people, "benunits": units, "households": houses}
    names = [V, "council_tax_benefit", "newham_council_tax_reduction", "universal_credit"]
    out = []
    for main in (True, False):
        sim = Simulation(situation=copy.deepcopy(s))
        if main:
            sim.set_input(V, year, np.zeros(300))
        out.append({v: np.asarray(sim.calculate(v, year), dtype=float) for v in names + ["household_net_income"]})
    b, a = out
    bad = [(i, where_[i], a[V][i], want[i]) for i in range(300) if abs(a[V][i] - want[i]) > 0.02]
    assert not bad, bad[:5]
    d = a["council_tax_benefit"] - b["council_tax_benefit"]
    assert (d >= -0.005).all()
    same = np.array([w == 0 for w in want]) | (a["universal_credit"] > 0)
    assert np.abs(d[same]).max() == 0
    assert (d > 1).sum() > 15
    assert np.allclose(a["household_net_income"] - b["household_net_income"], d, atol=0.02)
    assert np.array_equal(a["universal_credit"], b["universal_credit"])


@pytest.mark.parametrize("year", [2015, 2018, 2021, 2023, 2025, 2026, 2028])
def test_shared_homes(year):
    r = np.random.default_rng(year * 7)
    people, units, houses, fam_home, council_ = {}, {}, {}, [], []
    for h in range(350):
        council = "NEWHAM" if r.random() < 0.7 else COUNCILS[int(r.choice([0, 1, 3]))]
        ms = []
        for f in range(int(r.integers(2, 5))):
            old = r.random() < 0.35
            mine = []
            for a in range(1 + int(r.random() < 0.3)):
                study = r.random() < 0.45
                p = {"age": int(r.integers(68, 85) if old else r.integers(19, 60)), "is_household_head": f == 0 and a == 0}
                if study:
                    p["in_HE"] = True
                p["private_pension_income"] = float(r.integers(0, 14) * 900)
                if not old and r.random() < 0.3:
                    p["employment_income"], p["weekly_hours"] = float(r.integers(0, 20) * 900), 20.0
                people[f"h{h}f{f}a{a}"] = {k: {year: v} for k, v in p.items()}
                mine.append(f"h{h}f{f}a{a}")
            for c in range(int(r.choice([0, 0, 1, 2, 3]))):
                people[f"h{h}f{f}c{c}"] = {"age": {year: int(r.integers(0, 16))}, "is_household_head": {year: False}}
                mine.append(f"h{h}f{f}c{c}")
            u = {"would_claim_uc": bool(not old and r.random() < 0.35), "would_claim_council_tax_reduction": bool(r.random() < 0.9)}
            if f:
                u["liable_for_share_of_household_rent"] = bool(r.random() < 0.85)
            units[f"h{h}f{f}"] = {"members": mine, **{k: {year: v} for k, v in u.items()}}
            ms += mine
            fam_home.append(h)
            council_.append(council)
        houses[f"h{h}"] = {"members": ms, "region": {year: "LONDON"}, "local_authority": {year: council}, "tenure_type": {year: "RENT_PRIVATELY"}, "council_tax": {year: float(r.choice([1200, 1800, 2345.67]))}, "savings": {year: 0.0}}
    s = {"people": people, "benunits": units, "households": houses}
    n = len(units)
    locals_ = ["merton_council_tax_reduction", "kingston_upon_thames_council_tax_reduction", "newham_council_tax_reduction", "westminster_council_tax_reduction"]
    out = []
    for main in (True, False):
        sim = Simulation(situation=copy.deepcopy(s))
        if main:
            sim.set_input(V, year, np.zeros(n))
        v = {k: np.asarray(sim.calculate(k, year), dtype=float) for k in locals_ + ["council_tax_benefit", "council_tax_reduction_pensioner", V, "universal_credit"]}
        v["net"] = np.asarray(sim.calculate("household_net_income", year), dtype=float)
        v["tax"] = np.asarray(sim.calculate("council_tax_reduction_maximum_eligible_liability", year), dtype=float)
        out.append(v)
    b, a = out
    home_, council_ = np.array(fam_home), np.array(council_)
    pens = a["council_tax_reduction_pensioner"] > 0
    x, y = a["council_tax_benefit"], b["council_tax_benefit"]
    for k in locals_:
        assert (a[k] >= b[k] - 0.005).all(), k
    tx, ty = np.bincount(home_, x), np.bincount(home_, y)
    assert (tx >= ty - 0.01).all()
    assert (tx <= a["tax"] + 0.01).all()
    assert np.array_equal(x[pens], y[pens])
    assert np.allclose(a["net"] - b["net"], tx - ty, atol=0.03)
    lose, gain = np.flatnonzero(x < y - 0.01), x > y + 0.01
    own_rises = 0
    for i in lose:
        same = home_ == home_[i]
        assert council_[i] == "NEWHAM" and not pens[i]
        assert ((x > 0) & pens & same).any() and (gain & same).any()
        own_rises += a["newham_council_tax_reduction"][i] > b["newham_council_tax_reduction"][i] + 0.01
    # everyone who gains has a child amount and no Universal Credit award
    assert ((a[V] > 0) & ~(a["universal_credit"] > 0))[gain].all()
    warnings.warn(f"figures\nZZ shared {year}: families {n}, gain {gain.sum()}, lose {len(lose)}, of them own claim rose {own_rises}")
    assert gain.sum() > 10
