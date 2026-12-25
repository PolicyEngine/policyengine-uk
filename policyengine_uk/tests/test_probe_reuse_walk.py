"""Throwaway: what a reused baseline shares, by the garbage collector's view. Not for the pull request."""

import gc
import types

import numpy as np
import pandas as pd
import pytest
from policyengine_core.entities import Entity, Role
from policyengine_core.enums import Enum
from policyengine_core.parameters import Parameter

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_prepared_baseline import (
    LOWER_ALLOWANCE,
    PERSONAL_ALLOWANCE,
    ScaledMicrosimulation,
    local_data,
    mutable_parts,
)
from policyengine_uk.tests.test_probe_reuse_names import NAMES, different
from policyengine_uk.utils import prepared_baseline as helper

FAMILIES = [(30_000, True), (18_000, True), (0, True), (125_000, False)]
STOP = (
    type, types.FunctionType, types.BuiltinFunctionType, types.ModuleType,
    types.CodeType, types.MappingProxyType, types.GetSetDescriptorType,
    types.MemberDescriptorType, types.WrapperDescriptorType, property,
    str, bytes, int, float, bool, type(None), np.dtype, np.generic, Enum,
    Entity, Role,
)


def reach(root):
    seen, pending, how = {}, [root], {}
    while pending:
        item = pending.pop()
        if isinstance(item, STOP) or id(item) in seen:
            continue
        seen[id(item)] = item
        for inner in gc.get_referents(item):
            if id(inner) not in seen and id(inner) not in how:
                how[id(inner)] = item
            pending.append(inner)
        if isinstance(item, np.ndarray) and item.base is not None:
            pending.append(item.base)
    return seen, how


def chain(how, key, limit=6):
    names = []
    while key in how and len(names) < limit:
        item = how[key]
        names.append(type(item).__name__)
        key = id(item)
    return " < ".join(names)


def shared(first, second):
    (a, how), (b, _) = reach(first), reach(second)
    out = {}
    for key in a.keys() & b.keys():
        item = a[key]
        if isinstance(item, (tuple, frozenset, slice, range)):
            continue
        out.setdefault(type(item).__name__, []).append(
            f"{repr(item)[:80]} IN {chain(how, key)}"
        )
    return {name: (len(items), items[:3]) for name, items in out.items()}, len(b)


def test_types(tmp_path):
    lines = [("pandas", pd.__version__)]
    path = local_data(tmp_path / "w.h5", families=FAMILIES, gains=True)
    prepared = Microsimulation.prepare_baseline(dataset=path)
    one = Microsimulation(
        dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    )
    source = prepared._simulation
    for level, first, second in (
        ("baseline", source, one.baseline),
        ("inner", source.baseline, one.baseline.baseline),
        ("consumer", source, one),
    ):
        found, size = shared(first, second)
        lines.append((level, size))
        for name, (count, items) in found.items():
            lines.append((f"{level} {name} {count}", ""))
            lines += [("   ", item[-250:]) for item in items]
    mine, theirs = one.baseline.dataset[2026].person, source.dataset[2026].person
    lines.append(("same objects", (mine.index is theirs.index, mine.columns is theirs.columns)))
    for name, change in (
        ("index name", lambda: setattr(mine.index, "name", "changed")),
        ("columns name", lambda: setattr(mine.columns, "name", "changed")),
        ("index values", lambda: mine.index.values.__setitem__(0, 99)),
        ("columns values", lambda: mine.columns.values.__setitem__(0, "changed")),
        ("index label", lambda: mine.rename(columns={"age": "changed"}, inplace=True)),
        ("drop a row", lambda: mine.drop(index=mine.index[0], inplace=True)),
        ("new column", lambda: mine.__setitem__("extra", 1.0)),
    ):
        try:
            change()
            result = "changed"
        except Exception as error:
            result = f"{type(error).__name__}: {error}"
        lines.append(
            (name, f"{result}; preparation {theirs.index.name} {theirs.columns.name} "
             f"{list(theirs.index[:2])} {list(theirs.columns[:3])} {theirs.shape}")
        )
    pytest.fail("\n".join(f"@> {name}: {value}" for name, value in lines))
