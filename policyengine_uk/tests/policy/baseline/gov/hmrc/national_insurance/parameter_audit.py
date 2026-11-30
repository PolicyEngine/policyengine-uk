"""Read dated National Insurance parameters in synthetic policy tests."""

from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.reforms import Reform

from policyengine_uk.model_api import Person, Variable, YEAR


class ni_audit_parameter(Variable):
    value_type = str
    entity = Person
    definition_period = YEAR
    label = "National Insurance parameter path to check"


class ni_audit_date(Variable):
    value_type = str
    entity = Person
    definition_period = YEAR
    label = "Date to check the National Insurance parameter"


class ni_audit_value(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Dated National Insurance parameter value"

    def formula(person, period):
        paths = person("ni_audit_parameter", period)
        dates = person("ni_audit_date", period)
        baseline = person.simulation.tax_benefit_system.parameters.baseline
        return [
            get_parameter(baseline, f"gov.hmrc.national_insurance.{path}")(date)
            for path, date in zip(paths, dates)
        ]


class read_ni_audit_parameter(Reform):
    def apply(self):
        self.add_variable(ni_audit_parameter)
        self.add_variable(ni_audit_date)
        self.add_variable(ni_audit_value)
