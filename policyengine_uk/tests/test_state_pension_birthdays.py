"""Birthday placements beyond the last projected dataset year."""

import numpy as np
import pytest

from policyengine_uk.tests.test_state_pension_components import (
    calculate,
    projected_simulation,
)
from policyengine_uk.tests.test_state_pension_legal_split import (
    parts,
    pensioner,
    split_for_records,
)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("supplied", [True, False], ids=["pair", "no-pair"])
def test_subsample_birthday_after_projection(supplied):
    # At a fixed age of 82 in 2033, eight months puts the first man's
    # 65th birthday in February 2016. A one-person draw puts it on
    # 6 April 2016, the first day of the new State Pension.
    people = [pensioner(82, 160), pensioner(82, 180)]
    people[0]["months"] = 8
    inputs = split_for_records(people, ["BASIC", "BASIC"]) if supplied else {}
    sim = projected_simulation(people, person_inputs=inputs)
    birthday = "months_since_last_birthday"
    year = 2033
    assert calculate(sim, birthday, 2032)[0] == 8
    full = parts(sim, year)[:, 0]
    assert calculate(sim, "state_pension_type", year)[0] == "BASIC"
    months = calculate(sim, birthday, year)[0]
    sim.subsample(n=1, seed=0)
    assert calculate(sim, "person_id", year).tolist() == [0]
    if supplied:
        assert calculate(sim, "state_pension_type", year).tolist() == ["BASIC"]
        assert calculate(sim, birthday, year)[0] == months == 8
        np.testing.assert_array_equal(parts(sim, year)[:, 0], full)
    else:
        assert months == 9
        assert calculate(sim, birthday, year)[0] == 6
        assert calculate(sim, "state_pension_type", year).tolist() == ["NEW"]
