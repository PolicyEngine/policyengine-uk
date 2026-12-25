"""Throwaway: what an enum input reads as outside and inside a temporary branch."""
import numpy as np
from policyengine_uk import Simulation


def test_enum_in_branch():
    out = []
    for given in ({}, {"householder_relationship": {2026: "PARENT"}, "current_education": {2026: "TERTIARY"}}):
        sim = Simulation(
            situation={
                "people": {"a": {"age": {2026: 40}, **given}},
                "benunits": {"b": {"members": ["a"]}},
                "households": {"h": {"members": ["a"]}},
            }
        )
        names = ("householder_relationship", "current_education", "non_dependant_normally_resides_with", "pension_credit_non_dependant_exception")
        for first in (False, True):
            if first:
                for n in names:
                    sim.calculate(n, 2026)
            with sim.temporary_branch("x") as branch:
                for n in names:
                    entity = sim.tax_benefit_system.get_variable(n).entity.key
                    v = branch.populations[entity](n, "2026")
                    w = branch.populations[entity](n, "2026")
                    out.append((bool(given), first, n, type(v).__name__, type(w).__name__, v.dtype.str, v.tolist()))
        for n in names:
            v = sim.populations[sim.tax_benefit_system.get_variable(n).entity.key](n, "2026")
            out.append(("outside", n, type(v).__name__))
    raise AssertionError("\n".join(map(str, out)))
