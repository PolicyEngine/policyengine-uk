import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_year_specific_inputs_uprating import (
    JSA_FACTS,
    JSA_WEEKS,
    _core_file,
    _observation,
    _with_person_facts,
)


def test_probe(tmp_path):
    out = []
    name = "unused_pension_annual_allowance"
    d = _observation(2025, name, 2_000.0)
    s = Simulation(dataset=_core_file(tmp_path / "a.h5", d, {(name, 2026): [7_000.0]}))
    out.append(("core allowance", [s.calculate(name, y).tolist() for y in (2025, 2026)]))
    d = _with_person_facts(_observation(2025, JSA_WEEKS, 26), JSA_FACTS)
    s = Simulation(dataset=d)
    out.append([s.calculate("jsa_contrib", y).item() for y in (2025, 2026)])
    e = UKSingleYearDataset.from_simulation(s, 2026)
    e.save(str(tmp_path / "e.h5"))
    s = Simulation(dataset=UKSingleYearDataset(str(tmp_path / "e.h5")))
    out.append(("export", s.calculate("jsa_contrib", 2026).item()))
    raise SystemError(str(out))
