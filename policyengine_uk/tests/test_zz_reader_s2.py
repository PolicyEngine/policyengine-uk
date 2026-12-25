"""Throwaway table. Not for merging."""
from pathlib import Path

import pytest
import yaml

from policyengine_uk import Simulation
from policyengine_uk.system import system


def test_missing():
    j = yaml.safe_load((Path(__file__).parent / "zz_list_as_in_pr.yaml").read_text())
    listed = {n for g in [j["stops"], *j["carries"].values(), *j["known_faults"].values()] for n in g}
    plain = {n for n, v in system.variables.items() if v.is_input_variable()}
    s = Simulation(
        situation={
            "people": {"a": {"age": {2026: 70}, "unclaimed_state_pension": {2026: 5_000}, "disability_benefit_first_awarded_during_hospital_stay": {2026: True}}},
            "households": {"h": {"members": ["a"], "region": {2026: "LONDON"}}},
        }
    )
    rows = [
        (y, *[float(s.calculate(n, y)[0]) for n in ("unclaimed_state_pension", "pension_credit_unclaimed_state_pension_income", "disability_benefit_first_awarded_during_hospital_stay")])
        for y in range(2026, 2030)
    ]
    pytest.fail(f"JOINED plain {len(plain)} missing {sorted(plain - listed)} gone {sorted(listed - plain)}\n{rows}")
