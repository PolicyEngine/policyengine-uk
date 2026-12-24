import numpy as np
import pytest
from policyengine_uk import Simulation

P = "support_for_mortgage_interest_"


def sim(families, year, reform=None):
    people, benunits, households = {}, {}, {}
    for i, f in enumerate(families):
        names = []
        for j, person in enumerate(f.get("people", [{"age": 40}])):
            n = f"p{i}_{j}"
            people[n] = {k: {year: v} for k, v in person.items()}
            names.append(n)
        benunits[f"b{i}"] = {"members": names, **{k: {year: v} for k, v in f["b"].items()}}
        households[f"h{i}"] = {
            "members": names,
            "tenure_type": {year: "OWNED_WITH_MORTGAGE"},
            "region": {year: f.get("region", "LONDON")},
        }
    kw = {} if reform is None else {"reform": reform}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}, **kw
    )


def test_show():
    out = []

    def show(label, families, year, reform=None, extra=()):
        s = sim(families, year, reform)
        loan = np.round(s.calculate(P + "loan", year), 4).tolist()
        el = s.calculate(P + "eligible", year).tolist()
        out.append(f"{label} {year}: {loan} {el} " + " ".join(f"{e}={np.round(s.calculate(e, year), 2).tolist()}" for e in extra))

    uc = lambda **k: {"would_claim_uc": True, P + "loan_capital": 100_000, **{P + a: b for a, b in k.items()}}
    # the report's
    show("UC 120k new", [{"b": {**uc(months_on_benefit=0), P + "loan_capital": 120_000}}], 2021)
    show("UC full", [{"b": uc()}, {"b": uc(months_on_benefit=0)}, {"b": uc(insurance_payments=305)}, {"b": uc(insurance_payments=1000)}], 2026)
    for y in (2010, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2030):
        show("year", [{"b": uc()}, {"b": uc(months_on_benefit=0)}, {"b": uc(months_on_benefit=4)}], y)
    # many people in one simulation, nations, zero, negative and limits
    fam = [
        {"b": {**uc(), P + "loan_capital": c}, "region": r}
        for c, r in ((0, "LONDON"), (-5, "WALES"), (0.01, "WALES"), (100_000, "SCOTLAND"), (199_999.99, "NORTHERN_IRELAND"), (200_000, "WALES"), (200_001, "SCOTLAND"), (1e7, "LONDON"))
    ]
    show("capitals", fam, 2026)
    show("months", [{"b": uc(months_on_benefit=m)} for m in (-3, 0, 1, 2.5, 3, 12, 40)], 2026)
    show("insurance", [{"b": uc(insurance_payments=m)} for m in (-100, 0, 3659.99, 3660, 9000)], 2026)
    pc = lambda inc, **k: {"b": {"pension_credit_income": inc, "minimum_guarantee": 12_376, P + "loan_capital": 100_000, **{P + a: b for a, b in k.items()}}, "people": [{"age": 72}]}
    show("PC", [pc(10_000), pc(12_375), pc(12_376), pc(12_377), pc(12_376 + 3_659.99), pc(12_376 + 3_660), pc(12_000, insurance_payments=5000), pc(12_000, higher_limit_applies=True), pc(12_000, months_on_benefit=0)], 2026, extra=("pension_credit",))
    legacy = lambda v, **k: {"b": {"would_claim_uc": False, P + "loan_capital": 100_000, v: 520, **{P + a: b for a, b in k.items()}}}
    show("IS", [legacy("income_support"), legacy("income_support", months_on_benefit=0), legacy("income_support", months_on_benefit=8.5)], 2023)
    # a mix of routes in one simulation, with the older benefit beside UC and Pension Credit
    show("mix", [{"b": uc()}, legacy("income_support"), pc(12_376), {"b": {"would_claim_uc": False, P + "loan_capital": 100_000}}, {"b": uc(), "people": [{"age": 40, "employment_income": 90_000}]}], 2024)
    # work before and after April 2023
    show("couple with pay", [{"b": uc(), "people": [{"age": 40}, {"age": 41, "employment_income": 1000}]}], 2022)
    show("couple with pay", [{"b": uc(), "people": [{"age": 40}, {"age": 41, "employment_income": 1000}]}], 2023)
    path = "gov.dwp.support_for_mortgage_interest."
    show("reform rate 5%", [{"b": uc()}, {"b": uc(months_on_benefit=0)}], 2026, {path + "standard_interest_rate": {"2026-01-01.2100-12-31": 0.05}})
    show("reform rate year", [{"b": uc()}, {"b": uc(months_on_benefit=0)}], 2026, {path + "standard_interest_rate": {"2026": 0.05}})
    show("reform wait 0", [{"b": uc()}, {"b": uc(months_on_benefit=0)}], 2026, {path + "qualifying_period.universal_credit": {"2026": 0}})
    show("reform limit", [{"b": {**uc(), P + "loan_capital": 300_000}}], 2026, {path + "capital_limit.higher": {"2026": 250_000}})
    pytest.fail("\n".join(out))
