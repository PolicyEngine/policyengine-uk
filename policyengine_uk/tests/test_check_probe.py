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


RATE = {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2026": 0.16}}


def workers(pay, first=1, region="LONDON", **kw):
    ids = np.arange(first, first + len(pay))
    return Simulation(dataset=UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40,
                             "employment_income": np.array(pay, dtype=float)}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": region, "tenure_type": "OWNED_OUTRIGHT",
                                "rent": 0.0, "council_tax": 0.0}), fiscal_year=2026), **kw)


def take(r, d):
    r.build_from_populations(d.populations)
    return r


PAY = "employment_income"


class NeutraliseTax(Reform):
    def apply(self):
        self.neutralize_variable("income_tax")


def test_probe():
    look("P0 worked", lambda: (lambda r: (v(r.baseline, PAY), v(r, PAY)))(take(workers([40000], 2, reform=RATE), workers([30000]))))
    look("P0 no reforms", lambda: (lambda r: (v(r.baseline, PAY), v(r, PAY)))(take(workers([40000], 2), workers([30000]))))

    def none():
        r = workers([40000], 2)
        r.baseline = None
        take(r, workers([30000]))
        return v(r, PAY), r.baseline
    look("P0 no baseline", none)

    def both():
        d, r = workers([30000], reform=NeutraliseTax), workers([40000], 2, reform=NeutraliseTax)
        take(r, d)
        return v(r, "income_tax"), v(r.baseline, "income_tax"), v(r.baseline.baseline, "income_tax")
    look("P1 both neutralise tax", both)

    class Remove(Reform):
        def apply(self):
            self.variables.pop("child_benefit_opts_out", None)
            self.variables.pop("income_tax")

    def removed():
        d, r = workers([30000], reform=Remove), workers([40000], 2, reform=Remove)
        take(r, d)
        return "income_tax" in r.tax_benefit_system.variables, v(r, PAY), v(r.baseline, "income_tax")
    look("P1 both remove tax", removed)

    def trace():
        d, r = workers([32000]), workers([40000], 2, trace=True)
        r.calculate(PAY, 2026)
        take(r, d)
        now = v(r, PAY)
        return now, [float(t.value[0]) for t in r.tracer.trees], len(r.baseline.tracer.trees)
    look("P2 trace", trace)

    def phantom():
        d, r = workers([30000], reform=NeutraliseTax), workers([40000], 2)
        take(r, d)
        return "taker", v(r, "income_tax"), "its baseline", v(r.baseline, "income_tax")
    look("donor neutralises tax", phantom)
    look("four pays, mirror", lambda: (lambda d, r: (v(r, PAY, 2026, True), v(r.baseline, PAY, 2026, True), v(workers([0, 5000, 12570, 60000], reform=RATE), PAY, 2026, True)))(
        *(lambda d: (d, take(workers([1], 9, reform=RATE), d)))(workers([0, 5000, 12570, 60000]))))

    def agree(region, reform):
        d = workers([0, 9000, 30000, 130000], region=region)
        r = take(workers([1], 9, reform=reform), d)
        new = workers([0, 9000, 30000, 130000], region=region, reform=reform)
        bad = []
        for y in (2026, 2027, 2029):
            for n in ("household_net_income", "income_tax", "relative_income_change", "relative_wage_change", "baseline_employer_cost", "marginal_tax_rate"):
                for a, b, w in ((r, new, "self"), (r.baseline, new.baseline, "base")):
                    if w == "base" and n.startswith("relative"):
                        continue
                    x, z = np.asarray(a.calculate(n, y), float), np.asarray(b.calculate(n, y), float)
                    if not np.allclose(x, z, atol=0.02, rtol=1e-5, equal_nan=True):
                        bad.append((n, y, w, x.tolist(), z.tolist()))
        return bad[:2] or "same as new"
    for region in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        look(f"{region} reform", lambda: agree(region, RATE))
    look("LONDON none", lambda: agree("LONDON", None))
    LSR = {"gov.simulation.labour_supply_responses.income_elasticity": {"2026": -0.1},
           "gov.simulation.labour_supply_responses.substitution_elasticity": {"2026": 0.2},
           "gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.25}}

    def response():
        d = workers([20000, 45000])
        r = take(workers([1], 9, reform=LSR), d)
        new = workers([20000, 45000], reform=LSR)
        return [v(s, "employment_income_behavioral_response", 2026, True) for s in (r, new)]
    look("responses, taker and new", response)

    def cycle():
        r = workers([1], 9)
        r.baseline.baseline = r.baseline
        take(r, workers([30000]))
        return v(r, PAY), v(r.baseline, PAY)
    look("baseline is its own baseline", cycle)

    def own():
        s = workers([30000, 40000], reform=RATE)
        take(s, s.baseline)
        a = v(s, PAY, 2026, True), v(s.baseline, PAY, 2026, True)
        c = take(s, s.clone())
        return a, v(c, PAY, 2026, True), v(c.baseline, PAY, 2026, True)
    look("own baseline, own clone", own)

    def later():
        d = workers([30000])
        r = take(workers([1], 9, reform=RATE), d)
        r.set_input("employment_income_before_lsr", 2026, [50000])
        return v(r, PAY), v(r.baseline, PAY), v(d, PAY)
    look("input after on taker only", later)

    def split_dataset():
        d = workers([30000, 1])
        r = take(workers([1], 9, reform=RATE), d)
        return r.dataset is r.baseline.dataset, r.dataset is r.baseline.baseline.dataset, UKSingleYearDataset.from_simulation(r.baseline, 2027).person[["person_id"]].values.ravel().tolist()
    look("dataset", split_dataset)
    show()
