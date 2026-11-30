from policyengine_core.errors import SituationParsingError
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
