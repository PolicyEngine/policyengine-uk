"""Core's situation builder, with a check of each period as it was written."""

from policyengine_core import periods
from policyengine_core.simulations.simulation_builder import SimulationBuilder


class SituationBuilder(SimulationBuilder):
    """Builds ``simulation`` from a situation.

    Check the original period before Core validates or normalises it, so
    even a mid-month start gets the model year to use from
    ``check_purchase_start``.
    """

    def __init__(self, simulation):
        super().__init__()
        self._checked = simulation

    def _check_start(self, variable, period):
        self._checked.check_purchase_start(variable, periods.period(period).start)

    def add_variable_value(
        self, entity, variable, instance_index, instance_id, period_str, value
    ):
        # An entry of None is no entry.
        if value is not None:
            self._check_start(variable, period_str)
        super().add_variable_value(
            entity, variable, instance_index, instance_id, period_str, value
        )

    def _axis_target(self, axis):
        if axis.get("period") is not None:
            system = self._checked.tax_benefit_system
            self._check_start(system.get_variable(axis["name"]), axis["period"])
        return super()._axis_target(axis)
