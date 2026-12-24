import pytest
from policyengine_uk import Simulation

S = {"age": 28, "current_education": "TERTIARY", "is_parent": True, "is_claimant_or_partner": True, "childcare_grant_full_time_student": True, "would_claim_childcare_grant": True}


def run(families, year=2026, var="childcare_grant", country="ENGLAND"):
    people, bu, hh = {}, {}, {}
    for i, (f, married) in enumerate(families):
        names = []
        for k, v in f.items():
            people[f"{k}{i}"] = {a: {year: b} for a, b in v.items()}
            names.append(f"{k}{i}")
        bu[f"u{i}"] = {"members": names, "is_married": {year: married}}
        hh[f"h{i}"] = {"members": names, "country": {year: country}}
    s = Simulation(situation={"people": people, "benunits": bu, "households": hh})
    v = [round(float(x), 2) for x in s.calculate(var, year)]
    out, j = [], 0
    for f, _ in families:
        out.append(v[j]); j += len(f)
    return out


P = {"age": 30, "is_claimant_or_partner": True, "is_parent": True}
K = {"age": 4, "childcare_expenses": 15000}


def test_all():
    fams = {
        "dividends 50,000, spouse nil": (10380.24, {"s": S | {"age": 38, "dividend_income": 50000}, "p": P, "k": K}, True),
        "dividends 100,000, assessment 0": (10380.24, {"s": S | {"dividend_income": 100000, "childcare_grant_assessed_dependants_income": 0}, "k": K}, False),
        "13 and 16": (5107.24, {"s": S, "p": P | {"employment_income": 15000}, "k": {"age": 13, "childcare_expenses": 10000}, "l": {"age": 16}}, True),
        "child profit 900": (9507.24, {"s": S | {"maintenance_income": 9700}, "k": {"age": 13, "childcare_expenses": 15000, "self_employment_income": 900, "self_employment_gross_receipts": 900}}, False),
        "other adult": (8107.24, {"s": S | {"maintenance_income": 9000, "adult_dependants_grant_has_other_adult_dependant": True, "adult_dependants_grant_other_adult_income": 3000}, "k": K}, False),
        "income but no other adult": (10380.24, {"s": S | {"maintenance_income": 9000, "adult_dependants_grant_other_adult_income": 3000}, "k": K}, False),
        "entered 11,000": (9107.24, {"s": S | {"childcare_grant_household_income": 11000}, "p": P | {"employment_income": 12000}, "k": K}, True),
        "spouse 12,000": (8107.24, {"s": S, "p": P | {"employment_income": 12000}, "k": K}, True),
        "exact upper": (0.01, {"s": S, "p": P | {"employment_income": 20107.23}, "k": K}, True),
        "penny over": (0, {"s": S, "p": P | {"employment_income": 20107.24}, "k": K}, True),
        "partner loss": (10380.24, {"s": S, "p": P | {"self_employment_income": -5000}, "k": K}, True),
        "child loss does not cut maintenance": (8107.24, {"s": S | {"maintenance_income": 12000}, "k": K | {"self_employment_income": -5000}}, False),
        "24 unmarried": (10380.24, {"s": S | {"age": 24}, "p": P | {"employment_income": 26000}, "k": K}, False),
        "25 unmarried": (8107.24, {"s": S | {"age": 25}, "p": P | {"employment_income": 12000}, "k": K}, False),
        "partner on 12,000, low costs": (4250, {"s": S, "p": P | {"employment_income": 12000}, "k": {"age": 4, "childcare_expenses": 5000}}, True),
        "child sick pay only": (10380.24, {"s": S | {"maintenance_income": 9727}, "k": K, "l": {"age": 17, "current_education": "UPPER_SECONDARY", "statutory_sick_pay": 2000}}, False),
        "BODY 1": (2914.48, {"s": S, "p": P | {"employment_income": 26000}, "k": {"age": 3, "childcare_expenses": 6000}, "l": {"age": 5, "childcare_expenses": 6000}}, True),
        "BODY 2": (8500, {"s": S | {"dividend_income": 24000}, "k": {"age": 4, "childcare_expenses": 10000}}, False),
    }
    got = run([(f, m) for _, f, m in fams.values()])
    est = run([(f, m) for _, f, m in fams.values()], var="childcare_grant_estimated_dependants_income")
    bad = [(n, w[0], g, e) for (n, w), g, e in zip(fams.items(), got, est) if abs(w[0] - g) > 0.011]
    alone = [(n, run([(f, m)])[0]) for n, (w, f, m) in fams.items()]
    bad += [("alone", n, g, a) for (n, a), g in zip(alone, got) if abs(a - g) > 0.011]
    adg = run([(f, m) for _, f, m in fams.values()], var="adult_dependants_grant")
    assert not bad, "\n".join(map(str, bad + [adg]))
    assert run([(fams["spouse 12,000"][1], True)], country="WALES") == [0]
    for y in (2024, 2025, 2027):
        assert run([(fams["BODY 2"][1], False)], year=y)[0] == 8500, y
