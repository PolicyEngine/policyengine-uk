"""Throwaway: peak memory and time of household net income on made-up homes, a process for each."""

import gc
import hashlib
import resource
import subprocess
import sys
import time

import numpy as np
import pytest

YEAR = 2026
OFF = {"gov.hmrc.pensions.low_earners_pension_payment.in_effect": {"2015-01-01.2040-01-01": False}}


def population(target):
    import pandas as pd

    g = np.random.default_rng(4242)
    rows, bu, hh = [], [], []
    while len(rows) < target:
        h = len(hh) + 1
        hh.append(h)
        earners = int(g.choice([1, 1, 2, 2, 3, 4]))
        left = earners
        while left > 0:
            size = min(left, int(g.choice([1, 2])))
            bu.append(len(bu) + 1)
            for _ in range(size):
                rows.append((len(rows) + 1, bu[-1], h, int(g.integers(19, 74)), 1))
            for _ in range(int(g.choice([0, 0, 1, 2]))):
                rows.append((len(rows) + 1, bu[-1], h, int(g.integers(0, 16)), 0))
            left -= size
    a = np.array(rows)
    n = len(a)
    adult = a[:, 4] == 1
    pay = np.where(g.random(n) < 0.5, g.uniform(3_000, 20_000, n), g.lognormal(10.3, 0.6, n)) * adult * (g.random(n) < 0.85)
    paid = adult & (g.random(n) < 0.58)
    some = lambda share, top: np.round(adult * (g.random(n) < share) * g.uniform(0, top, n), 2)
    person = pd.DataFrame(dict(
        person_id=a[:, 0], person_benunit_id=a[:, 1], person_household_id=a[:, 2], age=a[:, 3],
        employment_income=np.round(pay, 2), employee_pension_contributions=np.round(pay * paid * g.uniform(0.02, 0.15, n), 2),
        personal_pension_contributions=np.minimum(pay, some(0.1, 3_000)), savings_interest_income=some(0.3, 2_500),
        dividend_income=some(0.1, 9_000), self_employment_income=some(0.1, 20_000), state_pension=np.where(a[:, 3] >= 67, 10_000.0, 0),
    ))
    k = len(hh)
    household = pd.DataFrame(dict(household_id=hh, household_weight=np.ones(k), rent=np.round(g.uniform(0, 12_000, k) * (g.random(k) < 0.4), 2),
                                  region=g.choice(["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"], k), council_tax=np.full(k, 1_600.0), tenure_type=np.where(g.random(k) < 0.4, "RENT_PRIVATELY", "OWNED_OUTRIGHT")))
    benunit = pd.DataFrame(dict(benunit_id=bu))
    return person, benunit, household


def run(mode):
    from policyengine_uk import Microsimulation
    from policyengine_uk.data.dataset_schema import UKSingleYearDataset

    person, benunit, household = population(100_000)
    sim = Microsimulation(dataset=UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=YEAR), reform=OFF if mode == "off" else None)
    now = lambda: int(open("/proc/self/statm").read().split()[1]) * 4096 / 2**20
    gc.collect()
    before, t = now(), time.time()
    net = np.asarray(sim.calculate("household_net_income", YEAR))
    took = time.time() - t
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    gc.collect()
    held = now()
    name = "low_earners_pension_payment"
    pay = np.asarray(sim.calculate(name, YEAR)) if name in sim.tax_benefit_system.variables else np.zeros(1)
    mark = lambda v: hashlib.sha256(v.astype(np.float32).tobytes()).hexdigest()[:10]
    print(f"MEM {mode} {__import__('policyengine_uk').__file__[-60:]} people {len(person)} net pay {(person.employee_pension_contributions > 0).sum()} before {before:.0f} peak {peak:.0f} held {held:.0f} MiB time {took:.1f} s paid {(pay > 0).sum()} sum {pay.astype(float).sum():.2f} net {mark(net)} pay {mark(pay)}")


def test_memory(tmp_path):
    main = "195fb88d13d271a515ddec492e52a1ccc5edf6c0"
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", main], check=True)
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tmp_path / "m"), main], check=True)
    script = tmp_path / "zz_memory.py"
    script.write_text(open(__file__).read())
    here = str(__import__("pathlib").Path(__file__).parents[2])
    out = []
    for mode in ("here", "main", "here", "main"):
        root = here if mode == "here" else str(tmp_path / "m")
        r = subprocess.run([sys.executable, str(script), mode], capture_output=True, text=True, cwd=tmp_path, env={**__import__("os").environ, "PYTHONPATH": root})
        out.append((r.stdout.strip().split("\n")[-1] or r.stderr[-300:])[:390])
    pytest.fail("\n".join(out), pytrace=False)


if __name__ == "__main__":
    run(sys.argv[1])
