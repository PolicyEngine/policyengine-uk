"""Throwaway reader's test: made-up homes and parameter tree walks."""
import copy
import hashlib
import json
import math
import operator
import pickle
from operator import attrgetter

import numpy as np
import pytest
from policyengine_core.model_api import YEAR, Reform, Variable, max_, min_
from policyengine_core.parameters import ParameterNode, ParameterNodeAtInstant

from policyengine_uk import CountryTaxBenefitSystem, Scenario, Simulation
from policyengine_uk.entities import Person
from policyengine_uk.system import system
from policyengine_uk.utils.parameters import REMOVED_PARAMETERS

MALE = "gov.dwp.state_pension.age.male"
PATHS = [p for p in REMOVED_PARAMETERS if p != MALE]


def show(lines):
    pytest.fail("\n".join([""] + lines), pytrace=False)


def h(x):
    return hashlib.sha256(repr(x).encode()).hexdigest()[:10]


def attempt(f):
    try:
        v = f()
        return f"ok:{type(v).__name__}"
    except Exception as e:
        return ("DIR" if "has been removed" in str(e) else "bare") + ":" + type(e).__name__


def w_isinstance(n, p=""):
    if isinstance(n, ParameterNodeAtInstant):
        for k in n:
            yield from w_isinstance(n[k], f"{p}.{k}")
    else:
        yield p, n


def w_children(n, p=""):
    if hasattr(n, "_children"):
        for k, c in n._children.items():
            yield from w_children(c, f"{p}.{k}")
    else:
        yield p, n


def w_getattr(n, p=""):
    if hasattr(n, "_children"):
        for k in list(n):
            yield from w_getattr(getattr(n, k), f"{p}.{k}")
    else:
        yield p, n


def w_iter_first(n, p=""):
    """A walker that asks whether the value can be iterated."""
    try:
        ks = list(iter(n)) if not isinstance(n, (str, list, np.ndarray)) else None
    except TypeError:
        ks = None
    if ks is None:
        yield p, n
    else:
        for k in ks:
            yield from w_iter_first(n[k] if hasattr(n, "__getitem__") else k, f"{p}.{k}")


def w_dict(n):
    return {k: w_dict(n[k]) if isinstance(n[k], ParameterNodeAtInstant) else str(n[k]) for k in n}


def w_truth(n, p=""):
    """A walker that skips empty nodes with `if not node`."""
    if isinstance(n, ParameterNodeAtInstant):
        if not n:
            return
        for k in n:
            yield from w_truth(n[k], f"{p}.{k}")
    else:
        yield p, n


WHAT = [None]
WAYS = {"x * 52": lambda v: v * 52, "x[0]": lambda v: v[0] * 1.0, "x > 1": lambda v: v > 1, "float(x)": float, "~x": lambda v: ~v}


def test_traced():
    class zz_reader(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "reader"

        def formula(person, period, parameters):
            return person("age", period) * 0 + WHAT[0](parameters(period))

    class add_zz(Reform):
        def apply(self):
            self.add_variable(zz_reader)

    lines = []
    sit = dict(people={"a": {"age": {2025: 40}}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"]}})
    for trace in (False, True):
        for path, way in [("gov.dwp.carer_premium.couple", w) for w in WAYS] + [("gov.dwp.carer_premium.single", "x * 52")]:
            WHAT[0] = lambda p, path=path, way=way: WAYS[way](attrgetter(path)(p))
            try:
                s = Simulation(situation=copy.deepcopy(sit), reform=add_zz, trace=trace)
                r = attempt(lambda: s.calculate("zz_reader", 2025))
                try:
                    s = Simulation(situation=copy.deepcopy(sit), reform=add_zz, trace=trace)
                    s.calculate("zz_reader", 2025)
                    m = "no error"
                except Exception as e:
                    m = str(e)[:130]
            except Exception as e:
                r, m = "build", str(e)[:130]
            lines.append(f"trace={trace} {path} {way}: {r} | {m}")
    # A traced simulation of an ordinary home, and its log.
    s = Simulation(situation=copy.deepcopy(sit), trace=True)
    lines.append(f"traced net income {s.calculate('household_net_income', 2025)[0]:.2f} log lines {len(s.tracer.computation_log.lines())}")
    show(lines)


