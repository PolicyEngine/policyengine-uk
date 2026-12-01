from policyengine_core.errors import SituationParsingError
from policyengine_core.periods import ETERNITY, YEAR, period, unit_weight
from policyengine_core.simulations.helpers import transform_to_strict_syntax
from policyengine_core.simulations.simulation_builder import SimulationBuilder


class UKSituationBuilder(SimulationBuilder):
    def explicit_singular_entities(self, tax_benefit_system, input_dict):
        situation = input_dict.copy()
        for singular, entity in tax_benefit_system.entities_by_singular().items():
            if singular not in input_dict:
                continue
            plural = entity.plural
            if plural in input_dict:
                raise SituationParsingError(
                    [plural],
                    f"Supply either '{singular}' or '{plural}' for this entity.",
                )
            situation[plural] = {singular: situation.pop(singular)}
        return situation

    def add_group_entity(self, persons_plural, persons_ids, entity, instances_json):
        if isinstance(instances_json, dict):
            instances_json = self._complete_groups(persons_ids, entity, instances_json)
        super().add_group_entity(persons_plural, persons_ids, entity, instances_json)

    @staticmethod
    def _complete_groups(persons_ids, entity, groups):
        """Add singleton groups before Core sizes its input arrays."""
        allocated = set()
        for group in groups.values():
            if isinstance(group, dict):
                for role in entity.roles:
                    members = transform_to_strict_syntax(
                        group.get(role.plural or role.key, [])
                    )
                    if isinstance(members, list):
                        allocated.update(
                            member for member in members if isinstance(member, str)
                        )

        unlisted = [
            person_id for person_id in persons_ids if person_id not in allocated
        ]
        if not unlisted:
            return groups

        groups = groups.copy()
        reserved = set(map(str, groups)) | set(unlisted)
        role = entity.roles[0]
        for person_id in unlisted:
            group_id = person_id
            if group_id in groups:
                suffix = 1
                while f"{person_id}_{suffix}" in reserved:
                    suffix += 1
                group_id = f"{person_id}_{suffix}"
                reserved.add(group_id)
            groups[group_id] = {role.plural or role.key: [person_id]}
        return groups

    def build_from_variables(self, tax_benefit_system, input_dict, simulation=None):
        for name, values in input_dict.items():
            variable = tax_benefit_system.get_variable(name)
            if variable is not None and isinstance(values, dict):
                for key in values:
                    self._check_input_period(variable, key, [name, key])
        return super().build_from_variables(tax_benefit_system, input_dict, simulation)

    def expand_axes(self):
        for dimension_index, parallel_axes in enumerate(self.axes):
            for axis_index, axis in enumerate(parallel_axes):
                axis_period = axis.get("period", self.default_period)
                if axis_period is None:
                    continue
                name = axis["name"]
                variable = self.get_variable_entity(name).get_variable(name)
                self._check_input_period(
                    variable,
                    axis_period,
                    ["axes", dimension_index, axis_index, "period"],
                )

        super().expand_axes()

        for entity, expanded_ids in self.axes_entity_ids.items():
            if len(set(expanded_ids)) == len(expanded_ids):
                continue
            # Keep Core's labels unless adjoining the cell number creates duplicates.
            original_ids = self.entity_ids[entity]
            cell_count = len(expanded_ids) // len(original_ids)
            self.axes_entity_ids[entity] = [
                f"{entity_id}:{cell}"
                for cell in range(cell_count)
                for entity_id in original_ids
            ]

    def add_variable_value(
        self, entity, variable, instance_index, instance_id, period_str, value
    ):
        if value is not None:
            self._check_input_period(
                variable,
                period_str,
                [entity.plural, instance_id, variable.name, period_str],
            )
        super().add_variable_value(
            entity, variable, instance_index, instance_id, period_str, value
        )

    @staticmethod
    def _check_input_period(variable, key, path):
        try:
            supplied_period = period(key)
        except ValueError:
            # Core reports malformed period keys.
            return

        definition = variable.definition_period
        if supplied_period.unit == ETERNITY and definition != ETERNITY:
            raise SituationParsingError(
                path,
                f"'{variable.name}' is defined for {definition}s. Use a {definition} instead of ETERNITY.",
            )
        if definition != ETERNITY and unit_weight(supplied_period.unit) < unit_weight(
            definition
        ):
            example = (
                supplied_period.this_year
                if definition == YEAR
                else supplied_period.first_month
            )
            raise SituationParsingError(
                path,
                f"'{variable.name}' is defined for {definition}s. Use a {definition}, such as {example}.",
            )
