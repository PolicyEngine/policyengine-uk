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
        return {"people": people, "benunits": {"f": {"members": names}}, "households": {"h": {"members": names, "region": {"2024": region}}}, **extra}
    return {
        "people": people,
        "benunits": {f"{n}_f": {"members": [n]} for n in names},
        "households": {f"{n}_h": {"members": [n], "region": {"2024": region}} for n in names},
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


def test_projection():
    out = []
    s = Microsimulation(dataset=traders(
        trading_loss=[10_000.0, 5_000.0, 10_000.0, 5_000.0, 0.0, 0.0],
        employment_income=[2_000.0, 40_000.0, 0.0, 0.0, 0.0, 30_000.0],
        employee_pension_contributions=[1_000.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        loss_relief=[0.0, 0.0, 0.0, 0.0, 7_000.0, 0.0],
        self_employment_income=[0.0, 0.0, 0.0, 0.0, 3_000.0, 9_000.0],
    ))
    for y in (2024, 2025, 2032, 2033, 2034):
        out.append(show(f"proj {y}", lambda: vals(s, (G, y), ("loss_relief", y), ("income_tax", y), ("ni_class_4", y))))
    raise AssertionError("\n" + "\n".join(out))


def test_people():
    out = []
    # A one-off loss, the worked claim about people who gain and lose.
    one = {"age": {2024: 40}, "employment_income": {2024: 40_000}, "trading_loss": {2024: 10_000}}
    out.append(show("one-off", lambda: vals(Simulation(situation=home({"a": one})), *[(v, y) for y in (2024, 2025, 2026) for v in (G, "income_tax")])))
    for y in (2003, 2010, 2014):
        old = {"age": {2003: 30}, "trading_loss": {y: 5_000}, "employment_income": {2026: 40_000}}
        out.append(show(f"old {y}", lambda: vals(Simulation(situation=home({"a": old})), ("income_tax", 2026), ("loss_relief", 2026))))
    neg = {"age": {2025: 40}, "self_employment_income": {2025: 0}, "loss_relief": {2025: -5_000}}
    out.append(show("negative opening", lambda: vals(Simulation(situation=home({"a": neg})), ("taxable_self_employment_income", 2025), ("income_tax", 2025))))
    # Class 4 for one person's own balance: figures of newissue.md
    ann = {"age": {2024: 40}, "ni_class_4_losses_brought_forward": {2025: 7_000}}
    bob = {"age": {2024: 40}, "employment_income": {2024: 0}, "self_employment_income": {2024: 0, 2025: 20_000}, "trading_allowance_deduction": {2024: 0, 2025: 0}, "trading_loss": {2024: 10_000}}
    out.append(show("class 4 alone", lambda: vals(Simulation(situation=home({"bob": bob})), ("ni_class_4", 2025), ("income_tax", 2025), ("loss_relief", 2025))))
    out.append(show("class 4 beside ann", lambda: vals(Simulation(situation=home({"ann": ann, "bob": bob})), ("ni_class_4", 2025), ("income_tax", 2025), ("loss_relief", 2025))))
    # Couples in one home against each person alone.
    A = {"age": {2024: 40}, "employment_income": {2024: 8_000, 2025: 60_000, 2026: 0}, "self_employment_income": {2024: 0, 2025: 3_000, 2026: 30_000}, "trading_allowance_deduction": {2024: 0, 2025: 0, 2026: 0}, "trading_loss": {2024: 25_000, 2026: 1_000}, "employee_pension_contributions": {2024: 2_000, 2025: 0}}
    B = {"age": {2024: 67}, "employment_income": {2024: 300_000, 2025: 0, 2026: 0}, "self_employment_income": {2024: 0, 2025: 20_000, 2026: 50_000}, "trading_allowance_deduction": {2024: 0, 2025: 0, 2026: 0}, "trading_loss": {2024: 90_000}, "employee_pension_contributions": {2024: 0}}
    ask = [(v, y) for y in (2024, 2025, 2026, 2027) for v in ("loss_relief", G, "taxable_self_employment_income")]
    for region in ("SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"):
        both = {}
        for name, people in (("a", {"a": A}), ("b", {"b": B})):
            both[name] = vals(Simulation(situation=home(people, region)), *ask)
        pair = vals(Simulation(situation=home({"a": A, "b": B}, region, together=True)), *ask)
        same = all(p[2] == x[2] + y[2] for p, x, y in zip(pair, both["a"], both["b"]))
        out.append(f"couple {region} same={same} {pair if region == 'SCOTLAND' else ''}")
    # A chart over pay: each point against its own simulation.
    situation = home({"a": A, "b": B}, together=True)
    situation["axes"] = [[{"name": "employment_income", "index": 0, "period": "2024", "min": 0, "max": 40_000, "count": 5}]]
    asks = [("loss_relief", 2025), ("loss_relief", 2026), ("income_tax", 2026)]
    chart = vals(Simulation(situation=situation), *asks)
    points = []
    for pay in (0, 10_000, 20_000, 30_000, 40_000):
        points.append(vals(Simulation(situation=home({"a": {**A, "employment_income": {**A["employment_income"], 2024: pay}}, "b": B}, together=True)), *asks))
    out.append(f"chart same={[c[2] == sum((p[i][2] for p in points), []) for i, c in enumerate(chart)]} {chart}")

    def branches():
        s = Simulation(situation=home({"a": A}))
        look = lambda sim: [round(float(sim.calculate("loss_relief", y)[0]), 2) for y in (2027, 2026, 2025)]
        got = [look(s)]
        b = s.get_branch("b")
        b.set_input("trading_loss", 2024, np.array([20_000.0]))
        c = b.get_branch("c")
        c.set_input("employment_income", 2024, np.array([0.0]))
        got += ["b", look(b), "c", look(c), "parent", look(s)]
        d = s.get_branch("d")
        d.set_input("employment_income", 2024, np.array([0.0]))
        got += ["d", look(d)]
        fresh = lambda **k: look(Simulation(situation=home({"a": {**A, **k}})))
        pay = {**A["employment_income"], 2024: 0}
        got += ["fresh b", fresh(trading_loss={2024: 20_000, 2026: 1_000}), "fresh c", fresh(trading_loss={2024: 20_000, 2026: 1_000}, employment_income=pay), "fresh d", fresh(employment_income=pay)]
        return got

    out.append(show("branches", branches))

    def reforms():
        got = []
        for name, reform in (("none", None), ("allowance 0", {"gov.hmrc.income_tax.allowances.trading_allowance.amount": {"2024": 0}}), ("basic 30%", {"gov.hmrc.income_tax.rates.uk[0].rate": {"2024": 0.3}})):
            s = Simulation(situation=home({"a": A, "b": B}), reform=reform)
            got.append((name, vals(s, ("loss_relief", 2026), ("loss_relief", 2027), ("income_tax", 2026))))
        return got

    out.append(show("reforms", reforms))
    # periods
    for v in ("loss_relief", "trading_loss"):
        for p in ("2025-01", "2025-01-01", "year:2025:2", "2025-04", "year:2025", "ETERNITY", "foo", 2025):
            q = {"age": {2024: 40}, "employment_income": {2024: 0}, "self_employment_income": {2024: 0}, v: {p: 7_000}}
            out.append(show(f"{v} {p}", lambda: vals(Simulation(situation=home({"a": q})), (v, 2025), ("loss_relief", 2026))))
    raise AssertionError("\n" + "\n".join(out))
