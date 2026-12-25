import warnings

import numpy as np
import pandas as pd

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

G = "trade_loss_relief_against_general_income"


def traders(**person):
    n = len(next(iter(person.values())))
    ids = np.arange(1, n + 1)
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40, **person}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
        fiscal_year=2024,
    )


def test_projection():
    warnings.simplefilter("ignore")
    s = Microsimulation(dataset=traders(
        trading_loss=[10_000.0, 5_000.0, 10_000.0, 5_000.0, 0.0],
        employment_income=[2_000.0, 40_000.0, 0.0, 0.0, 0.0],
        employee_pension_contributions=[1_000.0, 0.0, 0.0, 0.0, 0.0],
        loss_relief=[0.0, 0.0, 0.0, 0.0, 7_000.0],
        self_employment_income=[0.0, 0.0, 0.0, 0.0, 3_000.0],
    ))
    out = []
    for y in (2024, 2025, 2032, 2033, 2034):
        for v in (G, "loss_relief", "income_tax", "ni_class_4_losses_brought_forward"):
            out.append(f"{y} {v} {[round(float(x), 2) for x in np.asarray(s.calculate(v, y))]}")
    one = Simulation(situation={"people": {"a": {"age": {2024: 40}, "employment_income": {2024: 40_000}, "trading_loss": {2024: 10_000}}}, "benunits": {"f": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
    out.append(str([(y, float(one.calculate(G, y)[0]), float(one.calculate("income_tax", y)[0])) for y in (2024, 2025, 2026)]))
    for y in (2003, 2010, 2014):
        try:
            old = Simulation(situation={"people": {"a": {"age": {2003: 30}, "trading_loss": {y: 5_000}, "employment_income": {2026: 40_000}}}, "benunits": {"f": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
            out.append(f"old {y} {old.calculate('income_tax', 2026)} {old.calculate('loss_relief', 2026)}")
        except Exception as e:
            out.append(f"old {y} {type(e).__name__} {str(e)[:150]}")
    raise AssertionError("\n" + "\n".join(out))
