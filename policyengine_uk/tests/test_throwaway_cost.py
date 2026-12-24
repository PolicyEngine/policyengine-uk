"""Throwaway: time and memory of a transfer, 50,000 single people a side."""

import time
import tracemalloc

import numpy as np
import pandas as pd

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

RISE = {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2026": 0.16}}


def data(first, pay, count=50_000):
    ids = first + np.arange(count)
    person = {"person_id": ids, "person_benunit_id": ids, "person_household_id": ids}
    return UKSingleYearDataset(
        person=pd.DataFrame({**person, "age": 40, "employment_income": float(pay)}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=2026,
    )


def test_print():
    lines = []
    for reform in (None, RISE):
        donor = Simulation(dataset=data(1, 30_000))
        recipient = Simulation(dataset=data(100_001, 40_000), reform=reform)
        columns = sum(
            table.memory_usage(index=True, deep=False).sum()
            for single in donor.dataset.datasets.values()
            for table in single.tables
        )
        held = sum(
            array.nbytes
            for population in donor.populations.values()
            for holder in population._holders.values()
            for array in holder._memory_storage._arrays.values()
        )
        lines.append(f"tables {columns / 2**20:.0f} MiB, inputs {held / 2**20:.0f} MiB")
        for _ in range(3):
            start = time.perf_counter()
            recipient.build_from_populations(donor.populations)
            lines.append(f"{time.perf_counter() - start:.2f} s")
        tracemalloc.start()
        recipient.build_from_populations(donor.populations)
        now, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        lines.append(f"held {now / 2**20:.0f} MiB, peak {peak / 2**20:.0f} MiB")
    raise AssertionError(" / ".join(lines))
