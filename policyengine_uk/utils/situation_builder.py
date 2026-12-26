"""Align dated transactions before Core combines households into arrays."""

import numpy as np
from policyengine_core import periods
from policyengine_core.simulations.simulation_builder import SimulationBuilder


class SituationBuilder(SimulationBuilder):
    """Build a UK household situation with annual transaction inputs."""

    def __init__(self, simulation):
        super().__init__()
        self._checked = simulation
        self.annual_rows = {}

    def add_variable_value(
        self, entity, variable, instance_index, instance_id, period_str, value
    ):
        if value is not None and self._checked._entered_for_its_year(variable):
            entered = periods.period(period_str)
            period_str = self._checked.transaction_period(variable, entered)
            # Resolve precedence per person or household before Core fills
            # missing rows with the variable's default.
            rows = self.annual_rows.setdefault((variable.name, period_str), set())
            if entered == period_str:
                rows.add(instance_index)
            elif instance_index in rows:
                return
        super().add_variable_value(
            entity, variable, instance_index, instance_id, period_str, value
        )

    def expand_axes(self):
        # Let Core expand distinct axes before combining their periods.
        # Otherwise a June axis and an annual axis look like duplicates.
        dated = {}
        for group in self.axes:
            for axis in group:
                name = axis["name"]
                variable = self._checked.tax_benefit_system.get_variable(name)
                if variable is None or not self._checked._entered_for_its_year(
                    variable
                ):
                    continue
                entered = periods.period(axis.get("period") or self.default_period)
                target = self._checked.transaction_period(variable, entered)
                index = axis.get("index", 0)
                rows = self.annual_rows.setdefault((name, target), set())
                if entered == target:
                    rows.add(index)
                else:
                    dated.setdefault((name, entered, target), []).append(index)
        super().expand_axes()
        for (name, entered, target), indices in dated.items():
            buffer = self.input_buffer[name]
            values = buffer.pop(str(entered))
            stride = self.entity_counts[self.get_variable_entity(name).plural]
            annual = buffer.get(str(target))
            if annual is None:
                annual = np.zeros_like(values)
            elif len(annual) != len(values):
                annual = np.tile(annual, len(values) // stride)
            for index in indices:
                if index not in self.annual_rows[name, target]:
                    annual[index::stride] = values[index::stride]
            buffer[str(target)] = annual
        for (name, period), rows in self.annual_rows.items():
            entity = self.get_variable_entity(name).plural
            stride = self.entity_counts[entity]
            self.annual_rows[name, period] = {
                i for row in rows for i in range(row, self.get_count(entity), stride)
            }
