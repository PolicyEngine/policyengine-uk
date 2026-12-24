import warnings

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.tests import test_income_tax_loss_carry_forward as t


def test_look():
    warnings.simplefilter("ignore")
    counts = {"kept": 0, "kept_many": 0, "kept_axis": 0, "refused": 0}
    inner = t.test_people_in_one_simulation_keep_their_own_ledgers.hypothesis.inner_test

    real = t.Simulation
    state = {}

    def build(situation):
        state["s"] = situation
        try:
            sim = real(situation=situation)
        except ValueError:
            counts["refused"] += 1
            raise
        counts["kept"] += 1
        counts["kept_many"] += len(situation["people"]) > 1
        counts["kept_axis"] += "axes" in situation
        return sim

    wrapped = t.settings(max_examples=60, deadline=None, derandomize=True)(
        t.given(
            **t.test_people_in_one_simulation_keep_their_own_ledgers.hypothesis._given_kwargs
        )(inner)
    )
    t.Simulation = build
    try:
        wrapped()
    finally:
        t.Simulation = real

    A = {
        "age": {2024: 40},
        "employment_income": {2024: 0},
        "self_employment_income": {2024: 0, 2025: 20_000},
        "trading_allowance_deduction": {2024: 0},
    }
    out = [str(counts)]
    for given in (None, 7000):
        ann = dict(A)
        if given is not None:
            ann["ni_class_4_losses_brought_forward"] = {2025: given}
        s = Simulation(
            situation=t.household_of(
                {"ann": ann, "bob": {**A, "trading_loss": {2024: 10_000}}}
            )
        )
        out.append(
            str(
                [
                    (v, np.asarray(s.calculate(v, 2025)).tolist())
                    for v in (
                        "ni_class_4_losses_brought_forward",
                        "ni_class_4_profits",
                        "ni_class_4",
                    )
                ]
            )
        )
    raise AssertionError("\n" + "\n".join(out))
