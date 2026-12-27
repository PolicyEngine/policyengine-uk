"""Throwaway: peak memory and time of household net income on made-up homes."""

import os
import subprocess
import sys

VARIANTS = os.environ.get("VARIANTS", "new nodrop off").split()
PEOPLE = 100_000
YEAR = 2026


def population(n=PEOPLE, seed=3347):
    import numpy as np
    import pandas as pd

    g = np.random.default_rng(seed)
    person, benunit, household = [], [], []
    sizes = g.choice([1, 2, 3, 4], size=n, p=[0.3, 0.4, 0.15, 0.15])
    sizes = sizes[np.cumsum(sizes) <= n]
    home = np.repeat(np.arange(len(sizes)), sizes)
    count = len(home)
    first = np.cumsum(np.r_[0, sizes[:-1]])
    place = np.arange(count) - first[home]
    # The first two are a couple in most homes. Others live as families of one.
    couple = (g.random(len(sizes)) < 0.7)[home]
    new_family = (place == 0) | (place >= 2) | ((place == 1) & ~couple)
    family = np.cumsum(new_family) - 1
    pensioner = (g.random(len(sizes)) < 0.25)[home]
    age = np.where(pensioner & (place < 2), g.integers(66, 90, count), g.integers(19, 65, count))
    kind = g.random(count)
    wages = np.where(
        kind < 0.35, g.uniform(500, 17_000, count),
        np.where(kind < 0.85, g.uniform(12_000, 60_000, count), g.uniform(50_000, 160_000, count)),
    ).round(2)
    wages = np.where(g.random(count) < np.where(pensioner, 0.8, 0.15), 0, wages)
    net_pay = np.where(g.random(count) < 0.45, 1, 0) * wages * g.uniform(0.02, 0.12, count)
    net_pay = np.where(g.random(count) < 0.02, wages * g.uniform(0.3, 1, count), net_pay).round(2)
    some = lambda share, top: (np.where(g.random(count) < share, g.uniform(0, top, count), 0)).round(2)
    person = pd.DataFrame(dict(
        person_id=np.arange(count) + 1,
        person_benunit_id=family + 1,
        person_household_id=home + 1,
        age=age,
        employment_income=wages,
        employee_pension_contributions=net_pay,
        personal_pension_contributions=some(0.12, 4_000),
        savings_interest_income=some(0.3, 4_000),
        dividend_income=some(0.12, 15_000),
        property_income=some(0.05, 15_000),
        private_pension_income=np.where(pensioner & (place < 2), some(0.8, 25_000), 0),
        state_pension=np.where(age >= 66, 11_000.0, 0),
        self_employment_income=some(0.1, 30_000),
    ))
    families = family.max() + 1
    benunit = pd.DataFrame(dict(benunit_id=np.arange(families) + 1))
    regions = ["LONDON", "NORTH_WEST", "SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
    household = pd.DataFrame(dict(
        household_id=np.arange(len(sizes)) + 1,
        household_weight=np.full(len(sizes), 500.0),
        region=g.choice(regions, len(sizes)),
        rent=np.where(g.random(len(sizes)) < 0.4, 7_800.0, 0),
        council_tax=np.full(len(sizes), 1_700.0),
        tenure_type=np.where(g.random(len(sizes)) < 0.4, "RENT_PRIVATELY", "OWNED_OUTRIGHT"),
    ))
    return person, benunit, household


def status(key):
    for line in open("/proc/self/status"):
        if line.startswith(key):
            return int(line.split()[1]) / 1024


def reset():
    with open("/proc/self/clear_refs", "w") as f:
        f.write("5")


def measure(variant):
    import ctypes
    import gc
    import resource
    import time

    import numpy as np

    from policyengine_uk import Microsimulation
    from policyengine_uk.data.dataset_schema import UKSingleYearDataset

    person, benunit, household = population()
    data = UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=YEAR)
    t = time.time()
    sim = Microsimulation(dataset=data)
    built = time.time() - t
    variables = sim.tax_benefit_system.variables
    name = "low_earners_pension_payment"
    calls = []
    if name in variables:
        formula = next(iter(variables[name].formulas.values()))
        scope = getattr(formula, "__func__", formula).__globals__
        real = scope["person_variable_with_inputs"]
        original = scope["payment_to"]
        spent = [0.0]

        def timed(person, *a, **k):
            t = time.time()
            value = original(person, *a, **k)
            spent[0] += time.time() - t
            return value

        scope["payment_to"] = timed
        if variant == "nodrop":
            drop = type(sim).drop_computed_arrays
            for cls in type(sim).__mro__:
                if "drop_computed_arrays" in vars(cls):
                    own = cls
                    break
            type_drop = own.drop_computed_arrays

            def kept(self):
                if self.branch_name.startswith("low_earners_pension_payment"):
                    return 0
                return type_drop(self)

            own.drop_computed_arrays = kept
        if variant == "off":
            scope["payment_to"] = lambda person, *a, **k: np.zeros(person.count)

        def counted(simulation, period, inputs, output, **k):
            held = []

            def inner(people, period):
                held.append(people.simulation)
                return output(people, period)

            t = time.time()
            values = real(simulation, period, inputs, inner, **k)
            calls.append((simulation.populations["person"].count, round(time.time() - t, 2)))
            if variant == "release":
                from policyengine_uk.utils.household_subset import _release_branch

                _release_branch(held[0])
            return values

        scope["person_variable_with_inputs"] = counted
    gc.collect()
    before = status("VmRSS")
    reset()
    t = time.time()
    income = np.asarray(sim.calculate("household_net_income", YEAR), dtype=float)
    took = time.time() - t
    peak = status("VmHWM")
    gc.collect()
    ctypes.CDLL("libc.so.6").malloc_trim(0)
    after = status("VmRSS")
    paid = np.asarray(sim.calculate(name, YEAR), dtype=float) if name in variables else np.zeros(1)
    print(
        f"RESULT {variant}: people {len(person)} net pay {(person.employee_pension_contributions > 0).sum()}"
        f" built {built:.0f}s net income {took:.1f}s before {before:.0f} peak {peak:.0f} after {after:.0f} MiB"
        f" maxrss {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} income {income.sum():.2f}"
        f" paid {(paid > 0).sum()} total {paid.sum():.2f} payment_to {spent[0] if name in variables else 0:.1f}s branches {calls}"
    )


def test_memory():
    import pytest

    out = []
    for variant in VARIANTS:
        run = subprocess.run([sys.executable, __file__, variant], capture_output=True, text=True, timeout=900)
        out += [l for l in run.stdout.splitlines() if l.startswith("RESULT")] or [run.stderr[-900:]]
    pytest.fail("\n".join(out), pytrace=False)


if __name__ == "__main__":
    measure(sys.argv[1])
