"""Throwaway check, not for merging: a subclass whose only slot is a parameter."""

from policyengine_uk import Simulation
from policyengine_uk.tests.test_prepared_baseline import (
    LOWER_ALLOWANCE,
    PERSONAL_ALLOWANCE,
    local_data,
    values,
)


class OneSlot(Simulation):
    __slots__ = ("allowance",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.allowance = self.tax_benefit_system.parameters.get_child(PERSONAL_ALLOWANCE)


def test_one_slot(tmp_path):
    path = local_data(tmp_path / "slot.h5", families=[(30_000, False)])
    prepared = OneSlot.prepare_baseline(dataset=path)
    found = []
    for token in (None, prepared):
        world = OneSlot(dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=token).baseline
        world.allowance.update(period="year:2026:1", value=10_000)
        world.tax_benefit_system.reset_parameter_caches()
        world.drop_computed_arrays()
        found.append(float(values(world, "income_tax", 2026)[0]))
    assert found == [4_000, 4_000]
