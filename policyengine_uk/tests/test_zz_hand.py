"""Throwaway look at a few homes. Not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_social_under_occupancy import (
    CHILD, WORK, home, tapered_home, two_tenants,
)

OUT = ["housing_benefit_entitlement", "housing_benefit", "uc_housing_costs_element", "universal_credit",
       "housing_benefit_applicable_income", "housing_benefit_applicable_amount", "housing_benefit_non_dep_deductions"]


def variants(data, year, monkeypatch):
    lines = []
    for mode in ("now", "unguarded", "main"):
        with monkeypatch.context() as m:
            sim = Simulation(situation=data)
            for name in ("housing_benefit_entitlement", "uc_housing_costs_element"):
                for f in sim.tax_benefit_system.variables[name].formulas.values():
                    if mode == "main" and "rent_after_size_criteria" in f.__globals__:
                        m.setitem(f.__globals__, "rent_after_size_criteria", lambda b, p, q, rent, social, *, uc: rent)
                    if mode == "unguarded" and "_applicable_amount_too_low" in f.__globals__:
                        m.setitem(f.__globals__, "_applicable_amount_too_low", lambda b, p: np.zeros(b.count, dtype=bool))
            lines.append(f"{mode}: " + "|".join(",".join(f"{float(x):.2f}" for x in sim.calculate(n, year)) for n in OUT))
    return lines


def test_homes(monkeypatch):
    lines = []

    def show(name, data, year):
        lines.append(f"@H {name}")
        lines.extend("@H    " + x for x in variants(data, year, monkeypatch))

    show("lone parent income 5000", tapered_home({}, housing_benefit_applicable_income=5_000, **CHILD), 2024)
    for income in (4_706, 4_707, 6_000, 6_430, 6_429, 7_000, 9_000):
        show(f"lone parent income {income}", tapered_home({}, housing_benefit_applicable_income=income, **CHILD), 2024)
    uc = home(3, age=35)
    uc["people"]["child"] = {"age": {2026: 8}, "dla_sc_category": {2026: "MIDDLE"}}
    uc["benunits"]["family"]["members"].append("child")
    uc["households"]["home"]["members"].append("child")
    uc["benunits"]["family"]["would_claim_uc"] = {2026: True}
    show("UC parent, child on middle DLA care, no indicator, 9600 rent, 3 rooms, 2026", uc, 2026)
    uc["people"]["child"]["is_disabled_for_benefits"] = {2026: True}
    show("same with indicator", uc, 2026)
    carer = dict(carers_allowance_reported=4_258.80, is_entitled_to_carer_benefit=True, employment_income=6_000, hours_worked=520)
    show("carer earning 6000, rent 6000, 2 rooms, 2024", tapered_home(carer, rent=6_000), 2024)
    show("same, £20 disregard entered", tapered_home(carer, rent=6_000, housing_benefit_special_earnings_disregard_eligible=True), 2024)
    show("ESA support with indicator and PIP", tapered_home(dict(esa_contrib_reported=7_186.40, pip_m_category="STANDARD", is_disabled_for_benefits=True), rent=6_000), 2024)
    show("lone parent, segments 2026", tapered_home(WORK, 2026, **CHILD), 2026)
    pytest.fail("\n".join(lines), pytrace=False)
