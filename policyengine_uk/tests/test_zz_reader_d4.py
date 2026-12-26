"""Throwaway table for a review. Not for merging."""
import base64
import json
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

LONDON = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"]
OTHER = [("LONDON", "CAMDEN"), ("SOUTH_EAST", "OXFORD"), ("YORKSHIRE", "LEEDS"),
         ("WALES", "CARDIFF"), ("SCOTLAND", "GLASGOW_CITY"), ("NORTHERN_IRELAND", "BELFAST")]
PERSON = dict(
    age=40, employment_income=0.0, employment_income_tax_paid=-1.0, weekly_hours=0.0,
    self_employment_income=0.0, private_pension_income=0.0, personal_pension_contributions=0.0,
    employee_pension_contributions=0.0, statutory_maternity_pay=0.0, statutory_sick_pay=0.0,
    esa_contrib_reported=0.0, esa_includes_support_component=False,
    receives_limited_capability_for_work_credits=False, uc_limited_capability_for_WRA=False,
    pip_dl_category="NONE", dla_sc_category="NONE", is_disabled_for_benefits=False,
    childcare_expenses=0.0, afcs_reported=0.0, iidb_reported=0.0, sda_reported=0.0,
    incapacity_benefit_reported=0.0, carers_allowance=0.0, spousal_maintenance_income=0.0,
)
BEN = ["council_tax_benefit", "council_tax_reduction_applicable_amount",
       "council_tax_reduction_applicable_income", "council_tax_reduction_tax_deduction",
       "council_tax_reduction_working_age_earnings_disregard"]
PER = ["ni_class_1_employee", "income_tax_before_winter_fuel_payment_charge",
       "pension_credit_income_tax_without_employment_income",
       "pension_credit_income_tax_without_earnings",
       "council_tax_reduction_scotland_self_employment_deductions",
       "pension_credit_self_employment_deductions"]


def run(year, homes):
    people, families, places = {}, {}, {}
    order = []
    for i, h in enumerate(homes):
        names = []
        for j, p in enumerate(h["people"]):
            n = f"p{i}_{j}"
            names.append(n)
            people[n] = {k: {year: v} for k, v in {**PERSON, **p}.items()}
        order.append(names)
        families[f"f{i}"] = {"members": names, "is_married": {year: False},
                             "would_claim_uc": {year: bool(h.get("uc", False))},
                             "would_claim_council_tax_reduction": {year: True}}
        places[f"h{i}"] = {"members": names, "region": {year: h.get("region", "LONDON")},
                           "local_authority": {year: h["la"]},
                           "council_tax": {year: h.get("ct", 2146.76)}}
    sim = Simulation(situation={"people": people, "benunits": families, "households": places})
    out = {}
    for v in BEN + ["council_tax_reduction", "household_net_income", "housing_benefit",
                    "universal_credit", "income_tax"] + PER:
        try:
            out[v] = [float(str(np.float32(x))) for x in np.asarray(sim.calculate(v, year))]
        except Exception as e:  # noqa: BLE001
            out[v] = repr(e)[:150]
    return out


def emit(name, obj):
    raw = json.dumps(obj, separators=(",", ":"))
    text = base64.b64encode(zlib.compress(raw.encode(), 9)).decode()
    lines = [f"ZZ {name} {i:03d}:" + text[k:k + 20000] for i, k in enumerate(range(0, len(text), 20000))]
    assert len(lines) < 12, len(lines)
    pytest.fail("\n" + "\n".join(lines), pytrace=False)


def named():
    homes, tag = [], []

    def add(name, la, *people, **k):
        homes.append(dict(la=la, people=list(people), **k))
        tag.append([name, la])

    kid = dict(age=7)
    for la in LONDON:
        for sup in (False, True):
            esa = dict(esa_contrib_reported=7586.80 if sup else 6942.0, esa_includes_support_component=sup)
            for pay, rep in ((8000, 500), (10600, 0), (11500, 900), (12480, 2000), (17570, 1500), (17570, 300)):
                job = dict(employment_income=pay, employment_income_tax_paid=rep, weekly_hours=12)
                add(f"A single esa{sup} {pay}/{rep}", la, {**job, **esa})
                add(f"A couple worker-esa {sup} {pay}/{rep}", la, {**job, **esa}, {})
                add(f"A couple other-esa {sup} {pay}/{rep} child", la, job, esa, kid)
        job = dict(employment_income=16000, employment_income_tax_paid=100, weekly_hours=35)
        low = dict(employment_income=10600, employment_income_tax_paid=0, weekly_hours=12)
        for nm, extra in (("none", {}), ("credits", dict(receives_limited_capability_for_work_credits=True)),
                          ("LCWRA flag only", dict(uc_limited_capability_for_WRA=True)),
                          ("support flag only", dict(esa_includes_support_component=True)),
                          ("IB", dict(incapacity_benefit_reported=5000, is_disabled_for_benefits=True)),
                          ("SDA", dict(sda_reported=5000, is_disabled_for_benefits=True)),
                          ("PIP std", dict(pip_dl_category="STANDARD", is_disabled_for_benefits=True)),
                          ("PIP enh", dict(pip_dl_category="ENHANCED", is_disabled_for_benefits=True)),
                          ("DLA high", dict(dla_sc_category="HIGHER", is_disabled_for_benefits=True)),
                          ("AFCS", dict(afcs_reported=3000)), ("IIDB", dict(iidb_reported=2000)),
                          ("CA", dict(carers_allowance=4500))):
            add(f"B single {nm} 16000/100", la, {**job, **extra})
            add(f"B single {nm} 10600/0", la, {**low, **extra})
            add(f"B partner {nm} 16000/100", la, job, extra)
        for rep in (-1, 0, 500, 686, 900, 1200):
            add(f"C uc LCWRA {rep}", la, dict(employment_income=16000, employment_income_tax_paid=rep, weekly_hours=35,
                                              uc_limited_capability_for_WRA=True), uc=True)
        # ordinary workers and childcare, by report
        for rep in (-1, 0, 300, 600, 900, 1000, 1100, 1500):
            j = dict(employment_income=17570, employment_income_tax_paid=rep, weekly_hours=20)
            add(f"W single {rep}", la, dict(j, employment_income=14000, employment_income_tax_paid=min(rep, 400)))
            add(f"W single35 {rep}", la, dict(j, employment_income=14570, employment_income_tax_paid=rep, weekly_hours=35))
            add(f"W couple {rep}", la, j, {})
            add(f"W lone+1 {rep}", la, j, kid)
            for cost in (0, 2600, 9100):
                add(f"K lone+1 care{cost} {rep}", la, dict(j, employment_income=22570), dict(kid, childcare_expenses=cost))
                add(f"K couple+1 care{cost} {rep}", la, dict(j), dict(employment_income=9000, weekly_hours=20),
                    dict(kid, childcare_expenses=cost))
        for pay, se, rep in ((14000, -950, 785), (14000, -950, 100), (14000, 5000, 100), (14000, 0, 100), (12000, 3000, 600)):
            add(f"L trade {pay}/{se}/{rep}", la, dict(employment_income=pay, self_employment_income=se,
                                                    employment_income_tax_paid=rep, weekly_hours=20))
            add(f"L partner trade {pay}/{se}/{rep}", la, dict(employment_income=pay, employment_income_tax_paid=rep, weekly_hours=20),
                dict(self_employment_income=se, weekly_hours=20))
        for pay, mat, rep in ((10000, 4000, 100), (10000, 4000, 800)):
            add(f"M smp {pay}/{mat}/{rep}", la, dict(employment_income=pay, statutory_maternity_pay=mat, employment_income_tax_paid=rep, weekly_hours=30))
        for pen, rep in ((3000, 100), (3000, 900), (9000, 0)):
            add(f"M pension {pen}/{rep}", la, dict(employment_income=12000, private_pension_income=pen, employment_income_tax_paid=rep, weekly_hours=30))
    return tag, homes


def draw(year, count, seed, council=None, report=True):
    r = random.Random(seed)
    homes = []
    for i in range(count):
        kind = r.choice(["single", "single", "couple", "couple", "lone"])
        kids = 0 if kind == "single" else (r.randint(1, 3) if kind == "lone" else r.choice([0, 0, 1, 2, 3]))
        adults = []
        for a in range(2 if kind == "couple" else 1):
            p = dict(age=r.randint(19, 60))
            if a == 0 or r.random() < 0.5:
                top = {"single": 19000, "couple": 22000, "lone": 27000}[kind]
                pay = round(r.uniform(4000, top), 2)
                p.update(employment_income=pay, weekly_hours=r.choice([12, 16, 25, 30, 37]))
                est = max(0, 0.2 * (pay - 12570))
                rep = round(min(pay, max(0, est * r.uniform(0, 1.8) + r.choice([0, 0, r.uniform(0, 800)]))), 2)
                if r.random() < 0.85:
                    p["employment_income_tax_paid"] = rep
                if r.random() < 0.15:
                    p["self_employment_income"] = round(r.uniform(-3000, 9000), 2)
                if r.random() < 0.15:
                    p["employee_pension_contributions"] = round(pay * r.uniform(0.02, 0.08), 2)
                if r.random() < 0.08:
                    p["personal_pension_contributions"] = round(pay * r.uniform(0.02, 0.08), 2)
                if r.random() < 0.08:
                    p[r.choice(["statutory_maternity_pay", "statutory_sick_pay"])] = round(r.uniform(300, 4000), 2)
            if r.random() < 0.10:
                p["private_pension_income"] = round(r.uniform(200, 5000), 2)
            q = r.random()
            if q < 0.08:
                p.update(pip_dl_category=r.choice(["STANDARD", "ENHANCED"]), is_disabled_for_benefits=True)
            elif q < 0.12:
                p["receives_limited_capability_for_work_credits"] = True
            elif q < 0.15:
                p["afcs_reported"] = 2000.0
            elif q < 0.18:
                p["iidb_reported"] = 2000.0
            adults.append(p)
        care = kids and r.random() < 0.35
        people = adults + [dict(age=r.randint(1, 14), childcare_expenses=round(r.uniform(500, 20000), 2) if care else 0.0,
                                dla_sc_category="MIDDLE" if r.random() < 0.08 else "NONE") for _ in range(kids)]
        h = dict(people=people)
        if council is None:
            h["la"] = LONDON[i % 4]
        else:
            h["region"], h["la"] = council[i % len(council)]
            if r.random() < 0.2:
                people[0]["age"] = 70
            h["uc"] = r.random() < 0.3
        if not report:
            for p in people:
                p["employment_income_tax_paid"] = -1.0
        homes.append(h)
    return homes


def test_named():
    tag, homes = named()
    out = run(2026, homes)
    emit("named", dict(tag=tag, out={v: out[v] for v in BEN + ["council_tax_reduction", "household_net_income"]}))


@pytest.mark.parametrize("part", range(4))
def test_drawn(part):
    res = {}
    for year in [y for y in range(2018, 2031) if y % 4 == part]:
        res[year] = run(year, draw(year, 40, year))
    emit(f"drawn{part}", res)


@pytest.mark.parametrize("part", range(2))
def test_unreported_and_elsewhere(part):
    res = {}
    for year in ([2018, 2023, 2026] if part else [2015, 2025, 2028]):
        a = run(year, draw(year, 40, year + 500, report=False))
        b = run(year, draw(year, 48, year + 900, council=OTHER))
        keep = BEN + ["council_tax_reduction", "household_net_income", "housing_benefit", "universal_credit", "income_tax"]
        res[year] = [{v: a[v] for v in keep}, {v: b[v] for v in keep}]
    emit(f"else{part}", res)
