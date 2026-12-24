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


import policyengine_uk.scenarios.uc_reform as uc

EL, DIS = "uc_LCWRA_element", "is_disabled_for_benefits"
ST = "uc_receives_new_claimant_health_element"
OFF = {"gov.dwp.universal_credit.rebalancing.active": False}


def one(dis=True, bu=None, **kw):
    return Simulation(situation={"people": {"a": {"age": {2025: 40}, DIS: {2025: dis}}},
                                 "benunits": {"b": {"members": ["a"], **(bu or {})}}}, **kw)


def take(r, d):
    r.build_from_populations(d.populations)
    return r


class N(Reform):
    def apply(self):
        self.neutralize_variable(EL)


def modify(sim):
    sim.tax_benefit_system.neutralize_variable(EL)


def el(s, y=2026):
    return round(v(s, EL, y) / 12, 2)


def test_probe():
    def neutral(**kw):
        d = one(**kw)
        r = take(one(False), d)
        ex = Simulation(situation={"people": {"a": {"age": {2025: 40}}}})
        return "donor", el(d), "taker", el(r), "its baseline", el(r.baseline), "clone", el(r.clone()), "2027", el(r, 2027)
    look("reform class", lambda: neutral(reform=N))
    look("modifier after data", lambda: neutral(scenario=Scenario(simulation_modifier=modify)))
    look("modifier before data", lambda: neutral(scenario=Scenario(simulation_modifier=modify, applied_before_data_load=True)))

    def runtime():
        d = one()
        d.apply_reform(N)
        r = take(one(False), d)
        return el(d), el(r), el(r.baseline)
    look("applied to a built simulation", runtime)

    def taker():
        d = one()
        r = take(one(False, reform=N), d)
        return el(r), el(r.baseline)
    look("taker neutralises", taker)

    def pay():
        a = one()
        a.set_input("employment_income_before_lsr", 2026, [200000])
        b = Simulation(situation={"people": {"a": {"age": {2025: 40}, DIS: {2025: True}, "employment_income": {2026: 200000}}}})
        return [(v(a, "universal_credit", y), v(b, "universal_credit", y), el(a, y), el(b, y)) for y in (2026, 2027, 2030)]
    look("pay later, before_lsr", pay)

    def again(changed_status):
        d = one()
        if changed_status:
            d.set_input(ST, 2026, [True])
        d.set_input(EL, 2027, [1200])
        r = take(one(False), d)
        r2 = take(one(False, reform={"gov.dwp.universal_credit.rebalancing.new_claimant_health_element": {"2026": 100}}), r)
        return [el(x, y) for x in (r, r.baseline, r2, r2.baseline) for y in (2026, 2027, 2028)]
    look("chain with a supplied element", lambda: again(True))
    look("chain without a status", lambda: again(False))
    show()
