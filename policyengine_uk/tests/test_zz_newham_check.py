import numpy as np
import pytest
from policyengine_uk import Simulation

V = "council_tax_reduction_local_working_age_child_amounts"
CLAIM = {"would_claim_council_tax_reduction": True}
RENT = {**CLAIM, "liable_for_share_of_household_rent": True}


def situation(year, homes):
    """Each home: (council, household extras, [(unit inputs, [person inputs])])."""
    people, units, houses = {}, {}, {}
    y = lambda d: {k: {year: v} for k, v in d.items()}
    for h, (council, extra, families) in enumerate(homes):
        everyone = []
        for f, (unit, members) in enumerate(families):
            names = [f"h{h}f{f}p{i}" for i in range(len(members))]
            for i, (n, m) in enumerate(zip(names, members)):
                people[n] = y({**m, "is_household_head": f == 0 and i == 0})
            units[f"h{h}f{f}"] = {"members": names, **y(unit)}
            everyone += names
        house = {"region": "LONDON", "local_authority": council, "tenure_type": "RENT_PRIVATELY",
                 "council_tax": 1800.0, "savings": 0.0, **extra}
        houses[f"h{h}"] = {"members": everyone, **y(house)}
    return {"people": people, "benunits": units, "households": houses}


def sim(year, homes, zero=False, reform=None):
    s = Simulation(situation=situation(year, homes), reform=reform)
    if zero:
        s.set_input(V, year, np.zeros(sum(len(h[2]) for h in homes)))
    return s


def get(s, v, year):
    return np.round(np.asarray(s.calculate(v, year), dtype=float), 2).tolist()


def review(student={}, child=True, single_uc=True, council="NEWHAM", students=1, **extra):
    st = [{"age": 40, "in_HE": True, "private_pension_income": 7000.0, **student}]
    st += [{"age": 40, "in_HE": True, **student}] * (students - 1)
    st += [{"age": 6}] if child else []
    return (council, extra, [
        ({**CLAIM, "would_claim_uc": False}, [{"age": 75}]),
        ({**RENT, "would_claim_uc": False}, st),
        ({**RENT, "would_claim_uc": single_uc}, [{"age": 25}]),
    ])


def interests():
    c, e, f = review()
    t = {"council_tax_resident_interest": "NON_INFERIOR_LEASEHOLDER"}
    cat = ["NOT_DISREGARDED", "STUDENTS_ETC", "NOT_DISREGARDED"]
    f = [(u, [{**m, **({**t, "council_tax_liability_disregard_category": k} if m["age"] > 18 else {})} for m in ms])
         for (u, ms), k in zip(f, cat)]
    return (c, e, f)


def lone(council, income, year_bill=2000.0, **extra):
    return (council, {"council_tax": year_bill, "tenure_type": "OWNED_OUTRIGHT", **extra},
            [({**CLAIM, "would_claim_uc": False}, [{"age": 40, **income}, {"age": 7}])])


def test_report():
    out = []
    def show(name, year, homes, **k):
        try:
            s = sim(year, homes, **k)
            out.append(f"{name} {year}: ctb {get(s, 'council_tax_benefit', year)} home {get(s, 'council_tax_reduction', year)} aa {get(s, 'council_tax_reduction_applicable_amount', year)}")
        except Exception as e:
            out.append(f"{name} {year}: {type(e).__name__} {str(e)[:150]}")
    for year in (2015, 2016, 2019, 2022, 2024, 2025, 2026, 2030):
        show("review", year, [review()])
    show("no child", 2025, [review(child=False)])
    show("single no UC", 2025, [review(single_uc=False)])
    show("interests", 2025, [interests()])
    show("student couple", 2025, [review(students=2)])
    show("student couple no child", 2025, [review(students=2, child=False)])
    for c in ("MERTON", "WESTMINSTER", "KINGSTON_UPON_THAMES", "CAMDEN"):
        show(c, 2025, [review(council=c)])
    show("not a student", 2025, [review(student={"in_HE": False})])
    show("two homes", 2025, [review(council="MERTON"), review(), review(child=False)])
    show("worker", 2026, [lone("MERTON", {"employment_income": 12000.0, "hours_worked": 624.0})])
    for x in (9188.91, 9188.92, 9188.93, 0.0, -500.0, 19188.92, 17188.92):
        show(f"pension {x}", 2025, [lone("MERTON", {"private_pension_income": x}), lone("NEWHAM", {"private_pension_income": x})])
    show("loss", 2025, [lone("MERTON", {"self_employment_income": -3000.0}), lone("NEWHAM", {"self_employment_income": -3000.0})])
    for year in (2019, 2025, 2026):
        show("review zeroed", year, [review()], zero=True)
    show("student couple zeroed", 2025, [review(students=2)], zero=True)
    P = "gov.local_authorities.newham.council_tax_reduction.working_age.applicable_amount.child_or_young_person"
    for x in (0, 40, 200):
        show(f"reform child {x}", 2025, [review(), lone("MERTON", {"private_pension_income": 12000.0})], reform={P: {"2025-01-01.2025-12-31": x}})
    pytest.fail("\n".join(out))


RATE = {2016: 66.90, 2018: 66.90, 2019: 66.90, 2021: 68.60, 2024: 83.24, 2025: 84.66, 2026: 87.88}
COUNCILS = ["NEWHAM", "MERTON", "KINGSTON_UPON_THAMES", "WESTMINSTER"]


@pytest.mark.parametrize("year", [2016, 2018, 2019, 2021, 2024, 2025, 2026])
def test_own_rule(year):
    """Ordinary families: weekly amounts written from the schemes, not the helper."""
    r = np.random.default_rng(year)
    homes, want = [], []
    for _ in range(300):
        c = COUNCILS[r.integers(0, 4)]
        dobs = sorted({int(f"{y}{m:02d}{d:02d}") for y, m, d in zip(r.integers(max(2011, year - 14), year, 5), r.integers(1, 13, 5), r.integers(1, 28, 5))}
                      | ({int(r.choice([20170401, 20170402, 20170405, 20170406]))} if year > 2017 and r.random() < 0.6 else set()))
        dobs = sorted(r.choice(dobs, size=r.integers(0, len(dobs) + 1), replace=False).tolist())
        n = len(dobs)
        if year >= 2017 and c == "KINGSTON_UPON_THAMES":
            k = sum(i < 2 or b <= 20170401 for i, b in enumerate(dobs))
        elif 2017 <= year <= 2025 and c == "NEWHAM":
            k = sum(b < 20170406 or n <= 2 or i < 2 for i, b in enumerate(dobs))
        else:
            k = n
        premium = 17.45 if n and (year == 2016 or (year == 2017 and c == "WESTMINSTER")) else 0
        want.append(52 * (k * RATE[year] + premium))
        kids = [{"age": year - b // 10000, "date_of_birth": b} for b in dobs]
        homes.append((c, {}, [({**CLAIM, "would_claim_uc": False}, [{"age": 40}, *kids])]))
    got = np.asarray(sim(year, homes).calculate(V, year))
    bad = [(h[0], [m.get("date_of_birth") for m in h[2][0][1]], round(float(g), 2), round(w, 2)) for h, g, w in zip(homes, got, want) if abs(g - w) > 0.02]
    assert not bad, (len(bad), bad[:3])


@pytest.mark.parametrize("year", [2017, 2020, 2023, 2025, 2027])
def test_who_moves(year):
    r = np.random.default_rng(100 + year)
    homes, meta = [], []
    for h in range(350):
        c = r.choice(COUNCILS + ["OXFORD", "CAMDEN"], p=[0.75, 0.05, 0.05, 0.05, 0.05, 0.05])
        families = []
        for f in range(r.integers(1, 5)):
            old = r.random() < (0.5 if f == 0 else 0.15)
            adults = 1 + (r.random() < 0.35)
            uc = bool(not old and r.random() < 0.3)
            ms = [{"age": int(r.integers(70, 85) if old else r.integers(22, 60)), "in_HE": bool(not old and r.random() < 0.6),
                   "private_pension_income": float(r.integers(0, 14) * 1000), "self_employment_income": float(r.choice([0, 0, 0, 4000, -2000]))} for _ in range(adults)]
            kids = int(r.integers(1, 5)) if r.random() < 0.5 else 0
            ms += [{"age": int(r.integers(0, 15)), "is_disabled_for_benefits": False} for _ in range(kids)]
            shares = r.random() < 0.85
            unit = {"would_claim_council_tax_reduction": bool(r.random() < 0.9), "would_claim_uc": uc}
            if f and shares:
                unit["liable_for_share_of_household_rent"] = True
            families.append((unit, ms))
            meta.append((h, c, kids))
        homes.append((str(c), {"savings": float(r.choice([0, 0, 0, 5000, 9000]))}, families))
    after, before = sim(year, homes), sim(year, homes, zero=True)
    c = lambda s, v: np.asarray(s.calculate(v, year))
    home = np.array([m[0] for m in meta]); council = np.array([m[1] for m in meta]); kids = np.array([m[2] for m in meta])
    a, b = c(after, "council_tax_benefit"), c(before, "council_tax_benefit")
    pens = c(after, "council_tax_reduction_pensioner"); uc = c(after, "universal_credit") > 0
    share = c(after, "council_tax_reduction_joint_liability_share")
    up, down = a > b + 0.01, a < b - 0.01
    for v in ("newham", "merton", "kingston_upon_thames", "westminster"):
        x, y = c(after, v + "_council_tax_reduction"), c(before, v + "_council_tax_reduction")
        assert (x >= y - 0.01).all()
        assert np.allclose(x[(kids == 0) | uc | pens], y[(kids == 0) | uc | pens], atol=0.01)
    assert np.allclose(a[pens], b[pens], atol=0.01)
    assert not (up & ((kids == 0) | uc | pens)).any()
    assert not ((up | down) & np.isin(council, ["OXFORD", "CAMDEN"])).any()
    ha, hb = c(after, "council_tax_reduction"), c(before, "council_tax_reduction")
    assert (ha >= hb - 0.01).all() and (ha <= 1800.01).all()
    na, nb = c(after, "household_net_income"), c(before, "household_net_income")
    assert np.allclose(na - nb, ha - hb, atol=0.1)
    uneven = 0
    for i in np.flatnonzero(down):
        same = home == home[i]
        assert council[i] == "NEWHAM" and not pens[i]
        assert (same & pens & (a > 0)).any() and (same & up).any()
        big = same & ~pens & (share >= (share * pens * same).max()) & (a > 0)
        uneven += bool(big.any())
    print("counts", year, up.sum(), down.sum(), uneven)
    out = f"counts {year}: up {up.sum()} down {down.sum()} childless down {(down & (kids == 0)).sum()} UC down {(down & uc).sum()} with an uncut working-age family {uneven}"
    pytest.fail("ALL HELD " + out)
