import numpy as np
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.tests.test_state_pension_computed_export import (
    EXPORTS,
    native_simulation,
    values,
)
from policyengine_uk.tests.test_state_pension_legal_split import abolish

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("part", ["additional_state_pension", "basic_state_pension"])
def test_abolished_component_after_a_reload(export, part):
    original = native_simulation(mixed=True)
    values(original, part)
    m = Microsimulation(dataset=export(original), reform=abolish(part))
    paid = [4407, 6610.5] if part.startswith("add") else [3913, 3789.5]
    overlap = [4407, 6610.5] if part.startswith("add") else [0, 0]
    np.testing.assert_allclose(values(m, "state_pension"), paid, atol=0.01)
    np.testing.assert_allclose(
        values(m, "overlapping_state_pension"), overlap, atol=0.01
    )
