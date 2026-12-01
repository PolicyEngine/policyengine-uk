"""Profile household net income with a deterministic, synthetic UK dataset."""

import argparse
import cProfile
import gc
import hashlib
import json
from pathlib import Path
from time import perf_counter
import tracemalloc

import numpy as np
import pandas as pd

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset


HOUSEHOLD_COUNT = 1_000
DATA_YEAR = 2025
PROFILE_YEAR = 2026
YEARS = range(DATA_YEAR, DATA_YEAR + 3)
TARGET = "household_net_income"


def synthetic_dataset():
    """Build a 1,000-household dataset with a range of incomes and family types."""
    rng = np.random.default_rng(483)
    households = np.arange(1, HOUSEHOLD_COUNT + 1)
    composition = households % 10
    partner = np.isin(composition, [2, 3, 4, 7, 8])
    children = np.isin(composition, [1, 3, 4, 5, 8])
    second_child = np.isin(composition, [3, 4, 8])
    sharer = np.isin(composition, [0, 5, 9])
    members = np.column_stack(
        [np.ones(HOUSEHOLD_COUNT, dtype=bool), partner, children, second_child, sharer]
    )
    household_index, role = np.nonzero(members)
    household_id = households[household_index]
    person_id = np.arange(1, len(role) + 1)
    extra_unit = role == 4
    benunit_id = household_id + extra_unit * len(households)
    is_child = (role == 2) | (role == 3)
    is_pensioner = (~is_child) & (composition[household_index] == 7)
    adult_age = rng.integers(22, 65, len(role))
    age = np.where(is_child, rng.integers(2, 17, len(role)), adult_age)
    age = np.where(is_pensioner, rng.integers(68, 90, len(role)), age)
    working_age = ~(is_child | is_pensioner)
    employed = working_age & (person_id % 7 < 4)
    self_employed = working_age & (person_id % 7 == 4)
    disabled = working_age & (person_id % 11 == 0)
    wages = np.where(employed, rng.integers(750, 285_000, len(role)), 0)
    wages = np.where(person_id % 4 < 3, wages / 8, wages)
    profit = np.where(self_employed, rng.integers(800, 90_000, len(role)), 0)
    gains = np.where(person_id % 19 == 0, rng.integers(1, 110_000, len(role)), 0)
    person = pd.DataFrame(
        {
            "person_id": person_id,
            "person_household_id": household_id,
            "person_benunit_id": benunit_id,
            "age": age,
            "employment_income": wages,
            "self_employment_income": profit,
            "is_disabled_for_benefits": disabled,
            "esa_income_reported": np.where(disabled & ~employed, 7_000, 0),
            "state_pension_reported": np.where(is_pensioner, 10_000, 0),
            "employee_pension_contributions": wages * (0.04 + (person_id % 9) / 100),
            "employer_pension_contributions": wages * (0.03 + (person_id % 9) / 100),
            "personal_pension_contributions": profit * 0.08,
            "savings_interest_income": np.where(is_child, 0, person_id % 111 * 45),
            "dividend_income": np.where(is_child, 0, person_id % 47 * 80),
            "capital_gains": gains,
            "capital_gains_badr": np.where(person_id % 3 == 0, gains * 0.4, 0),
            "capital_gains_residential_property": gains * (person_id % 5) / 16,
            "capital_gains_carried_interest": np.where(
                person_id % 7 == 0, gains * 0.2, 0
            ),
        }
    )
    units = np.unique(benunit_id)
    benunit = pd.DataFrame(
        {
            "benunit_id": units,
            "would_claim_uc": units % 5 != 0,
            "would_claim_housing_benefit": units % 7 != 0,
            "benunit_reported_capital": (units % 50) * 555.0,
        }
    )
    regions = np.array(
        ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
    )
    region = rng.choice(regions, len(households))
    tenure = rng.choice(
        [
            "RENT_FROM_COUNCIL",
            "RENT_FROM_HA",
            "RENT_PRIVATELY",
            "OWNED_OUTRIGHT",
            "OWNED_WITH_MORTGAGE",
        ],
        len(households),
    )
    household = pd.DataFrame(
        {
            "household_id": households,
            "household_weight": rng.uniform(0.5, 2, len(households)),
            "region": region,
            "tenure_type": tenure,
            "rent": np.where(
                np.char.startswith(tenure, "RENT"), 3700 + households % 57 * 190, 0
            ),
            "council_tax_band": rng.choice(["A", "B", "C", "D", "E"], len(households)),
            "council_tax": np.where(
                region == "NORTHERN_IRELAND", 0, 1000 + households % 51 * 45
            ),
            "domestic_rates": np.where(region == "NORTHERN_IRELAND", 1000, 0),
        }
    )
    return UKSingleYearDataset(
        person=person, benunit=benunit, household=household, fiscal_year=DATA_YEAR
    )


def profile(output):
    """Save separate profiles for construction and the first calculation."""
    dataset = synthetic_dataset()
    construction = cProfile.Profile()
    simulation = construction.runcall(Microsimulation, dataset=dataset)
    calculation = cProfile.Profile()
    calculation.runcall(simulation.calculate, TARGET, PROFILE_YEAR)
    construction.dump_stats(output / "construction.prof")
    calculation.dump_stats(output / "calculation.prof")


def memory():
    """Measure Python allocation peaks for construction and calculation."""
    dataset = synthetic_dataset()
    gc.collect()
    tracemalloc.start()
    simulation = Microsimulation(dataset=dataset)
    retained, construction_peak = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    simulation.calculate(TARGET, PROFILE_YEAR)
    _, calculation_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "retained": retained,
        "construction": construction_peak,
        "calculation": calculation_peak,
    }


def time_sample():
    """Measure both operations on a fresh simulation without profiler overhead."""
    dataset = synthetic_dataset()
    gc.collect()
    start = perf_counter()
    simulation = Microsimulation(dataset=dataset)
    built = perf_counter()
    simulation.calculate(TARGET, PROFILE_YEAR)
    finished = perf_counter()
    return built - start, finished - built, finished - start


def signature(value):
    """Record dtype and shape, and hash numeric array bytes or the JSON
    representation of object values.
    """
    array = np.asarray(value)
    data = (
        json.dumps(array.tolist(), default=str).encode()
        if array.dtype.hasobject
        else array.tobytes()
    )
    return [str(array.dtype), list(array.shape), hashlib.sha256(data).hexdigest()]


def snapshot():
    """Record inputs, weighted net income, and model outputs for the profiled periods."""
    simulation = Microsimulation(dataset=synthetic_dataset())
    weighted = {}
    for year in YEARS:
        result = simulation.calculate(TARGET, year)
        weighted[str(year)] = {
            "income": signature(result),
            "weights": signature(result.weights),
        }

    inputs = {}
    for year in simulation.dataset.years:
        dataset = simulation.dataset[year]
        for table_name, table in zip(dataset.table_names, dataset.tables):
            for column in table:
                inputs[f"{year}/{table_name}/{column}"] = signature(table[column])

    periods = {
        "eternity": ("eternity",),
        "year": tuple(str(year) for year in YEARS),
        "month": tuple(
            f"{year}-{month:02}" for year in YEARS for month in range(1, 13)
        ),
    }
    outputs = {}
    for name, variable in sorted(simulation.tax_benefit_system.variables.items()):
        for period in periods[variable.definition_period]:
            outputs[f"{name}/{period}"] = signature(
                simulation.calculate(name, period, unweighted=True)
            )

    traced = Microsimulation(dataset=synthetic_dataset(), trace=True)
    for year in YEARS:
        traced.calculate(TARGET, year)
    for year in YEARS:
        traced.calculate("unused_pension_annual_allowance", year, unweighted=True)
    trace = traced.tracer.get_flat_trace()
    for node in trace.values():
        del node["calculation_time"], node["formula_time"]
        node["value"] = signature(node["value"])
        node["parameters"] = {
            name: signature(value) for name, value in node["parameters"].items()
        }
    return {"weighted": weighted, "inputs": inputs, "outputs": outputs, "trace": trace}


def compare_section(actual, reference):
    """Check the recorded entries and identify the first difference."""
    if actual.keys() != reference.keys():
        changed_keys = sorted(actual.keys() ^ reference.keys())
        raise AssertionError(f"Different entries: {changed_keys[:10]}")
    for key, expected in reference.items():
        if actual[key] != expected:
            raise AssertionError(f"Different result for {key}")
    return len(reference)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("profile", "memory", "timings", "snapshot"))
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--reference", type=Path, help="Compare with a baseline snapshot"
    )
    parser.add_argument("--samples", type=int, default=5)
    args = parser.parse_args()
    if args.mode == "profile":
        if args.output is None:
            parser.error("profile requires --output")
        args.output.mkdir(parents=True, exist_ok=True)
        profile(args.output)
    elif args.mode == "memory":
        print(json.dumps(memory()))
    elif args.mode == "snapshot":
        if args.output is None and args.reference is None:
            parser.error("snapshot requires --output or --reference")
        result = snapshot()
        if args.reference is not None:
            reference = json.loads(args.reference.read_text())
            for section, entries in result.items():
                count = compare_section(entries, reference[section])
                print(f"{section}: {count} entries matched")
        if args.output is not None:
            args.output.write_text(json.dumps(result, sort_keys=True))
    else:
        time_sample()
        for _ in range(args.samples):
            print(json.dumps(time_sample()), flush=True)


if __name__ == "__main__":
    main()
