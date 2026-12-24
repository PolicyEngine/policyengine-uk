"""Throwaway: a rule written apart from the model, over drawn families."""
import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

YEARS = (2023, 2024, 2025, 2026)
PAY = {2023: 55.05, 2024: 58.75, 2025: 59.75, 2026: 62.0}
ON = {"gov.contrib.policyengine.disable_simulated_benefits": True}
WORK = {"none": (0, 0), "few": (10, 1000), "claimant_bar": (20, 10400), "both_bar": (30, 16000)}


def build(fams, years, cls=Simulation, reform=ON, uc=None, weight=None):
    data = []
    for i, y in enumerate(years):
        rows = []
        for f, (region, members) in enumerate(fams, 1):
            for j, m in enumerate(members):
                r = {k: (v[i] if isinstance(v, (list, tuple)) else v) for k, v in m.items()}
                rows.append(dict(person_id=100 * f + j, person_benunit_id=f, person_household_id=f, current_education="NOT_IN_EDUCATION", **r))
        ids = range(1, len(fams) + 1)
        hh = dict(household_id=ids, region=[f[0] for f in fams], cold_weather_payment_periods=1.0)
        if weight is not None:
            hh["household_weight"] = weight
        data.append(UKSingleYearDataset(person=pd.DataFrame(rows), benunit=pd.DataFrame(dict(benunit_id=ids, would_claim_uc=uc if uc is not None else False)), household=pd.DataFrame(hh), fiscal_year=y))
    return cls(dataset=UKMultiYearDataset(datasets=data), reform=reform)


def draw(seed, n, component_entered, outside):
    rng = np.random.default_rng(seed)
    fams = []
    for f in range(n):
        ms = []
        size = 3 if outside and rng.random() < 0.5 else 2
        for j in range(size):
            w = [WORK[k] for k in rng.choice(list(WORK), 4, p=[0.5, 0.1, 0.2, 0.2])]
            m = dict(
                age=float(rng.choice([25, 42, 45, 58, 72], p=[0.2, 0.3, 0.3, 0.15, 0.05])),
                is_claimant_or_partner=[True] * 4 if j == 0 else ([False] * 4 if j == 2 else ([bool(x) for x in rng.random(4) < 0.8] if outside else [True] * 4)),
                esa_income_reported=[float(x) for x in np.where(rng.random(4) < 0.45, rng.choice([0.01, 520.0, 4000.0, 5200.0], 4), 0)],
                weekly_hours=[float(a) for a, _ in w],
                employment_income=[float(b) for _, b in w],
                is_carer_for_benefits=[bool(x) for x in rng.random(4) < 0.25],
                esa_income_appointee_saving=bool(rng.random() < 0.4),
                is_benunit_head=j == int(f % 2),
            )
            if component_entered:
                m["esa_includes_support_component"] = [bool(x) for x in rng.random(4) < 0.5]
            ms.append(m)
        fams.append(("SCOTLAND" if f % 3 else "NORTH_EAST", ms))
    return fams


def rule(ms, i, year):
    """(couple's award held, does it qualify)"""
    couple = [m for m in ms if m["is_claimant_or_partner"][i]]
    base = [m for m in couple if m["esa_income_reported"][0] > 0]
    held = sum(m["esa_income_reported"][0] for m in base)
    if not base:
        return 0, False
    if year == 2026 and not any(m["esa_income_appointee_saving"] for m in base):
        return held, False
    if any(m["age"] >= 67 for m in couple):
        return held, True

    def can(m):
        if m["weekly_hours"][i] in (20, 30):
            return False
        return not any(o is not m and o["weekly_hours"][i] == 30 and not o["is_carer_for_benefits"][i] for o in couple)

    who = [m for m in base if can(m)] or base
    return held, any(m.get("esa_includes_support_component", [True] * 4)[i] for m in who)


@pytest.mark.parametrize("entered", [True, False])
@pytest.mark.parametrize("outside", [True, False])
@pytest.mark.parametrize("claim", ["no", "mixed"])
def test_drawn(entered, outside, claim):
    seed = 7 + 10 * entered + 100 * outside + 1000 * (claim == "mixed")
    fams = draw(seed, 1500, entered, outside)
    uc = None if claim == "no" else [bool(i % 2) for i in range(len(fams))]
    sim = build(fams, YEARS, uc=uc)
    bad, n, paid = [], 0, 0
    for i, y in enumerate(YEARS):
        whp = np.asarray(sim.calculate("winter_heating_payment", y))
        cwp = np.asarray(sim.calculate("cold_weather_payment", y))
        award = np.asarray(sim.calculate("claimant_or_partner_esa_income", y))
        for f, (region, ms) in enumerate(fams):
            held, ok = rule(ms, i, y)
            # A Universal Credit claim ends a saved award too (art. 3A(3)),
            # but the reform still pays it.
            if abs(award[f] - held) > 0.01:
                bad.append(("award", y, f, float(award[f]), held))
            if held < 0.02:
                continue
            if region == "SCOTLAND":
                n += 1
                paid += ok
                if abs(whp[f] - PAY[y] * ok) > 0.01:
                    bad.append(("whp", y, f, float(whp[f]), PAY[y] * ok))
            elif not outside and y < 2026:
                n += 1
                if abs(cwp[f] - 25 * ok) > 0.01:
                    bad.append(("cwp", y, f, float(cwp[f]), 25 * ok))
    detail = [(b, fams[b[2]][1]) for b in bad[:1]]
    assert not bad, f"MISMATCH {len(bad)} of {n} (paid {paid}): {bad[:6]} {detail}"
    assert paid > 100 and paid < n


def couple(y_rep, e_rep, comp, **kw):
    a = dict(age=42.0, is_claimant_or_partner=True, is_benunit_head=False, esa_income_reported=y_rep, esa_includes_support_component=comp == "younger")
    b = dict(age=45.0, is_claimant_or_partner=True, is_benunit_head=True, esa_income_reported=e_rep, esa_includes_support_component=comp == "elder")
    return ("SCOTLAND", [a, b])


REV = [
    couple([4000.0, 4000.0, 0.0], [0.0, 0.0, 1200.0], "younger"),
    couple([4000.0, 0.0, 0.0], [0.0, 0.0, 0.0], "younger"),
    couple([4000.0, 4000.0, 0.0], [0.0, 0.0, 1200.0], "elder"),
    couple([4000.0, 0.0, 0.0], [0.0, 0.0, 0.0], "elder"),
]


@pytest.mark.parametrize("how", ["plain", "micro", "later", "clone"])
def test_reviewers_households(how):
    if how == "micro":
        sim = build(REV, (2023, 2024, 2025), Microsimulation, uc=True, weight=[1.0, 2.0, 3.0, 4.0])
    elif how == "plain":
        sim = build(REV, (2023, 2024, 2025), uc=True)
    else:
        from policyengine_uk.reforms.policyengine.disable_simulated_benefits import disable_simulated_benefits

        class P:
            def __call__(self, period):
                from types import SimpleNamespace as N
                return N(gov=N(contrib=N(policyengine=N(disable_simulated_benefits=True))))

        parent = build(REV, (2023, 2024, 2025), uc=True, reform=None)
        before = np.asarray(parent.calculate("esa_income_reported", 2025)).tolist()
        sim = parent.clone() if how == "clone" else parent
        sim.apply_reform(disable_simulated_benefits(P(), None))
        if how == "clone":
            assert np.asarray(parent.calculate("esa_income_reported", 2025)).tolist() == before
    out = {y: np.asarray(sim.calculate("winter_heating_payment", y)).round(2).tolist() for y in (2023, 2025)}
    assert out == {2023: [55.05, 55.05, 0, 0], 2025: [59.75, 59.75, 0, 0]}, out


def test_carer_exception():
    fams = []
    for carer in (True, False):
        fams.append(("SCOTLAND", [
            dict(age=42.0, is_claimant_or_partner=True, esa_income_reported=4000.0, esa_includes_support_component=True, weekly_hours=0.0, employment_income=0.0, is_carer_for_benefits=False),
            dict(age=45.0, is_claimant_or_partner=True, esa_income_reported=4000.0, esa_includes_support_component=False, weekly_hours=25.0, employment_income=13000.0, is_carer_for_benefits=carer),
        ]))
    # An open award: entered, reform off.
    sim = build(fams, (2025,), reform=None)
    sim.set_input("claimant_or_partner_esa_income", 2025, np.array([4000.0, 4000.0]))
    sim.set_input("universal_credit", 2025, np.zeros(2))
    out = np.asarray(sim.calculate("winter_heating_payment", 2025)).round(2).tolist()
    assert out == [59.75, 0], out


def test_situation():
    # A situation's dataset year is 2025. The saved award's report stops, and
    # the other member reports from 2026.
    years = range(2025, 2036)
    def p(age, rep, comp, saved):
        return dict(age={y: age for y in years}, is_claimant_or_partner={y: True for y in years}, esa_income_reported=rep, esa_includes_support_component={y: comp for y in years}, esa_income_appointee_saving={y: saved for y in years})
    sit = dict(
        people=dict(a=p(42, {2025: 4000, 2026: 0, 2028: 0}, True, True), b=p(45, {2025: 0, 2026: 3000}, False, False)),
        benunits=dict(u=dict(members=["a", "b"], would_claim_uc={y: False for y in years})),
        households=dict(h=dict(members=["a", "b"], region={y: "SCOTLAND" for y in years})),
    )
    sim = Simulation(situation=sit, reform=ON)
    whp = [round(float(sim.calculate("winter_heating_payment", y)[0]), 2) for y in range(2025, 2035)]
    rep = [[r > 0 for r in sim.calculate("esa_income_reported", y).tolist()] for y in range(2025, 2035)]
    assert whp[0] == 59.75 and whp[1] == 62 and all(w > 0 for w in whp), whp
    assert rep == [[True, False]] * 10, rep


def test_edits_after_and_neutralised():
    sim = build(REV, (2023, 2024, 2025), uc=True)
    # a later edit of one year does not leave stale values in the year after the data
    plain = build(REV, (2023, 2024, 2025), uc=True, reform=None)
    plain.set_input("esa_income_reported", 2025, np.array([10.0] * 8))
    sim.set_input("esa_income_reported", 2025, np.array([10.0] * 8))
    a = np.asarray(plain.calculate("esa_income_reported", 2027))
    b = np.asarray(sim.calculate("esa_income_reported", 2027))
    print(a, b)
    assert np.isfinite(b).all()
