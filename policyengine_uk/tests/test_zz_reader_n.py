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



def movers(y, vs):
    rows=[]
    homes, kinds = draw(77 + y, 700, supplied=True, count=1)
    homes = [(dict(h, savings=0.0), f) for h, f in homes]
    off = [(h, [(b, [dict(p, carer_additional_people_count=0) for p in ps]) for b, ps in f]) for h, f in homes]
    a, b = (Simulation(situation=build(x, [y])) for x in (off, homes))
    pay = b.calculate("carer_additional_person_payment", y, map_to="household")
    d = b.calculate("household_net_income", y) - a.calculate("household_net_income", y)
    rows.append(f"{y} paid {(pay>0).sum()} lower CTR/odd {(np.abs(d-pay)>0.02).sum()} losers {(d<-0.01).sum()} min {d.min():.2f} by {Counter(kinds[j][1] for j in np.where(np.abs(d-pay)>0.02)[0])} paid by LA {Counter(kinds[j][1] for j in np.where(pay>0)[0])}")
    rows.append(str([(kinds[j], round(float(pay[j]),2), round(float(d[j]),2)) for j in np.argsort(d)[:5]]))
    if vs:
        moved=[]
        for v, var in system.variables.items():
            if var.value_type not in (float, bool, int) or var.definition_period != "year":
                continue
            try:
                p, q = np.asarray(a.calculate(v, y)), np.asarray(b.calculate(v, y))
            except Exception:
                continue
            if p.shape == q.shape and np.abs(p.astype(float) - q.astype(float)).max() > 0.011:
                moved.append(v)
        line=""
        for v in sorted(moved):
            if len(line)+len(v) > 340:
                rows.append("  "+line); line=""
            line += v + " "
        rows.append("  "+line)
    return rows


def test_e():
    rows = movers(2026, True) + movers(2027, False)
    pytest.fail("\n".join(rows), pytrace=False)


def test_f():
    rows=[]
    V=("carer_support_payment","carer_additional_person_payment","council_tax_benefit","universal_credit","household_net_income")
    def show(l, s, y=2026):
        rows.append(f"{l} {y}: " + " ".join(f"{v}={np.round(np.asarray(s.calculate(v, y), float), 2).tolist()}" for v in V))
    def one(p, h, b, years=(2026,), sc=None):
        base=dict(age=40, care_hours=35.0, would_claim_carers_allowance=True, carer_additional_people_count=1); base.update(p)
        return Simulation(situation=build([(h, [(b, [base])])], list(years)), **({"scenario": sc} if sc else {}))
    S=dict(country="SCOTLAND")
    for extra in ({}, dict(carer_additional_person_weeks={2026: 13})):
        s=one(dict(carer_support_payment={2026: 1123.85}, **extra), S, {}, (2026, 2027))
        show(f"award of 13 weeks in 2026, whole year 2027 {list(extra)}", s, 2026); show("   ", s, 2027)
    M=dict(care_hours=0.0, would_claim_carers_allowance=False, carers_allowance=0.0, is_carer_for_benefits=True, carer_support_payment=1123.85, scottish_carer_supplement=152.1)
    for la in ("OXFORD","MERTON","NEWHAM","WESTMINSTER","KINGSTON_UPON_THAMES","LEEDS"):
        for ct in ((3000.0,) if la!="OXFORD" else (1800.0,3000.0)):
            for uc in (False, True):
                r=[]
                for n in (0, 1):
                    s=one(dict(M, employment_income=9000.0, carer_additional_people_count=n), dict(country="ENGLAND", local_authority=la, council_tax=ct, savings=0.0), dict(would_claim_uc=uc, claims_all_entitled_benefits=True))
                    r.append([round(float(s.calculate(v, 2026).sum()),2) for v in V])
                rows.append(f"{la} tax {ct} uc={uc}: {r}")
    for ct in (1800.0, 3000.0, 4500.0):
        r=[]
        for n in (0,1):
            s=Simulation(situation=build([(dict(country="ENGLAND", local_authority="OXFORD", council_tax=ct, savings=0.0), [(dict(would_claim_uc=True, claims_all_entitled_benefits=True, uc_housing_costs_element=10000.0, uc_deduction_rate=0.0), [dict(M, age=39, carer_additional_people_count=n), dict(age=5), dict(age=8)])])],[2026]))
            r.append([round(float(s.calculate(v, 2026).sum()),2) for v in V])
        rows.append(f"Oxford lone parent council tax {ct}: {r}")
    for sp in (12000.0, 14000.0):
        r=[]
        for n in (0,1):
            s=one(dict(M, age=70, carer_additional_people_count=n, state_pension=2600.0, private_pension_income=sp, carer_support_payment=473.85), dict(country="ENGLAND", local_authority="LEEDS", council_tax=1800.0, savings=0.0), {})
            r.append([round(float(s.calculate(v, 2026).sum()),2) for v in V])
        rows.append(f"Leeds pensioner private {sp}: {r}")
    dis=Scenario(applied_before_data_load=True, parameter_changes={"gov.contrib.policyengine.disable_simulated_benefits": True})
    try:
        show("reported 26 weeks, simulated benefits off", one(dict(carers_allowance_reported=26*86.45), S, {}, sc=dis))
    except Exception as e:
        rows.append(repr(e)[:200])
    pytest.fail("\n".join(rows), pytrace=False)
