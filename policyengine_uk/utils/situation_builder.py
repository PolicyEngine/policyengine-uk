"""Core's situation builder, with a check of each period as it was written."""

from policyengine_core import periods
from policyengine_core.simulations.simulation_builder import SimulationBuilder


class SituationBuilder(SimulationBuilder):
    """Builds ``simulation`` from a situation.

    Core files each entry under its period's text, which leaves out the day of
    the month: the year from 15 January 2026 becomes 2026. So the simulation's
    ``check_purchase_start`` sees the start here, before the day is lost.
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
