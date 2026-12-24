"""Throwaway look at households."""
import numpy as np
from policyengine_uk import Scenario, Simulation

BASE = dict(current_education="TERTIARY", maintenance_loan_in_higher_education=True, childcare_grant_full_time_student=True)
ST = dict(age=40, is_parent=True, **BASE)
KID = dict(age=5, childcare_expenses=15000)
TEEN = dict(age=17, current_education="UPPER_SECONDARY")
OLD = dict(age=17)
SP = dict(age=40, is_parent=True)
T = lambda **k: {**TEEN, **k}
CARE = dict(age=17, care_hours=40)
C = {
    # the report's
    "teen 12000": [ST, KID, T(employment_income=12000)],
    "teen 12000 ssp 1000": [ST, KID, T(employment_income=12000, statutory_sick_pay=1000)],
    "teen 12000 esa 2000": [ST, KID, T(employment_income=12000, esa_contrib_reported=2000)],
    "maintenance 9700 lump 900": [{**ST, "maintenance_income": 9700}, {**KID, "lump_sum_income": 900}],
    "own div 24000 spouse 22000": [{**ST, "dividend_income": 24000}, {**SP, "employment_income": 22000}, KID],
    "own div 50000 lone c12000": [{**ST, "dividend_income": 50000}, {**KID, "childcare_expenses": 12000}],
    # BODY table
    "body1": [{**ST, "age": 28}, dict(age=30, is_parent=True, employment_income=26000), dict(age=3, childcare_expenses=6000), dict(age=5, childcare_expenses=6000)],
    "body2": [{**ST, "age": 28, "dividend_income": 24000}, dict(age=4, childcare_expenses=10000)],
    "spouse 12000 c5000": [ST, {**SP, "employment_income": 12000}, dict(age=5, childcare_expenses=5000)],
    # carers: a benefit that overlaps
    "carer property 12000": [ST, KID, {**CARE, "property_income": 12000}],
    "carer property 12000 esa 5000": [ST, KID, {**CARE, "property_income": 12000, "esa_contrib_reported": 5000}],
    "carer property 12000 ib 5000": [ST, KID, {**CARE, "property_income": 12000, "incapacity_benefit_reported": 5000}],
    "carer property 12000 esa 2000": [ST, KID, {**CARE, "property_income": 12000, "esa_contrib_reported": 2000}],
    "sick carer, big ssp": [ST, KID, {**CARE, "property_income": 12000, "statutory_sick_pay": 6000}],
    # lodger rent and the rest of a child's incomes
    "teen lodger 13000": [ST, KID, T(rent_from_boarders_and_lodgers=13000)],
    "teen lodger 21000": [ST, KID, T(rent_from_boarders_and_lodgers=21000)],
    "teen sublet 13000": [ST, KID, T(sublet_income=13000)],
    "teen pension 13000 esa 3000": [ST, KID, T(private_pension_income=13000, esa_contrib_reported=3000)],
    "teen pension 13000": [ST, KID, T(private_pension_income=13000)],
    "teen misc 14000 ib 3000": [ST, KID, T(miscellaneous_income=14000, incapacity_benefit_reported=3000)],
    "teen misc 14000": [ST, KID, T(miscellaneous_income=14000)],
    "teen smp 13000 ssp 1000": [ST, KID, T(statutory_maternity_pay=13000, statutory_sick_pay=1000)],
    "teen smp 13000": [ST, KID, T(statutory_maternity_pay=13000)],
    "teen all three": [ST, KID, T(employment_income=16000, statutory_sick_pay=1000, esa_contrib_reported=1000, incapacity_benefit_reported=1000)],
    "teen 16000": [ST, KID, T(employment_income=16000)],
    "teen 60000 esa 5000": [ST, KID, T(employment_income=60000, esa_contrib_reported=5000)],
    "teen 60000": [ST, KID, T(employment_income=60000)],
    "teen pay with pension 2000 esa 2000": [ST, KID, T(employment_income=15000, employee_pension_contributions=2000, esa_contrib_reported=2000)],
    "teen pay with pension 2000": [ST, KID, T(employment_income=15000, employee_pension_contributions=2000)],
    "teen dividends and savings esa": [ST, KID, T(savings_interest_income=9000, dividend_income=5000, esa_contrib_reported=3000)],
    "teen dividends and savings": [ST, KID, T(savings_interest_income=9000, dividend_income=5000)],
    "teen lump -500": [ST, KID, T(employment_income=11000, lump_sum_income=-500)],
    "teen esa entered 0": [ST, KID, T(employment_income=15000, esa_contrib_reported=0, statutory_sick_pay=0)],
    "teen ssa": [ST, KID, T(employment_income=11000, jsa_contrib_reported=3000, esa_contrib_reported=1000)],
    "teen jsa": [ST, KID, T(employment_income=11000, jsa_contrib_reported=3000)],
    # limits
    "at 9727": [ST, KID, T(employment_income=9727, esa_contrib_reported=4000)],
    "at 9727.01": [ST, KID, T(employment_income=9727.01, esa_contrib_reported=4000)],
    "at 20107.23": [{**ST, "maintenance_income": 8107.23}, KID, T(employment_income=12000, esa_contrib_reported=4000)],
    "at 20107.24": [{**ST, "maintenance_income": 8107.24}, KID, T(employment_income=12000, esa_contrib_reported=4000)],
    "two teens": [ST, KID, T(employment_income=7000, esa_contrib_reported=9000), T(age=16, employment_income=3000, statutory_sick_pay=700)],
    # couples
    "spouse 13000 esa 2000, teen": [ST, {**SP, "employment_income": 13000, "esa_contrib_reported": 2000}, KID, T(employment_income=2000)],
    "young spouse, no flag": [dict(ST, age=45), dict(age=24, employment_income=15000), KID],
    "student in parents' unit": [{**SP, "employment_income": 30000}, dict(age=19, is_parent=True, **BASE), dict(age=1, childcare_expenses=9000), dict(age=15, employment_income=3000)],
}
VARS = ["childcare_grant", "childcare_grant_estimated_dependants_income", "student_support_child_net_income", "carers_allowance", "income_tax", "national_insurance"]


def make(cases, year, country="ENGLAND", **kw):
    people, bu, hh = {}, {}, {}
    for i, (_, ps) in enumerate(cases):
        ids = [f"c{i}p{j}" for j in range(len(ps))]
        for n, p in zip(ids, ps):
            people[n] = {k: {year: v} for k, v in p.items()}
        bu[f"b{i}"] = dict(members=ids, is_married={year: True})
        hh[f"h{i}"] = dict(members=ids, country={year: country})
    return Simulation(situation=dict(people=people, benunits=bu, households=hh), **kw)


def table(year, country="ENGLAND", cases=C, vs=VARS, **kw):
    sim = make(list(cases.items()), year, country, **kw)
    have = [v for v in vs if v in sim.tax_benefit_system.variables]
    vals = {v: np.asarray(sim.calculate(v, year)) for v in have}
    out, i = [f"## {year} {country} {have}"], 0
    for name, ps in cases.items():
        sl = slice(i, i + len(ps)); i += len(ps)
        out.append(name + ": " + " | ".join(" ".join(f"{x:.2f}" for x in vals[v][sl]) for v in have))
    return "\n".join(out)


def test_values():
    raise AssertionError("\n" + table(2026))


SOME = {k: C[k] for k in ["teen 12000", "teen 12000 esa 2000", "teen 60000", "teen 60000 esa 5000", "carer property 12000 esa 5000", "body1", "body2", "spouse 12000 c5000", "own div 50000 lone c12000"]}


def test_years():
    raise AssertionError("\n" + "\n".join(table(y, cases=SOME, vs=VARS[:3]) for y in (2025, 2027, 2029, 2030)) + "\n" + "\n".join(table(2026, c, cases=SOME, vs=VARS[:3]) for c in ("SCOTLAND", "WALES", "NORTHERN_IRELAND")))


def test_reforms():
    out = []
    bi = "gov.contrib.ubi_center.basic_income."
    for name, ch in {
        "taxed UBI 100 a week": {bi + "amount.flat": 100, bi + "interactions.include_in_taxable_income": True},
        "untaxed UBI 100 a week": {bi + "amount.flat": 100},
        "personal allowance 5000": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 5000},
        "NI threshold": {"gov.hmrc.national_insurance.class_1.thresholds.primary_threshold": 100},
        "reduction 50p": {"gov.dfe.childcare_grant.assessed_income.reduction_rate": 0.5},
    }.items():
        try:
            sc = Scenario(parameter_changes={k: {"2026-01-01.2030-12-31": v} for k, v in ch.items()})
            out.append(name + table(2026, cases=SOME, vs=VARS[:3], scenario=sc))
        except Exception as e:
            out.append(f"{name}: {type(e).__name__} {str(e)[:300]}")
    raise AssertionError("\n" + "\n".join(out))
