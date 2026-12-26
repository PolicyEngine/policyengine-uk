"""Throwaway reader tools. Not for merging."""
import importlib.util
import sys
from contextlib import contextmanager
from pathlib import Path
import numpy as np
from policyengine_uk import Simulation

ELEMENT = "uc_carer_element_included_for_claimant"
LIMIT = "limit_carer_benefit_to_one_partner"
LCWRA = "uc_limited_capability_for_WRA"


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AWARD, ELEM = load("zz_main_award"), load("zz_main_element")


def main_lcwra(person, period, parameters):
    without = person("has_own_esa_award", period) & ~person("esa_includes_support_component", period)
    return person("is_disabled_for_benefits", period) & ~without


ELEM.LIMIT_HERE = getattr(AWARD, LIMIT)
SHARES = "carers_allowance_shares_of_year"


@contextmanager
def rules(sim, which):
    undo = []
    for LIMIT_ in (LIMIT, SHARES) if which == "main" else ():
        new = getattr(AWARD, LIMIT_)
        variables = sim.tax_benefit_system.variables
        spaces = [vars(m) for n, m in list(sys.modules.items()) if n.startswith("policyengine_uk.") and hasattr(m, LIMIT_)]
        for v in variables.values():
            spaces += [f.__globals__ for f in v.formulas.values() if LIMIT_ in getattr(f, "__globals__", {})]
        for s in spaces:
            if s[LIMIT_] is not new:
                undo.append((s, LIMIT_, s[LIMIT_]))
                s[LIMIT_] = new
        assert undo
    if which == "main":
        for name, formula in ((ELEMENT, getattr(ELEM, ELEMENT).formula), (LCWRA, main_lcwra)):
            formulas = sim.tax_benefit_system.variables[name].formulas
            key = list(formulas)[0]
            undo.append((formulas, key, formulas[key]))
            formulas[key] = formula
    try:
        yield
    finally:
        for s, k, old in undo:
            s[k] = old
