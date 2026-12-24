import time

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

ROWS = []


def add(name, f):
    try:
        ROWS.append(f"{name}: {f()}")
    except Exception as e:
        ROWS.append(f"{name}: !! {type(e).__name__}: {' '.join(str(e).split())[:230]}")


def hh(people, one_family=False):
    if one_family:
        return dict(people=people, benunits=dict(f=dict(members=list(people))), households=dict(h=dict(members=list(people))))
    return dict(people=people, benunits={f"{n}f": dict(members=[n]) for n in people}, households={f"{n}h": dict(members=[n]) for n in people})


def vals(sim, name, years):
    return [np.round(np.asarray(sim.calculate(name, y), dtype=float), 2).tolist() for y in years]


def data(year=2024, **p):
    n = len(next(iter(p.values())))
    i = np.arange(1, n + 1)
    return UKSingleYearDataset(
        person=pd.DataFrame(dict(person_id=i, person_benunit_id=i, person_household_id=i, age=40, **p)),
        benunit=pd.DataFrame(dict(benunit_id=i)),
        household=pd.DataFrame(dict(household_id=i, household_weight=1.0, region="LONDON", tenure_type="OWNED_OUTRIGHT", rent=0.0, council_tax=0.0)),
        fiscal_year=year,
    )


def test_table():
    Y = range(2024, 2034)
    S3 = ("loss_relief", "trade_loss_relief_against_general_income", "income_tax", "ni_class_4_losses_brought_forward")
    d = dict(trading_loss=[5000.0, 5000.0, 0.0, 9000.0], employment_income=[0.0, 40000.0, 40000.0, 3000.0], self_employment_income=[0.0, 0.0, 0.0, 30000.0])
    s = Microsimulation(dataset=data(**d))
    for v in S3:
        add(f"projected {v}", lambda: vals(s, v, Y))
    s2 = Microsimulation(dataset=data(loss_relief=[7000.0], trading_loss=[0.0], self_employment_income=[3000.0]))
    add("projected opening", lambda: vals(s2, "loss_relief", (2024, 2025, 2032, 2033)))
    s2b = Microsimulation(dataset=data(loss_relief=[7000.0], self_employment_income=[3000.0]))
    add("projected opening, no loss column", lambda: vals(s2b, "loss_relief", (2024, 2025, 2032, 2033)))

    def again():
        t = Microsimulation(dataset=s.dataset)
        return vals(t, "loss_relief", (2025, 2026, 2032)), vals(t, "income_tax", (2025, 2032))
    add("rebuilt from sim.dataset", again)

    def frame():
        t = Microsimulation(dataset=s.to_input_dataframe())
        return vals(t, "loss_relief", (2025, 2026, 2032)), vals(t, "income_tax", (2025, 2032))
    add("through an input frame", frame)

    def one_year():
        t = Microsimulation(dataset=UKSingleYearDataset.from_simulation(s, fiscal_year=2026))
        return vals(t, "loss_relief", (2026, 2027, 2032))
    add("re-exported at 2026", one_year)

    def reform():
        t = Microsimulation(dataset=data(**d), reform={"gov.hmrc.income_tax.rates.uk[0].rate": {"2025-01-01.2100-12-31": 0.25}})
        return vals(t, "loss_relief", (2025, 2026)), vals(t, "income_tax", (2025, 2026))
    add("projected, 25% basic rate", reform)
    # household descriptions
    p = lambda **k: dict(age={2024: 40}, **k)
    add("two, partial 7000", lambda: vals(Simulation(situation=hh(dict(a=p(trading_loss={2024: 10000}, loss_relief={2025: 7000}), b=p(trading_loss={2024: 10000})))), "loss_relief", (2025, 2026)))
    add("two, partial, str years", lambda: vals(Simulation(situation=hh(dict(a=p(trading_loss={"2024": 10000}, loss_relief={"2025": 0}), b=p(trading_loss={"2024": 10000})))), "loss_relief", (2025, 2026)))
    add("two, full, used", lambda: [vals(x, v, (2025, 2026, 2027)) for x in [Simulation(situation=hh(dict(a=p(trading_loss={2024: 10000}, loss_relief={2025: 7000}, self_employment_income={2025: 2000, 2026: 5000}), b=p(trading_loss={2024: 10000}, loss_relief={2025: 10000}, self_employment_income={2025: 2000, 2026: 5000}))))] for v in ("loss_relief", "taxable_self_employment_income")])
    add("couple in one family", lambda: [vals(x, v, (2024, 2025, 2026, 2027)) for x in [Simulation(situation=hh(dict(a=p(trading_loss={2024: 10000}, self_employment_income={2025: 4000, 2026: 20000}), b=p(employment_income={2024: 30000, 2025: 30000, 2026: 30000})), True))] for v in ("loss_relief", "income_tax")])
    for first in (2010, 2013, 2015, 2016, 2017, 2018, 2020, 2022):
        for reset in (None, 2024):
            q = dict(age={2010: 30}, trading_loss={first: 5000})
            if reset:
                q["loss_relief"] = {reset: 0}
            add(f"loss {first} reset {reset}", lambda: vals(Simulation(situation=hh(dict(a=q))), "loss_relief", (2026,)))
            if reset is None:
                add(f"loss {first} tax 2026 with 40000 pay", lambda: vals(Simulation(situation=hh(dict(a=dict(q, employment_income={2010: 40000})))), "income_tax", (2026,)))
    # exact limits, negatives, zero
    for loss in (0, -5000, 12570, 0.01, 1e9):
        for prof in (0, 1000, 1000.01, 12570):
            q = p(trading_loss={2024: loss, 2025: 0, 2026: 0}, self_employment_income={2025: prof, 2026: prof})
            add(f"loss {loss} profit {prof}", lambda: [vals(x, v, (2025, 2026, 2027)) for x in [Simulation(situation=hh(dict(a=q)))] for v in ("loss_relief", "taxable_self_employment_income")])
    add("negative supplied opening", lambda: [vals(x, v, (2025, 2026)) for x in [Simulation(situation=hh(dict(a=p(loss_relief={2025: -5000}, self_employment_income={2025: 20000, 2026: 20000}))))] for v in ("loss_relief", "taxable_self_employment_income")])
    pay = dict(age={2025: 40}, trading_loss={2025: 5000}, employment_income={2025: 0, 2026: 30000}, self_employment_income={2025: 0, 2026: 5000})
    for st in ({}, dict(trading_allowance_claim_status={2026: "CLAIMANT"})):
        for ref in (None, {"gov.hmrc.income_tax.allowances.trading_allowance": {"2026-01-01.2100-12-31": 3000}}):
            add(f"example {st} {bool(ref)}", lambda: [vals(x, v, (2026, 2027)) for x in [Simulation(situation=hh(dict(a=dict(pay, **st))), reform=ref)] for v in ("income_tax", "loss_relief")])
    add("example one", lambda: [vals(x, v, (2025, 2026)) for x in [Simulation(situation=hh(dict(a=dict(age={2025: 40}, trading_loss={2025: 10000}, employment_income={2025: 40000, 2026: 40000}))))] for v in ("trade_loss_relief_against_general_income", "loss_relief", "income_tax")])
    for end in (2030, 2050, 2100, 2150):
        x = Simulation(situation=hh(dict(a=dict(age={2025: 20}, trading_loss={2025: 5000}))))
        t0 = time.time()
        add(f"to {end}", lambda: vals(x, "loss_relief", (end,)))
        ROWS[-1] += f" {time.time() - t0:.2f}s"
    axis = hh(dict(a=p(loss_relief={2025: 0}), b=p()))
    axis["axes"] = [[dict(name="trading_loss", min=0, max=10000, count=3, period=2024, index=1)]]
    add("axis", lambda: vals(Simulation(situation=axis), "loss_relief", (2025,)))
    pytest.fail("\n".join(ROWS), pytrace=False)
