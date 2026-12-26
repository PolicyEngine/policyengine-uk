import hashlib
from collections import Counter

import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario

HAS = "carer_additional_people_count" in system.variables
RATE, SUP, ADD = 86.45, 11.70, 10.40
OUT = """household_net_income hbai_household_net_income household_benefits gov_spending gov_tax gov_balance
household_tax income_tax national_insurance universal_credit housing_benefit pension_credit council_tax_benefit
carers_allowance carer_support_payment carer_support_payment_pre_overlap scottish_carer_supplement
pre_budget_change_household_benefits hbai_benefits oxford_council_tax_reduction child_benefit in_poverty_bhc
equiv_hbai_household_net_income benefit_cap_reduction""".split()
OUT = [v for v in OUT if v in system.variables]


def build(homes, years):
    s = dict(people={}, benunits={}, households={})
    for i, (hh, fams) in enumerate(homes):
        mem = []
        for f, (bu, people) in enumerate(fams):
            names = []
            for k, p in enumerate(people):
                n = f"p{i}_{f}_{k}"
                names.append(n)
                s["people"][n] = {
                    a: ({y: v for y in years} if not isinstance(v, dict) else v)
                    for a, v in p.items()
                    if a in system.variables
                }
            s["benunits"][f"b{i}_{f}"] = dict(members=names, **{a: {y: v for y in years} for a, v in bu.items()})
            mem += names
        s["households"][f"h{i}"] = dict(members=mem, **{a: {y: v for y in years} for a, v in hh.items()})
    return s


LAS = ["OXFORD", "MERTON", "NEWHAM", "WESTMINSTER", "KINGSTON_UPON_THAMES", "LEEDS"]


def draw(seed, n, supplied=False, count=0, weeks=False):
    r = np.random.default_rng(seed)
    c = lambda *x: x[r.integers(len(x))]
    homes, kinds = [], []
    for i in range(n):
        nation = c("SCOTLAND", "SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND")
        la = dict(SCOTLAND="GLASGOW_CITY", ENGLAND=c(*LAS), WALES="CARDIFF", NORTHERN_IRELAND="BELFAST")[nation]
        kind = c("single", "couple", "lone parent", "two families", "pensioner", "loss", "student age")

        def adult(age):
            p = dict(
                age=int(age),
                care_hours=float(c(0, 20, 34, 35, 35, 50)),
                would_claim_carers_allowance=bool(r.random() < 0.8),
                employment_income=float(c(0, 0, 0, 5000, 204 * 52, 204 * 52 + 1, 30000)),
                self_employment_income=float(c(0, 0, 0, -3000)) if kind != "loss" else -8000.0,
                private_pension_income=float(c(0, 0, 0, 4000, 16000)),
                state_pension=float(c(0, 50, 86.44, 86.45, 100, 241.30)) * 52 if age >= 67 else 0.0,
                maternity_allowance=float(c(0, 0, 0, 0, 0, 40)) * 52 if age < 45 else 0.0,
                carer_additional_people_count=int(c(0, 1, 1, 2, 3)) if count else 0,
            )
            if supplied:
                p["carer_support_payment"] = float(c(0, 0, 1, 13, 26, 52)) * RATE
            if weeks:
                p["carer_additional_person_weeks"] = int(c(-1, -1, 0, 13, 52, 60))
            return p

        kids = lambda k: [
            dict(age=int(r.integers(0, 16)), **({"carer_support_payment": 0.0} if supplied else {})) for _ in range(k)
        ]
        a = r.integers(25, 60)
        bu = lambda: dict(would_claim_uc=bool(r.random() < 0.8), claims_all_entitled_benefits=True)
        fams = {
            "single": lambda: [(bu(), [adult(a)])],
            "couple": lambda: [(bu(), [adult(a), adult(a + 1)] + kids(r.integers(0, 3)))],
            "lone parent": lambda: [(bu(), [adult(a)] + kids(r.integers(1, 4)))],
            "two families": lambda: [(bu(), [adult(a), adult(a)]), (bu(), [adult(r.integers(20, 25))])],
            "pensioner": lambda: [(bu(), [adult(r.integers(67, 90)) for _ in range(r.integers(1, 3))])],
            "loss": lambda: [(bu(), [adult(a)])],
            "student age": lambda: [(bu(), [adult(r.integers(16, 20))])],
        }[kind]()
        homes.append(
            (dict(country=nation, local_authority=la, council_tax=float(c(0, 1200, 1800, 3000)), rent=float(c(0, 6000, 10000)), savings=float(c(0, 5000, 20000))), fams)
        )
        kinds.append((nation, la, kind))
    return homes, kinds


def digest(sim, year):
    h = hashlib.sha256()
    tot = 0.0
    for v in OUT:
        x = np.asarray(sim.calculate(v, year)).astype(np.float32)
        h.update(x.tobytes())
        tot += float(x.sum())
    return h.hexdigest()[:10], round(tot, 2)


def test_a_default_same():
    rows = [f"HAS={HAS} outputs={len(OUT)}"]
    ref = Scenario(parameter_changes={"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": 300, "gov.social_security_scotland.carer_support_payment.supplement": 20})
    zero = Scenario(parameter_changes={"gov.social_security_scotland.carer_support_payment.rate": 0})
    dis = Scenario(parameter_changes={"gov.contrib.policyengine.disable_simulated_benefits": True})
    for y in range(2015, 2032):
        cells = []
        for sup in (False, True):
            homes, _ = draw(9100 + y, 90, supplied=sup)
            cells.append(digest(Simulation(situation=build(homes, [y])), y))
        if y in (2026, 2028):
            for name, sc in dict(ref=ref, zero=zero).items():
                try:
                    cells.append((name, digest(Simulation(situation=build(homes, [y]), scenario=sc), y)))
                except Exception as e:
                    cells.append((name, repr(e)[:80]))
        rows.append(f"{y} {cells}")
    pytest.fail("\n".join(rows), pytrace=False)


def test_b_weeks():
    """Awards built from weeks and a constant weekly overlap; the right answer is known."""
    rows, bad, n = [], [], 0
    for y in (2025, 2026, 2027, 2030) if HAS else (2026,):
        p = system.parameters(f"{y}-06-01").gov.social_security_scotland
        rate, sup = float(p.carer_support_payment.rate), float(p.carer_support_payment.supplement)
        add = float(p.carer_additional_person_payment.rate) if HAS else 0
        rows.append(f"{y} rate={rate} sup={sup} add={add}")
        homes, truth = [], []
        for nation in ("SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"):
            for hours in (0, 35):
                for src, age in (("state_pension", 72), ("maternity_allowance", 30), ("esa_contrib", 45)):
                    for o in (0, 0.01, 50, 77.77, round(rate - 0.01, 2), rate, 241.3):
                        for w in (0, 1, 7, 13, 25, 26, 51, 52):
                            person = dict(age=age, care_hours=float(hours), would_claim_carers_allowance=True, carer_additional_people_count=2, carer_support_payment=w * max(rate - o, 0))
                            person.update(state_pension=0.0, maternity_allowance=0.0, esa_contrib=0.0)
                            person[src] = o * 52
                            homes.append((dict(country=nation), [({}, [person])]))
                            truth.append((2 * add * w if o < rate else 0, (sup * w if o < rate else 0), (nation, hours, src, o, w)))
        s = Simulation(situation=build(homes, [y]))
        t = np.array([a[0] for a in truth])
        n += len(t)
        if HAS:
            g = s.calculate("carer_additional_person_payment", y)
            off = np.abs(g - t) > 0.02
            for j in np.where(off)[0]:
                bad.append((y, truth[j][2], round(float(g[j]), 2), round(float(t[j]), 2)))
        g = s.calculate("scottish_carer_supplement", y)
        t = np.array([a[1] for a in truth])
        rows.append(f"  supplement wrong in {(np.abs(g - t) > 0.02).sum()} of {len(t)}; examples " + str([(truth[j][2], round(float(g[j]), 2), round(float(t[j]), 2)) for j in np.where(np.abs(g - t) > 0.02)[0][[0, 3, 60]]] if y == 2026 else ""))
    rows.append(f"additional payment wrong {len(bad)} of {n}")
    rows.append(str(Counter((b[0], b[1][2], b[1][3], b[1][4]) for b in bad).most_common(12)))
    rows += [str(b) for b in bad[:10]]
    pytest.fail("\n".join(rows), pytrace=False)


def test_c_who_moves():
    if not HAS:
        pytest.skip("main")
    rows = []
    for y in (2024, 2025, 2026, 2027, 2029):
        for sup in (False, True):
            homes, kinds = draw(500 + y + sup, 260, supplied=sup, count=1, weeks=(y == 2027))
            off = [(h, [(b, [dict(p, carer_additional_people_count=0) for p in ps]) for b, ps in f]) for h, f in homes]
            a, b = (Simulation(situation=build(x, [y])) for x in (off, homes))
            pay = b.calculate("carer_additional_person_payment", y, map_to="household")
            d = b.calculate("household_net_income", y) - a.calculate("household_net_income", y)
            paid = pay > 0
            odd = [(kinds[j], round(float(pay[j]), 2), round(float(d[j]), 2)) for j in np.where(np.abs(d - pay) > 0.02)[0]]
            rows.append(f"{y} supplied={sup} paid={int(paid.sum())} {dict(Counter(k[0][:3] for k, q in zip(kinds, paid) if q))} kinds={len({k[2] for k, q in zip(kinds, paid) if q})} max={d.max():.2f} min={d.min():.2f} odd={odd[:4]} n_odd={len(odd)}")
            if y == 2026:
                moved = []
                for v, var in system.variables.items():
                    if var.value_type not in (float, bool, int) or var.definition_period != "year":
                        continue
                    try:
                        p, q = np.asarray(a.calculate(v, y)), np.asarray(b.calculate(v, y))
                        if p.shape == q.shape and np.abs(p.astype(float) - q.astype(float)).max() > 0.011:
                            moved.append(v)
                    except Exception:
                        pass
                rows.append(f"  moved({len(moved)}): " + " ".join(moved)[:340])
                rows.append("   " + " ".join(moved)[340:700])
                rows.append("   " + " ".join(moved)[700:1050])
    pytest.fail("\n".join(rows), pytrace=False)


def test_d_cases():
    rows = []

    def one(years=(2026,), hh=None, bu=None, scenario=None, kids=(), **p):
        base = dict(age=40, care_hours=35.0, would_claim_carers_allowance=True, carer_additional_people_count=1)
        base.update(p)
        return Simulation(situation=build([(dict(dict(country="SCOTLAND"), **(hh or {})), [(bu or {}, [base] + [dict(age=k) for k in kids])])], list(years)), **({"scenario": scenario} if scenario else {}))

    def show(label, s, y=2026, vs=("carer_support_payment", "scottish_carer_supplement", "carer_additional_person_payment")):
        rows.append(f"{label} {y}: " + " ".join(f"{v}={np.round(np.asarray(s.calculate(v, y), float), 2).tolist()}" for v in vs if v in system.variables))

    show("1 week Scot", one(carer_support_payment=RATE))
    show("13 weeks Scot", one(carer_support_payment=13 * RATE))
    show("NI mover pension 50", one(hh=dict(country="NORTHERN_IRELAND"), age=72, state_pension=2600.0, carer_support_payment=13 * (RATE - 50)))
    s = one(carer_support_payment={2026: 13 * RATE}, carer_additional_person_weeks={2026: 13})
    for y in (2026, 2027):
        show("weeks=13 entered for 2026 only", s, y)
    s = one(carer_support_payment={2026: 13 * RATE})
    show("no weeks entered", s, 2027)
    for w in (-5, 0, 52, 53, 400):
        show(f"weeks={w}", one(carer_additional_person_weeks=w), vs=("carer_additional_person_payment",))
    show("count=-2", one(carer_additional_people_count=-2), vs=("carer_additional_person_payment",))
    show("ESA 26 weeks x 60 then nothing (law 52 wks)", one(esa_contrib=26 * 60.0))
    show("gross 13wk supplied + pension 50/wk", one(age=72, carer_support_payment_pre_overlap=13 * RATE, state_pension=2600.0))
    show("CSP above year", one(carer_support_payment=5200.0))
    if HAS:
        show("reform add 20", one(scenario=Scenario(parameter_changes={"gov.social_security_scotland.carer_additional_person_payment.rate": 20})))
    show("reform csp rate 0", one(scenario=Scenario(parameter_changes={"gov.social_security_scotland.carer_support_payment.rate": 0})))
    V = ("universal_credit", "oxford_council_tax_reduction", "council_tax_benefit", "carer_additional_person_payment", "household_net_income", "hbai_household_net_income", "hbai_benefits", "household_benefits", "gov_spending", "pre_budget_change_household_benefits", "oxford_council_tax_reduction_universal_credit_income")
    for age in (35, 39):
        for cnt in (0, 1):
            show(f"Oxford age {age} count {cnt}", one(age=age, care_hours=0.0, is_carer_for_benefits=True, carers_allowance=0.0, would_claim_carers_allowance=False, carer_support_payment=1123.85, scottish_carer_supplement=152.10, carer_additional_people_count=cnt, kids=(5, 8), bu=dict(would_claim_uc=True, claims_all_entitled_benefits=True, uc_housing_costs_element=10000.0, uc_deduction_rate=0.0), hh=dict(country="ENGLAND", local_authority="OXFORD", council_tax=1800.0, savings=0.0)), vs=V)
    if HAS:
        rows.append("rates " + str([(y, round(float(system.parameters(f"{y}-06-01").gov.social_security_scotland.carer_additional_person_payment.rate), 2)) for y in range(2024, 2034)]))
    # couple: each says 35 hours and one further person
    c = Simulation(situation=build([(dict(country="SCOTLAND"), [({}, [dict(age=40, care_hours=35.0, would_claim_carers_allowance=True, carer_additional_people_count=1), dict(age=41, care_hours=35.0, would_claim_carers_allowance=True, carer_additional_people_count=1)]), ({}, [dict(age=22, care_hours=35.0, would_claim_carers_allowance=True, carer_additional_people_count=2)])])], [2026]))
    show("couple + grown child", c)
    pytest.fail("\n".join(rows), pytrace=False)
