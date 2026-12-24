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
    def trace():
        d, r = workers([32000]), workers([40000], 2, trace=True, reform=RATE)
        r.calculate(PAY, 2026)
        take(r, d)
        now = v(r, PAY)
        return now, [float(t.value[0]) for t in r.tracer.trees], len(getattr(r.baseline.tracer, 'trees', []))
    look("P2 trace", trace)

    def cycle():
        r = workers([1], 9)
        r.baseline.baseline = r.baseline
        take(r, workers([30000]))
        return v(r, PAY), v(r.baseline, PAY)
    look("baseline is its own baseline", cycle)

    show()
