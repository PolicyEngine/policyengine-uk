"""Throwaway: made-up homes, prints a table. Not for merging."""

import os

import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating, extend_single_year_dataset

M, P = "statutory_maternity_pay", "statutory_paternity_pay"
F = {M + "_average_weekly_earnings": 500.0, M + "_continuous_employment": True}
WK = {M + "_earnings_related_weeks": 6.0, M + "_later_weeks": 10.0}


def frame(year, **cols):
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": [1], "person_benunit_id": [1], "person_household_id": [1], "age": 30, **cols}),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame({"household_id": [1], "household_weight": 1.0, "region": "LONDON",
                                "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
        fiscal_year=year)


def test_table(tmp_path):
    out = []

    def got(sim, years, v=M + "_received"):
        return [round(float(np.asarray(sim.calculate(v, y))[0]), 2) for y in years]

    def do(tag, fn):
        try:
            out.append(f"{tag}: {fn()}")
        except Exception as ex:
            out.append(f"{tag}: ERR {ex!r}"[:380])

    def save(ds, n):
        ds.save(str(tmp_path / n)); return type(ds)(str(tmp_path / n))

    base = lambda **k: Simulation(dataset=frame(2025, **{**F, **WK, **k}))
    Y = (2025, 2026, 2027)
    do("a facts 2025", lambda: got(base(), Y))
    for y in Y:
        do(f"b export {y}: before, reloaded, from file", lambda: [got(base(), [y]), got(Simulation(dataset=UKSingleYearDataset.from_simulation(base(), y)), [y]),
           got(Simulation(dataset=save(UKSingleYearDataset.from_simulation(base(), y), f"s{y}.h5")), [y])])
    do("c frame trip", lambda: got(Simulation(dataset=base().to_input_dataframe()), Y))
    do("d extended saved", lambda: got(Simulation(dataset=save(extend_single_year_dataset(frame(2025, **F, **WK), parameters, end_year=2028), "e.h5")), Y))
    do("e saved columns 2025, 2026", lambda: [[c for c in save(extend_single_year_dataset(frame(2025, **F, **WK), parameters, end_year=2027), "f.h5")[y].person.columns if "statutory" in c] for y in (2025, 2026)])

    def later(amount):
        ds = extend_single_year_dataset(frame(2025, **{M: amount}), parameters, end_year=2027)
        for k, v in {**F, **WK}.items():
            ds[2026].person[k] = v
        return got(Simulation(dataset=ds), Y)
    do("f projected dataset: no 2025 amount, facts 2026", lambda: later(0.0))
    do("g projected dataset: 5000 for 2025, facts 2026", lambda: later(5000.0))

    def set_later():
        s = Simulation(dataset=frame(2025, **{M: 5000.0}))
        for k, v in {**F, **WK}.items():
            s.set_input(k, 2026, np.array([v]))
        return got(s, Y)
    do("h same with set_input", set_later)

    def two(reset):
        ds = UKMultiYearDataset(datasets=[frame(2025, **F, **WK), frame(2026, **F, **{M + "_later_weeks": 23.0})])
        if reset:
            ds.reset_uprating(); ds = apply_uprating(ds, parameters)
        return got(Simulation(dataset=ds), (2025, 2026))
    do("i two years direct / reset", lambda: [two(False), two(True)])

    def core():
        import h5py
        from policyengine_uk.system import system
        p = str(tmp_path / "c.h5")
        with h5py.File(p, "w") as f:
            for n, x in frame(2025, **F, **WK).load().items():
                if x.dtype.kind in "OU":
                    x = system.variables[n].possible_values.encode(np.asarray(x))
                f.create_dataset(f"{n}/2025", data=x)
            f.create_dataset(M + "_later_weeks/2026", data=[23.0])
        return got(Simulation(dataset=p), Y)
    do("j core file, 23 weeks in 2026", core)
    do("k clone, branch", lambda: [got(base().clone(), Y), got(base().get_branch("x"), Y)])
    sit = lambda y, **k: Simulation(situation={"people": {"a": {"age": {y: 30}, "employment_income": {y: 20000}, **{n: {y: v} for n, v in k.items()}}}})
    for y in (2012, 2013, 2014):
        do(f"l {y} no facts, net income", lambda: got(sit(y), [y], "household_net_income"))
    do("m 2027 full", lambda: got(sit(2027, **F, **{M + "_earnings_related_weeks": 6, M + "_later_weeks": 33}), [2027]))
    for y in (2027, 2028, 2030):
        g = parameters(f"{y}-04-30").gov.hmrc
        do(f"n rates {y}", lambda: (g.statutory_maternity_pay.flat_rate, g.statutory_paternity_pay.flat_rate, g.national_insurance.class_1.thresholds.lower_earnings_limit, parameters(f"{y}-04-30").gov.dwp.tax_credits.means_test.statutory_parental_pay.weekly_rate))
    do("o negative amount entered", lambda: got(sit(2026, **{M: -100.0}), [2026]))
    do("p marginal rate with facts", lambda: got(sit(2026, **F, **WK), [2026], "marginal_tax_rate"))
    do("q marginal rate typed", lambda: got(sit(2026, **{M: 2700 + 1943.2}), [2026], "marginal_tax_rate"))
    pytest.fail("\n".join(out))
