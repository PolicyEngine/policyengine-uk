"""Build a situation so that each household's inputs are stored on their own.

policyengine-core keeps an input as one array for the whole population, and
its builder stores what every household gave together. So the form one
household writes an input in can change what is stored for another:

- Core spreads an amount given for a year over the months of a monthly
  variable, around the months already given. A single month given to one
  household leaves another household's year without its share for that month,
  and a yes or no given for the year stops at that month.
- Core looks an array up under the text a period was written in, but keeps it
  under the period's own text. A second spelling of a year, such as
  ``month:2026-01:12``, then replaces the values given before it.
- Someone listed in no household or family gets one of their own, and core
  repeats the inputs of a listed one in it.

``SituationBuilder`` stores for each household what core would store if the
household were simulated alone. It also notes, for each stored array, the rows
of the households that were given nothing for it. Core leaves the variable's
default there, and ``utils.unrelated_inputs`` works those rows out instead.
"""

import numpy as np
from policyengine_core.holders import Holder
from policyengine_core.periods import key_period_size, period as period_
from policyengine_core.simulations.simulation_builder import SimulationBuilder

HOUSEHOLDS = "households"


class _Rows:
    """What a holder needs of a population, without a simulation, so that
    nothing stored through it counts as an input of one."""

    simulation = None

    def __init__(self, count: int):
        self.count = count


class SituationBuilder(SimulationBuilder):
    """Core's builder, storing each household's inputs as if it were alone."""

    def __init__(self):
        super().__init__()
        # For each variable, the periods each row was given a value for, in
        # the order they were given.
        self.given = {}
        # For each variable, the rows of the households given nothing for each
        # period core stores (see utils.unrelated_inputs).
        self.unrelated_omissions = {}

    def add_variable_value(
        self, entity, variable, instance_index, instance_id, period_str, value
    ):
        when = str(period_(period_str))
        if str(period_str) == when:
            when = period_str
        super().add_variable_value(
            entity, variable, instance_index, instance_id, when, value
        )
        if value is not None:
            self._note_given(variable.name, instance_index, when)

    def _note_given(self, name, row, when):
        self.given.setdefault(name, {}).setdefault(row, {})[str(when)] = None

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
            given = self.given.get(name, {})
            for row in np.flatnonzero(copies[listed:]) + listed:
                if source[row] in given:
                    given[int(row)] = dict(given[source[row]])

    def expand_axes(self):
        super().expand_axes()
        for parallel_axes in self.axes:
            for axis in parallel_axes:
                name, when, row = self._axis_target(axis)
                self._note_given(name, row, when)

    def finalize_variables_init(self, population):
        if self.entity_counts.get(HOUSEHOLDS, 0) > 1:
            self._store_households_apart(population)
        super().finalize_variables_init(population)

    def household_of_rows(self, entity) -> np.ndarray:
        """The household of each row the situation describes, before any axis
        repeats it; -1 for a group without members."""
        people = np.asarray(self.memberships[HOUSEHOLDS], dtype=int)
        if entity.is_person:
            return people
        count = self.entity_counts[entity.plural]
        if entity.plural == HOUSEHOLDS:
            return np.arange(count)
        households = np.full(count, -1)
        households[np.asarray(self.memberships[entity.plural], dtype=int)] = people
        return households

    def _store_households_apart(self, population):
        entity = population.entity
        households = self.household_of_rows(entity)
        real = households >= 0
        # A group without members is in no household, so it stands by itself.
        homes = np.where(
            real, households, self.entity_counts[HOUSEHOLDS] + np.arange(len(real))
        )
        everyone = set(homes[real].tolist())
        count = self.get_count(entity.plural)
        cells = count // len(homes)
        for name, buffer in list(self.input_buffer.items()):
            if self.get_variable_entity(name).key != entity.key:
                continue
            variable = population.get_holder(name).variable
            if variable.is_neutralized:
                continue
            # The periods each household gave the variable for.
            forms = {}
            given = self.given.get(name, {})
            for row in sorted(given):
                forms.setdefault(int(homes[row]), {}).update(given[row])
            forms = {home: tuple(form) for home, form in forms.items()}
            kinds = list(dict.fromkeys(forms.values()))
            if len(kinds) == 1 and everyone <= forms.keys():
                # The usual case: every household gave the same periods.
                continue
            stored = {}
            for kind in kinds:
                same = [home for home, form in forms.items() if form == kind]
                rows = np.tile(np.isin(homes, same), cells)
                amounts = {
                    when: np.tile(buffer[when], count // len(buffer[when]))[rows]
                    for when in kind
                }
                for when, values in _stored_alone(variable, amounts).items():
                    if when not in stored:
                        stored[when] = (
                            variable.default_array(count),
                            np.zeros(count, dtype=bool),
                        )
                    array, has = stored[when]
                    array[rows] = values
                    has[rows] = True
            if len(kinds) > 1:
                self.input_buffer[name] = {
                    str(when): array for when, (array, _) in stored.items()
                }
            in_household = np.tile(real, cells)
            omissions = {when: in_household & ~has for when, (_, has) in stored.items()}
            self.unrelated_omissions[name] = {
                when: rows for when, rows in omissions.items() if rows.any()
            }


def _stored_alone(variable, amounts) -> dict:
    """What core stores for people or groups simulated alone who give
    ``variable`` the ``amounts`` for each period."""
    count = len(next(iter(amounts.values())))
    holder = Holder(variable, _Rows(count))
    # As core's finalize_variables_init: the shortest periods first, and
    # nothing after the variable's end.
    for when in sorted(map(period_, amounts), key=key_period_size):
        if variable.end is None or when.start.date <= variable.end:
            holder.set_input(when, amounts[str(when)])
    return {when: holder.get_array(when) for when in holder.get_known_periods()}
