import warnings

import numpy as np
import pandas as pd

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

warnings.simplefilter("ignore")
G = "trade_loss_relief_against_general_income"


def home(people, region="LONDON", together=False, **extra):
    names = list(people)
    if together:
        return {"people": people, "benunits": {"f": {"members": names}}, "households": {"h": {"members": names, "region": {"2024-01-01.2030-12-31": region}}}, **extra}
    return {
        "people": people,
        "benunits": {f"{n}_f": {"members": [n]} for n in names},
        "households": {f"{n}_h": {"members": [n], "region": {"2024-01-01.2030-12-31": region}} for n in names},
        **extra,
    }


def show(name, make):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return f"{name}: {make()}"
    except Exception as e:
        return f"{name}: {type(e).__name__} {str(e)[:200]!r}"


def vals(s, *asks):
    return [(v[:14], y, [round(float(x), 2) for x in np.asarray(s.calculate(v, y))]) for v, y in asks]


def traders(**person):
    n = len(next(iter(person.values())))
    ids = np.arange(1, n + 1)
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40, **person}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
        fiscal_year=2024,
    )


def test_reforms():
    out = []
    A = {"age": {2024: 40}, "employment_income": {2024: 8_000, 2025: 60_000, 2026: 0}, "self_employment_income": {2024: 0, 2025: 3_000, 2026: 30_000}, "trading_allowance_deduction": {2024: 0, 2025: 0, 2026: 0}, "trading_loss": {2024: 25_000, 2026: 1_000}, "employee_pension_contributions": {2024: 2_000, 2025: 0}}
    B = {"age": {2024: 67}, "employment_income": {2024: 300_000, 2025: 0, 2026: 0}, "self_employment_income": {2024: 0, 2025: 20_000, 2026: 50_000}, "trading_allowance_deduction": {2024: 0, 2025: 0, 2026: 0}, "trading_loss": {2024: 90_000}, "employee_pension_contributions": {2024: 0}}
    for name, reform in (
        ("none", None),
        ("allowance 5,000", {"gov.hmrc.income_tax.allowances.trading_allowance": {"2024-01-01.2030-12-31": 5_000}}),
        ("basic 30%", {"gov.hmrc.income_tax.rates.uk[0].rate": {"2024-01-01.2030-12-31": 0.3}}),
        ("cap 10%", {"gov.hmrc.income_tax.reliefs.cap.amount": {"2024-01-01.2030-12-31": 10_000}, "gov.hmrc.income_tax.reliefs.cap.rate": {"2024-01-01.2030-12-31": 0.0}}),
    ):
        for who, people in (("a", {"a": A}), ("b", {"b": B}), ("both", {"a": A, "b": B})):
            out.append(show(f"{name} {who}", lambda: vals(Simulation(situation=home(people, region="LONDON"), reform=reform), ("loss_relief", 2025), ("loss_relief", 2026), ("loss_relief", 2027), ("income_tax", 2026))))
    C = {k: v for k, v in A.items() if k != "trading_allowance_deduction"}
    for allowance in (0, 1_000, 40_000):
        out.append(show(f"allowance {allowance}, not entered", lambda: vals(Simulation(situation=home({"a": C}), reform={"gov.hmrc.income_tax.allowances.trading_allowance": {"2024-01-01.2030-12-31": allowance}}), ("uses_trading_allowance", 2024), ("uses_trading_allowance", 2026), ("loss_relief", 2025), ("loss_relief", 2026), ("loss_relief", 2027), ("taxable_self_employment_income", 2026))))
    raise AssertionError("\n" + "\n".join(out))
