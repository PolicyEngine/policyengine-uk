"""Expose dated LHA parameters to the policy YAML runner."""

from functools import cache

import numpy as np
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform

from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.utils.lha import LHA_DIRECTORY


class lha_parameter_path(Variable):
    value_type = str
    entity = Person
    definition_period = YEAR
    label = "LHA parameter path"


class lha_parameter_date(Variable):
    value_type = str
    entity = Person
    definition_period = YEAR
    label = "LHA parameter date"


@cache
def _dated_lha_parameters():
    return ParameterNode("LHA", directory_path=LHA_DIRECTORY)


def _observations(person, period):
    for path, date in zip(
        person("lha_parameter_path", period),
        person("lha_parameter_date", period),
    ):
        yield _dated_lha_parameters().get_child(path), date


class lha_parameter_value(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Dated LHA parameter value"

    def formula(person, period):
        values = (leaf(date) for leaf, date in _observations(person, period))
        # A negative sentinel lets YAML distinguish an unset amount from zero.
        return np.array([-1 if value is None else value for value in values])


class lha_parameter_has_dated_value(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "LHA parameter has a value dated on this day"

    def formula(person, period):
        return np.array(
            [
                any(value.instant_str == date for value in leaf.values_list)
                for leaf, date in _observations(person, period)
            ]
        )


class read_lha_parameters(Reform):
    def apply(self):
        self.add_variable(lha_parameter_path)
        self.add_variable(lha_parameter_date)
        self.add_variable(lha_parameter_value)
        self.add_variable(lha_parameter_has_dated_value)
