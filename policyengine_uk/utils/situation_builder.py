"""Keep core's input rows aligned when unlisted people get their own groups."""

import numpy as np
from policyengine_core.simulations.simulation_builder import SimulationBuilder


class SituationBuilder(SimulationBuilder):
    """Core records each entry and axis row and stores mixed periods."""

    def add_group_entity(self, persons_plural, persons_ids, entity, instances_json):
        super().add_group_entity(persons_plural, persons_ids, entity, instances_json)
        listed = len(instances_json)
        count = self.entity_counts[entity.plural]
        if not listed or count == listed:
            return
        # Core adds a group for each person the situation lists in none, and
        # would repeat the listed groups' inputs over them. Only the inputs of
        # a group listed without members are meant for the people left over.
        rows = np.arange(count)
        source = rows % listed
        members = np.bincount(self.memberships[entity.plural], minlength=count)
        copies = (rows < listed) | (members[source] == 0)
        for name, buffer in self.input_buffer.items():
            variable = self.get_variable_entity(name).get_variable(name)
            if variable.entity.key != entity.key:
                continue
            for when, values in buffer.items():
                array = variable.default_array(count)
                array[copies] = values[source[copies]]
                buffer[when] = array
                noted = self.input_rows.get(name, {})
                if when in noted:
                    _, given = noted[when]
                    noted[when] = (
                        array,
                        {int(row) for row in rows[copies] if source[row] in given},
                    )
