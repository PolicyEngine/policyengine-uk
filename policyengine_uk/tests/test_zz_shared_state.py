"""Throwaway look at what a reused baseline shares and how it differs from a fresh one."""

import numpy as np
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.tests.test_prepared_baseline import LOWER_ALLOWANCE, local_data

PLAIN = (int, float, str, bool, tuple, frozenset, type, type(None), type(len))


def test_look(tmp_path):
    path = local_data(tmp_path / "look.h5", gains=True, weights=[100.0, 2_000.0])
    options = {"dataset": path, "scenario": LOWER_ALLOWANCE}
    fresh = Microsimulation(**options).baseline
    prepared = Microsimulation.prepare_baseline(dataset=path)
    one, two = (
        Microsimulation(**options, prepared_baseline=prepared).baseline
        for _ in range(2)
    )
    source = prepared._simulation
    lines = []
    for label, a, b in (
        ("sibling", one, two),
        ("source", one, source),
        ("inner", one.baseline, source.baseline),
        ("system", one.tax_benefit_system, source.tax_benefit_system),
        ("person", one.person, source.person),
        ("holder", one.person.get_holder("age"), source.person.get_holder("age")),
    ):
        for name, value in vars(a).items():
            if value is vars(b).get(name) and not isinstance(value, PLAIN):
                lines.append(f"shared {label}.{name}: {type(value).__name__}")
    left, right = vars(fresh), vars(one)
    lines.append(f"only fresh {sorted(left.keys() - right.keys())}")
    lines.append(f"only reused {sorted(right.keys() - left.keys())}")
    for name in sorted(left.keys() & right.keys()):
        if isinstance(left[name], (int, str, bool, tuple, type(None), dict, set, list)):
            if repr(left[name]) != repr(right[name]):
                lines.append(f"differs {name}: {left[name]!r:.150} / {right[name]!r:.150}")
    pytest.fail("LOOK " + " | ".join(lines))
