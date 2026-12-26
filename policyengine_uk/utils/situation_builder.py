"""Check transaction periods before Core combines households into arrays."""

from policyengine_core.simulations.simulation_builder import SimulationBuilder


class SituationBuilder(SimulationBuilder):
    """Build a UK household situation with annual transaction inputs."""

    def __init__(self, simulation):
        super().__init__()
        self._checked = simulation

    def add_variable_value(
        self, entity, variable, instance_index, instance_id, period_str, value
    ):
        if value is not None and self._checked.ignore_dated_transaction(
            variable, period_str
        ):
            return
        super().add_variable_value(
            entity, variable, instance_index, instance_id, period_str, value
        )

    def expand_axes(self):
        # Keep the axis dimensions even if the date supplies no annual value.
        ignored = set()
        for group in self.axes:
            for axis in group:
                name = axis["name"]
                variable = self._checked.tax_benefit_system.get_variable(name)
                entered = axis.get("period") or self.default_period
                if variable is not None and self._checked.ignore_dated_transaction(
                    variable, entered
                ):
                    ignored.add(self._axis_target(axis)[:2])
        super().expand_axes()
        for name, period in ignored:
            self.input_buffer[name].pop(period, None)
