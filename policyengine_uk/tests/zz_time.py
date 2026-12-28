"""Throwaway timing, not for merging: made-up homes only."""

import json
import resource
import sys
import time
import gc
from collections import Counter

import numpy as np
import pandas as pd

from policyengine_uk import Microsimulation as Sim
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.utils import prepared_baseline as helper


def homes(path, count=200):
    rng = np.random.default_rng(2862)
    adults, children = rng.integers(1, 3, count), rng.integers(0, 4, count)
    size = adults + children
    home = np.repeat(np.arange(1, count + 1), size)
    place = np.concatenate([np.arange(n) for n in size])
    adult = place < np.repeat(adults, size)
    people = len(home)
    old = np.repeat(rng.random(count) < 0.25, size)

    def money(share, top, who):
        return np.where(who & (rng.random(people) < share), rng.integers(0, top, people), 0) * 1.0

    age = np.where(adult, np.where(old, rng.integers(66, 95, people), rng.integers(19, 66, people)), rng.integers(0, 16, people))
    person = pd.DataFrame(
        {
            "person_id": np.arange(1, people + 1),
            "person_benunit_id": home * 10,
            "person_household_id": home * 100,
            "age": age,
            "is_parent": adult & (np.repeat(children, size) > 0),
            "employment_income": money(0.7, 130_000, adult & ~old),
            "self_employment_income": money(0.2, 60_000, adult),
            "private_pension_income": money(0.6, 30_000, adult & old),
            "savings_interest_income": money(0.3, 4_000, adult),
            "dividend_income": money(0.1, 20_000, adult),
            "employee_pension_contributions": money(0.4, 4_000, adult & ~old),
            "capital_gains_before_response": money(0.1, 50_000, adult),
        }
    )
    benunit = pd.DataFrame(
        {
            "benunit_id": np.arange(1, count + 1) * 10,
            "would_claim_uc": rng.random(count) < 0.7,
        }
    )
    household = pd.DataFrame(
        {
            "household_id": np.arange(1, count + 1) * 100,
            "household_weight": rng.integers(1, 5_000, count) * 1.0,
            "region": rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"], count),
            "tenure_type": rng.choice(["OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"], count),
            "rent": rng.integers(0, 14_000, count) * 1.0,
            "council_tax": rng.integers(0, 3_000, count) * 1.0,
            "full_rate_vat_consumption": rng.integers(0, 20_000, count) * 1.0,
        }
    )
    UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=2025).save(str(path))
    return path



def main(mode, path, small):
    out = {}

    def reform(i):
        return Scenario(
            parameter_changes={
                "gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000 + 100 * i
            }
        )

    def consume(i, where, **options):
        gc.collect()
        t0 = time.perf_counter()
        world = Sim(dataset=where, scenario=reform(i), warn_on_missing_takeup_inputs=False, **options)
        t1 = time.perf_counter()
        if "60000" in str(path) and i in (2, 3):
            return [t1 - t0, 0, 0, 0.0, 0.0]
        one = np.asarray(world.calculate("household_net_income", 2026)).sum()
        t2 = time.perf_counter()
        two = np.asarray(world.baseline.calculate("household_net_income", 2026)).sum()
        t3 = time.perf_counter()
        print("##", i, round(t1 - t0, 2), round(t2 - t1, 2), round(t3 - t2, 2), rss(), flush=True)
        return [t1 - t0, t2 - t1, t3 - t2, float(one), float(two)]

    def rss():
        for line in open("/proc/self/status"):
            if line.startswith("VmRSS"):
                return int(line.split()[1]) // 1024

    build = lambda **k: Sim(dataset=path, scenario=reform(1), warn_on_missing_takeup_inputs=False, **k)

    def stored(world):
        return {
            (name, str(period)): np.asarray(holder.get_array(period))
            for population in world.populations.values()
            for name, holder in population._holders.items()
            for period in holder.get_known_periods()
        }

    cold = build(prepared_baseline=Sim.prepare_baseline(dataset=path))
    t = time.perf_counter()
    cold.baseline.calculate("household_net_income", 2026)
    out["cold"] = round(time.perf_counter() - t, 2)
    prepared = Sim.prepare_baseline(dataset=path)
    prepared._simulation.calculate("household_net_income", 2026)
    t = time.perf_counter()
    warm = build(prepared_baseline=prepared)
    out["warm build"] = round(time.perf_counter() - t, 2)
    t = time.perf_counter()
    warm.baseline.calculate("household_net_income", 2026)
    out["warm"] = round(time.perf_counter() - t, 2)
    one, two = stored(cold.baseline), stored(warm.baseline)
    out["arrays"] = [len(one), len(two), one.keys() == two.keys(), sum(not np.array_equal(one[k], two[k]) for k in one.keys() & two.keys())]
    out["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    print("@@" + json.dumps(out))


if __name__ == "__main__":
    if sys.argv[1] == "make":
        homes(sys.argv[2], int(sys.argv[3]))
    else:
        main(*sys.argv[1:])
