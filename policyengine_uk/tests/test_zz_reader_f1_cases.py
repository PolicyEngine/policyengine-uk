"""A reader's throwaway cases. Not for merging."""

import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

KNOWN = CountryTaxBenefitSystem().variables


def one(people, year=2026, area="MERTON", bill=1500, uc=False, **ben):
    f = lambda d: {a: {year: b} for a, b in d.items() if a in KNOWN}
    sim = Simulation(situation=dict(
        people={k: f(v) for k, v in people.items()},
        benunits={"f": dict(members=list(people), would_claim_uc={year: uc}, would_claim_council_tax_reduction={year: True}, **f(ben))},
        households={"h": dict(members=list(people), region={year: "LONDON"}, local_authority={year: area}, council_tax={year: bill}, savings={year: 0})},
    ))
    return [round(float(sim.calculate(n, year)[0]), 2) for n in ("council_tax_reduction", "council_tax_reduction_applicable_income", "council_tax_reduction_applicable_amount", "council_tax_reduction_working_age_earnings_disregard")]


def test_cases():
    out = []
    P = dict(age=35, employment_income=19000, weekly_hours=25)
    kid = lambda age, cost, **k: dict(age=age, childcare_expenses=cost, **k)
    rich = dict(age=35, employment_income=34000, weekly_hours=35)
    out.append(("doc on parent", one({"p": {**rich, "childcare_expenses": 15600}, "a": kid(3, 0), "b": kid(5, 0)}, bill=2000)))
    out.append(("doc on each", one({"p": rich, "a": kid(3, 7800), "b": kid(5, 7800)}, bill=2000)))
    for area in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"):
        for loss in (None, -0.4, -1, -4000, 0, 1, 500):
            p = dict(P) if loss is None else {**P, "self_employment_income": loss}
            out.append((f"{area[:3]} claimant trade {loss}", one({"p": p, "c": kid(3, 500)}, area=area)))
            q = dict(age=36, private_pension_income=11000, pip_dl_category="STANDARD")
            if loss is not None:
                q["self_employment_income"] = loss
            out.append((f"{area[:3]} partner trade {loss}", one({"p": {**P, "employment_income": 12500}, "q": q, "c": kid(3, 2600)}, area=area)))
        out.append((f"{area[:3]} grown child loss", one({"p": P, "c": kid(3, 2600), "d": dict(age=18, self_employment_income=-3000)}, area=area)))
    for born, age in ((20110906, 15), (20110907, 15), (20110920, 15), (20100907, 16), (20120401, 14)):
        out.append((f"born {born}", one({"p": P, "c": kid(age, 2600, date_of_birth=born)})))
    out.append(("born 20100907 DLA", one({"p": P, "c": kid(16, 2600, date_of_birth=20100907, dla_sc_category="MIDDLE")})))
    for year in (2016, 2017, 2018):
        for area in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"):
            out.append((f"{year} {area[:3]} protected", one({"p": {**P, "employment_income": 14000}, "c": kid(3, 0)}, year, area, council_tax_reduction_family_premium_protected=True)))
            out.append((f"{year} {area[:3]} plain", one({"p": {**P, "employment_income": 14000}, "c": kid(3, 0)}, year, area)))
    for cont in (0, 3600, 40000):
        out.append((f"worker contributes {cont}", one({"p": {**P, "employee_pension_contributions": cont}, "c": kid(3, 500)})))
        out.append((f"partner without pay contributes {cont}", one({"p": {**P, "employment_income": 12500}, "q": dict(age=36, private_pension_income=11000, pip_dl_category="STANDARD", employee_pension_contributions=cont), "c": kid(3, 500)})))
        out.append((f"no child, partner without pay contributes {cont}", one({"p": {**P, "employment_income": 12500}, "q": dict(age=36, private_pension_income=11000, employee_pension_contributions=cont)})))
    pytest.fail("\n".join(f"CASE {a}: {b}" for a, b in out), pytrace=False)
