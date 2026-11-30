from functools import lru_cache

from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk.entities import Person
from policyengine_uk.tax_benefit_system import statutory_parameters

ABSENT = -1


class esa_parameter_path(Variable):
    label = "ESA parameter path"
    value_type = str
    entity = Person
    definition_period = "year"


class esa_parameter_date(Variable):
    label = "ESA parameter date"
    value_type = str
    entity = Person
    definition_period = "year"


class esa_parameter_minimum(Variable):
    label = "ESA parameter minimum"
    value_type = float
    entity = Person
    definition_period = "year"


@lru_cache(maxsize=1)
def stated_parameters():
    """Read the stated dates before the system annualises them."""
    return statutory_parameters()


class esa_parameter_value(Variable):
    label = "ESA parameter value"
    value_type = float
    entity = Person
    definition_period = "year"

    def formula(person, period):
        system = person.simulation.tax_benefit_system
        paths = person("esa_parameter_path", period)
        dates = person("esa_parameter_date", period)
        values = []
        for path, date in zip(paths, dates):
            tree = stated_parameters() if date else system.parameters
            leaf = tree.get_child(f"gov.dwp.ESA.{path}")
            value = leaf(date or period.start)
            values.append(ABSENT if value is None else value)
        return values


class esa_parameter_meets_minimum(Variable):
    label = "ESA parameter meets minimum"
    value_type = bool
    entity = Person
    definition_period = "year"

    def formula(person, period):
        return person("esa_parameter_value", period) >= person(
            "esa_parameter_minimum", period
        )


class ReadESAParameters(Reform):
    """Expose ESA parameter leaves to the policy tests."""

    def apply(self):
        self.add_variables(
            esa_parameter_path,
            esa_parameter_date,
            esa_parameter_minimum,
            esa_parameter_value,
            esa_parameter_meets_minimum,
        )
