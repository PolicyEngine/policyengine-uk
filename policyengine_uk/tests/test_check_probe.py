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


from policyengine_uk.tests.stored_draw_fixtures import one_person_units_frame

EL, ST = "uc_LCWRA_element", "uc_receives_new_claimant_health_element"
DR, CAP = "uc_new_claimant_health_element_draw", "uc_limited_capability_for_WRA"
F = "gov.dwp.universal_credit.elements.disabled.amount"


def data(count=3, **cols):
    c = {CAP: {y: np.ones(count, dtype=bool) for y in range(2025, 2033)}, **cols}
    return Simulation(dataset=one_person_units_frame(count=count, columns=c))


def test_probe():
    look("element in a dataset", lambda: v(data(**{EL: {2026: np.full(3, 3000.0)}}), EL, 2026, True))

    def draw_added():
        s = data()
        a = v(s, EL, 2026, True)
        s.set_input(DR, 2025, [0.01, 0.9, 0.9])
        return a, v(s, EL, 2026, True), v(s, ST, 2026, True), v(s, ST, 2030, True)
    look("draw added to seeded data", draw_added)

    def draw_deleted():
        s = data(**{DR: np.array([0.01, 0.9, 0.9], dtype=np.float32)})
        a = v(s, EL, 2026, True)
        s.delete_arrays(DR)
        return a, v(s, EL, 2026, True)
    look("draw deleted", draw_deleted)

    def children():
        def fam(flag, age=30):
            return Simulation(situation={
                "people": {"a": {"age": {2025: age}, "is_disabled_for_benefits": {2025: flag}, "employment_income_before_lsr": {2025: 12000}},
                           "b": {"age": {2025: 30}, "is_disabled_for_benefits": {2025: True}}, "c": {"age": {2025: 4}}},
                "benunits": {"x": {"members": ["a", "b", "c"]}}, "households": {"h": {"members": ["a", "b", "c"], "region": {2025: "SCOTLAND"}}}})
        s, new = fam(False), fam(True)
        s.set_input("is_disabled_for_benefits", 2025, [True, False, False])
        t = fam(True)
        t.set_input("is_disabled_for_benefits", 2025, [False, False, True])
        return [(v(x, EL), v(x, "universal_credit")) for x in (fam(False), s, new, t)]
    look("couple with a child in Scotland: b, a, both, child only", children)

    def nil_twice():
        s = Simulation(situation={"people": {"a": {"age": {2025: 40}, "is_disabled_for_benefits": {2025: True}}}})
        Scenario(parameter_changes={F: 0}).apply(s)
        s.apply_reform({"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2026-12-31": 0.21}})
        s.set_input("is_disabled_for_benefits", 2027, [False])
        return [v(s, EL, y) for y in (2025, 2026, 2027, 2028, 2032, 2033)]
    look("nil, a reform, then the flag off from 2027", nil_twice)
    show()
