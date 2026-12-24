import signal
import warnings

import numpy as np
import pandas as pd
import pytest

from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_uk import Scenario, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset, filter_dataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
LINES = []


def look(name, f):
    def late(*args):
        raise TimeoutError("took 100 s")

    signal.signal(signal.SIGALRM, late)
    signal.alarm(100)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = f()
    except BaseException as error:
        out = f"RAISED {type(error).__name__}: {str(error)[:230]}"
    finally:
        signal.alarm(0)
    LINES.append(f"{name} => {out}")


def v(sim, name, year=2026, every=False):
    a = np.asarray(sim.calculate(name, year))
    a = a.astype(float) if a.dtype.kind in "biuf" else a
    return [round(float(x), 2) for x in a] if every else round(float(a[0]), 2)


def show():
    pytest.fail("\n".join(LINES), pytrace=False)


import threading

import policyengine_uk.simulation as us
from policyengine_core.periods import MONTH, YEAR
from policyengine_core.variables import Variable
from policyengine_uk.data.savings_income_projection import GDP_PER_HEAD, OBR_SAVINGS_INCOME_2022_2025
from policyengine_uk.entities import Person

REP = "state_pension_reported"


def data(first, count=1, reform=None, rule=GDP_PER_HEAD, pay=0.0, **report):
    ids = np.arange(first, first + count)
    return Simulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids,
                                 "age": 70, "gender": "MALE", "savings_interest_income": 1000.0,
                                 "employment_income": pay, **report}),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON",
                                    "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
            fiscal_year=2023, savings_income_projection=rule),
        reform=reform)


def take(r, d):
    r.build_from_populations(d.populations)
    return r


class probe_extra(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Probe"

    def formula(person, period):
        return 2 * person("employment_income", period)


class AddVariable(Reform):
    def apply(self):
        self.add_variable(probe_extra)


class NeutraliseTax(Reform):
    def apply(self):
        self.neutralize_variable("income_tax")


def test_probe(monkeypatch):
    def crossing(way, write):
        d, r = data(1, state_pension_reported=5967.0), data(2)
        take(r, d)
        a, b = (d, r) if way == "donor" else (r, d)
        t = a.dataset[2023].tables[0]
        if write == "array":
            t[REP].array[0] = 1234
        else:
            t[REP] = [np.nan]
            t[REP].array.fillna(99.0, copy=False)
        return [filter_dataset(s, household_id=1, year=2023).person[REP].tolist() for s in (b,)], b.dataset[2023].person[REP].tolist()
    for way in ("donor", "recipient"):
        for write in ("array", "fillna"):
            look(f"P1 write {write} on {way}", lambda: crossing(way, write))

    def branches():
        x = data(1, state_pension_reported=5967.0).get_branch("x")
        x.set_input(REP, 2023, [8000])
        y = x.get_branch("y")
        y.set_input("hours_worked", 2023, [777])
        r = take(data(2).get_branch("y").get_branch("x"), y)
        ex = UKSingleYearDataset.from_simulation(r, 2023).person
        return v(r, REP, 2023), v(r, "hours_worked", 2023), ex[REP].tolist(), ex["hours_worked"].tolist()
    look("P2 branch order", branches)

    def carry():
        x = data(1, state_pension_reported=5967.0).get_branch("x")
        x.set_input("hours_worked", 2023, [100])
        y = x.get_branch("y")
        y.set_input("hours_worked", 2024, [200])
        x2 = data(1).get_branch("x")
        r = take(data(2).get_branch("y").get_branch("x"), y)
        return [(v(y, "hours_worked", k), v(r, "hours_worked", k)) for k in (2022, 2023, 2024, 2025, 2026)]
    look("inputs of two years on two branches", carry)

    def lock():
        d, r = data(1, state_pension_reported=5967.0), data(2, state_pension_reported=5200.0)
        d.dataset[2023].tables[0].attrs["k"] = threading.Lock()
        try:
            take(r, d)
        except TypeError:
            pass
        return v(r, "person_id", 2023), r.dataset[2023].person.person_id.tolist(), v(r, REP, 2023), v(r, "state_pension", 2023)
    look("P2 lock", lock)

    def added():
        r = take(data(2, reform=AddVariable, pay=100.0), data(1, pay=30000.0))
        return v(r, "probe_extra", 2025)
    look("variable the recipient's reform adds", added)
    look("same, donor's reform adds it", lambda: v(take(data(2, pay=100.0), data(1, pay=30000.0, reform=AddVariable)), "employment_income", 2025))

    def neutral():
        d = data(1, pay=30000.0, reform=NeutraliseTax)
        r = take(data(2, pay=100.0), d)
        ex = Simulation(dataset=UKSingleYearDataset.from_simulation(r, 2025))
        return v(d, "income_tax", 2025), v(r, "income_tax", 2025), v(ex, "income_tax", 2025)
    look("donor neutralises tax: donor, taker, taker reloaded", neutral)

    def neutral2():
        d = data(1, pay=30000.0)
        r = take(data(2, pay=100.0, reform=NeutraliseTax), d)
        return v(d, "income_tax", 2025), v(r, "income_tax", 2025)
    look("taker neutralises tax: donor, taker", neutral2)

    def amounts():
        d = data(1, count=4, pay=[0.0, -0.0, 12570.0, 50270.0], self_employment_income=[-500.0, 0.0, 1.0, 100000.0],
                 capital_gains_badr=[0.0, 100.0, 0.0, 3000.0], state_pension_reported=[0.0, 5967.0, 10600.20, 1.0])
        r = take(data(11, state_pension_reported=5200.0), d)
        out = []
        for y in (2023, 2024, 2025, 2029):
            a = Simulation(dataset=UKSingleYearDataset.from_simulation(d, y))
            b = Simulation(dataset=UKSingleYearDataset.from_simulation(r, y))
            for n in ("state_pension", "income_tax", "household_net_income", "capital_gains_tax", "self_employment_income"):
                w = [v(s, n, y, True) for s in (d, r, a, b)]
                if not w[0] == w[1] or not w[2] == w[3]:
                    out.append((n, y, w))
        return out[:4] or ("same", v(r, "state_pension", 2024, True))
    look("four people, four years: donor=taker, reloads equal", amounts)

    def everything():
        d = data(1, count=2, pay=[30000.0, 0.0], state_pension_reported=[0.0, 5967.0])
        r = take(data(11), d)
        bad, n = [], 0
        for name in d.tax_benefit_system.variables:
            got = []
            for s in (d, r):
                try:
                    got.append(np.asarray(s.calculate(name, 2025)).tolist())
                except Exception as error:
                    got.append(type(error).__name__)
            n += 1
            if str(got[0]) != str(got[1]):
                bad.append((name, got))
        return n, bad[:8]
    look("every variable 2025, donor against taker", everything)

    def self_and_twice():
        s = data(1, state_pension_reported=5967.0)
        take(s, s)
        c = take(s, s.clone())
        take(c, data(2, state_pension_reported=5200.0))
        return v(c, "state_pension", 2023), c.dataset[2023].person.person_id.tolist()
    look("own populations, own clone, another", self_and_twice)
    show()
