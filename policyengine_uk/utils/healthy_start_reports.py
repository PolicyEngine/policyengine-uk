import numpy as np

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.holders import Holder
from policyengine_core.populations import Population
from policyengine_core.simulations.simulation import _latest_input_key
from policyengine_core.variables import Variable

from policyengine_uk.utils.data_source import built_from_data

VOUCHERS = "healthy_start_vouchers"
REPORT = "healthy_start_vouchers_reported"
OMITTED = -np.inf


class HealthyStartVoucherVariable(Variable):
    def default_array(self, array_size):
        # The situation builder uses this buffer for omitted people.
        return np.full(array_size, OMITTED, dtype=self.dtype)


class HealthyStartVoucherHolder(Holder):
    def default_array(self):
        # The model still defaults to a zero award.
        return np.full(
            self.population.count,
            self.variable.default_value,
            dtype=self.variable.dtype,
        )

    def set_input(self, period, array, branch_name="default"):
        if (
            not self.variable.is_neutralized
            and not built_from_data(self.simulation)
            and np.any(np.asarray(array) == OMITTED)
        ):
            self.population.get_holder(REPORT).set_input(period, array, branch_name)
        else:
            super().set_input(period, array, branch_name)


class HealthyStartPersonPopulation(Population):
    def get_holder(self, variable_name):
        if variable_name == VOUCHERS and variable_name not in self._holders:
            variable = self.entity.get_variable(variable_name)
            if variable is not None:
                self._holders[variable_name] = HealthyStartVoucherHolder(variable, self)
        return super().get_holder(variable_name)


def voucher_reports(person, period):
    """Read the latest actual report for each person through the requested year."""
    simulation = person.simulation
    branch = simulation.branch_name
    carry = simulation.tax_benefit_system.auto_carry_over_input_variables
    reports = person(REPORT, period)
    if not carry or np.all(reports != OMITTED):
        return reports

    # Record that an input for another period can change this year's award.
    history = simulation._get_store_history()
    for name in (REPORT, VOUCHERS):
        history.record_derived(name, next_sequence_number())

    partial = person.get_holder(REPORT).get_input_periods(branch)
    complete = person.get_holder(VOUCHERS).get_input_periods(branch)
    # A complete array fills every remaining omission, so older inputs cannot
    # change the result once we reach one.
    earlier = {
        source for source in set(partial) | set(complete) if source.start < period.start
    }
    for source in sorted(
        earlier, key=lambda source: _latest_input_key(source, period.unit), reverse=True
    ):
        name = VOUCHERS if source in complete else REPORT
        reports = np.where(reports != OMITTED, reports, person(name, source))
        if np.all(reports != OMITTED):
            break
    return reports
