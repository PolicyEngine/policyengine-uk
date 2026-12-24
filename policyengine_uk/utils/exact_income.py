"""Total income for Income Tax, added up in 64 bits.

The model stores each amount as a 32-bit number, so a total built up in several
steps can be a penny away from the sum of its parts: £33,756.94, £112.19,
£1,015.42, £17.76 and £97.69 are £35,000.00, but total_income holds
£35,000.0078. That matters only where a rule compares the total with a limit.
"""

import numpy as np

from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input

# The variables whose sums are worked out again. Every other variable they read
# is taken as the whole pennies its stored amount stands for.
TOTAL_INCOME_VARIABLES = frozenset(
    {
        "benefits_in_kind",
        "employment_benefits",
        "employment_deductions",
        "employment_income",
        "net_income_before_trade_loss_relief",
        "net_pay_pension_relief",
        "social_security_income",
        "taxable_dividend_income",
        "taxable_employment_income",
        "taxable_miscellaneous_income",
        "taxable_pension_income",
        "taxable_property_income",
        "taxable_rent_a_room_income",
        "taxable_savings_interest_income",
        "taxable_self_employment_income",
        "taxable_social_security_income",
        "total_income",
        "total_income_charged_to_tax",
    }
)


class _ExactPerson:
    """People whose amounts for one period read as exact 64-bit numbers.

    A formula given this in place of ``person`` runs unchanged, in 64 bits.
    """

    def __init__(self, person, period, parameters):
        self._person = person
        self._period = period
        self._parameters = parameters

    def __getattr__(self, name):
        return getattr(self._person, name)

    def __call__(self, name, period, options=None):
        stored = self._person(name, period, options)
        if period != self._period or np.asarray(stored).dtype.kind != "f":
            return stored
        worked_out = self._worked_out(name, stored)
        amount = exact_amount(stored)
        if worked_out is None:
            return amount
        # 32-bit steps move a sum by pennies at most. Anything further apart
        # means the model did not use this sum, so what it stores stands.
        return np.where(np.abs(worked_out - stored) < 1, worked_out, amount)

    def _worked_out(self, name, stored):
        if name not in TOTAL_INCOME_VARIABLES:
            return None
        variable = self.simulation.tax_benefit_system.get_variable(name)
        if (
            variable.is_neutralized
            or variable.defined_for is not None
            or is_supplied_input(self._person, name, self._period, stored)
        ):
            return None
        formula = variable.get_formula(self._period)
        if formula is not None:
            return formula(self, self._period, self._parameters)
        if variable.subtracts or not isinstance(variable.adds, (list, tuple)):
            return None
        return sum(self(part, self._period) for part in variable.adds)


def exact_total_income(person, period, parameters):
    """Each person's total_income, from its parts in 64 bits.

    A supplied or neutralized amount, of the total or of any part, stands. The
    active formulas run, so a reform to one applies here too.
    """
    return _ExactPerson(person, period, parameters)("total_income", period)
