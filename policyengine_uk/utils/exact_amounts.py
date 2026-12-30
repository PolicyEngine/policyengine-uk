"""Income and capital totals, added up again in 64 bits.

The model stores each amount as a 32-bit number, so a total built up in several
steps can be a penny away from the sum of its parts: £33,756.94, £112.19,
£1,015.42, £17.76 and £97.69 are £35,000.00, but total_income holds
£35,000.0078. That matters only where a rule compares the total with a limit.
"""

import numpy as np
from policyengine_core.parameters import get_parameter

from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import reads_nonderived_value
from policyengine_uk.utils.unrelated_inputs import unrelated_rows

# The variables that total_income and counted capital are made of, whose
# formulas run again. Most of those with no formula at current law are here for
# a reform that gives them one. A variable that only adds and subtracts others
# is worked out again whether or not it is here.
WORKED_OUT = frozenset(
    {
        # Income
        "capital_allowances",
        "carried_interest_profits",
        "deductible_property_finance_costs",
        "deficiency_relief",
        "dividend_income",
        "employee_pension_contributions",
        "employee_pension_contributions_reported",
        "employment_benefits",
        "employment_deductions",
        "employment_expenses",
        "employment_income",
        "employment_income_before_lsr",
        "benefits_in_kind",
        "incapacity_benefit",
        "income_not_otherwise_charged",
        "jsa_contrib",
        "loss_relief",
        "miscellaneous_income",
        "miscellaneous_income_before_trading_allowance",
        "miscellaneous_income_trading_allowance_deduction",
        "net_income_before_trade_loss_relief",
        "net_pay_pension_relief",
        "other_investment_income",
        "payroll_giving",
        "payroll_giving_deduction",
        "private_pension_income",
        "property_allowable_expenses",
        "property_allowance_deduction",
        "property_allowance_deduction_if_used",
        "property_finance_costs",
        "property_income",
        "property_rental_income",
        "rent_a_room_limit",
        "rent_a_room_receipts",
        "rent_a_room_relief",
        "rent_from_boarders_and_lodgers",
        "rent_paid_as_boarder",
        "rent_paid_as_lodger",
        "salary_sacrifice_broad_base_haircut",
        "salary_sacrifice_returned_to_income",
        "savings_interest_income",
        "self_employment_gross_receipts",
        "self_employment_income",
        "social_security_income",
        "state_pension",
        "statutory_maternity_pay",
        "statutory_paternity_pay",
        "statutory_sick_pay",
        "sublet_income",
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
        "trading_allowance_deduction",
        "widowed_parents_allowance",
        # Capital
        "cash_isa",
        "cash_isa_balance",
        "corporate_wealth",
        "directly_held_shares",
        "lifetime_isa_balance",
        "lifetime_isa_countable_capital",
        "non_residential_property_value",
        "other_property_value",
        "other_residential_property_value",
        "overseas_property_value",
        "owned_land",
        "savings",
        "share_like_capital",
        "share_like_capital_with_sale_expenses",
        "share_like_capital_without_sale_expenses",
        "stocks_and_shares_isa",
        "stocks_and_shares_isa_balance",
        "unit_and_investment_trusts",
    }
)

# Formulas not run again. Their results are not sums of whole pennies: they
# come from weekly rates, prices, percentages, responses to tax or phase-outs.
# Others only pass on one amount that is stored already. Their stored amounts
# are used.
TAKEN_AS_STORED = frozenset(
    {
        "additional_state_pension",
        "basic_state_pension",
        "bi_household_phaseout",
        "bi_individual_phaseout",
        "bi_maximum",
        "car_fuel_benefit",
        "carer_support_payment",
        "carers_allowance",
        "carers_allowance_supplement",
        "carried_interest_taxed_as_income",
        "category_d_state_pension",
        "company_car_benefit",
        "employer_ni_fixed_employer_cost_change",
        "employment_income_behavioral_response",
        "esa_contrib_reported_or_calculated",
        "jsa_contrib_calculated",
        "new_state_pension",
        "scottish_carer_supplement",
        "state_pension_age_addition",
        "state_pension_deferral_increase",
        "statutory_maternity_pay_received",
        "statutory_paternity_pay_received",
    }
)

# Each amount read adds at most one 32-bit step to a total: half when it is
# stored and half when it is added. A formula may use an amount twice.
SPARE_STEPS = 2


def is_abolished(simulation, name, period):
    """Whether a reform abolishes ``name`` through gov.abolitions, which the
    baseline does not hold. It need not name every variable. This is Core's own
    test."""
    try:
        return bool(
            simulation.tax_benefit_system.parameters(period).gov.abolitions[name]
        )
    except Exception:
        return False


def _is_amount(stored):
    return np.asarray(stored).dtype.kind == "f"


class ExactAmounts:
    """A population whose amounts for one period read as exact 64-bit numbers.

    A formula given this in place of ``person`` or ``household`` runs unchanged,
    in 64 bits, on the whole pennies the stored amounts stand for. So each
    variable in ``WORKED_OUT`` is worked out by its active formula, or by its
    ``adds`` and ``subtracts``, as Core does it, reforms included.

    The model's own amount stands, whatever its parts come to, where the
    variable is entered, neutralized or abolished, where a dataset's stored
    household total is projected in place of the sum, and where the two are
    further apart than 32-bit rounding can put them. A variable that some
    households only entered is still worked out for the others.
    """

    def __init__(self, population, period, parameters, exact=exact_amount):
        self._population = population
        self._period = period
        self._parameters = parameters
        self._exact = exact
        self._known = {}
        # What the formula being run has read: how many amounts that are not
        # nil, each with all that it was worked out from, and the largest.
        self._reads = [0, 0]
        if not population.entity.is_person:
            self.people = ExactAmounts(population.members, period, parameters, exact)

    def __getattr__(self, name):
        return getattr(self._population, name)

    def __call__(self, name, period=None, options=None):
        if period == self._period and not options:
            found = self._find(name)
        else:
            stored = self._population(name, period, options)
            found = self._as_stored(stored) if _is_amount(stored) else (stored, 0, 0)
        return self._read(*found)

    def _find(self, name):
        """A variable's amounts, with the count and the largest of the amounts
        that went into each. A variable that isn't an amount is given as it is."""
        stored = self._population(name, self._period)
        if not _is_amount(stored):
            return stored, 0, 0
        if name not in self._known:
            self._known[name] = self._work_out(name, stored)
        return self._known[name]

    def _read(self, amount, count, largest):
        self._reads = [self._reads[0] + count, np.maximum(self._reads[1], largest)]
        return amount.copy()

    def _as_stored(self, stored):
        return self._exact(stored), 1 * (stored != 0), np.abs(stored)

    def _work_out(self, name, stored):
        amount, count, largest = self._as_stored(stored)
        outer, self._reads = self._reads, [0, 0]
        try:
            worked_out = self._run(name, stored)
        finally:
            (inner_count, inner_largest), self._reads = self._reads, outer
        if worked_out is None:
            return amount, count, largest
        count = count + inner_count
        largest = np.maximum(largest, inner_largest)
        with np.errstate(invalid="ignore", over="ignore", under="ignore"):
            step = np.spacing(np.asarray(largest, dtype=np.float32))
            near = np.abs(worked_out - stored) <= (count + SPARE_STEPS) * step
        return np.where(near, worked_out, amount), count, largest

    def _run(self, name, stored):
        """The variable's amount in 64 bits, as Core works it out, or None where
        its stored amount is to stand."""
        population, period = self._population, self._period
        simulation = population.simulation
        variable = simulation.tax_benefit_system.get_variable(name)
        formula = variable.get_formula(period)
        if (
            (name not in WORKED_OUT if formula else not self._sums(variable))
            or variable.definition_period != period.unit
            or variable.is_neutralized
            or is_abolished(simulation, name, period)
            or self._is_projected_total(variable)
        ):
            return None
        applies = True
        holder = population.get_holder(name)
        if reads_nonderived_value(holder, period, simulation.branch_name):
            # The rows of households that did not enter it, or None.
            applies = unrelated_rows(holder, period, simulation.branch_name)
            if applies is None:
                return None
        if variable.defined_for is not None:
            applies = applies & (
                simulation.calculate(
                    variable.defined_for, period, map_to=variable.entity.key
                )
                > 0
            )
        if not np.any(applies):
            return None
        if formula is None:
            worked_out = self._add(variable.adds) - self._add(variable.subtracts)
        elif formula.__code__.co_argcount == 2:
            worked_out = formula(self, period)
        else:
            worked_out = formula(self, period, self._parameters)
        if worked_out is None:
            return None
        return np.where(applies, worked_out, self._exact(stored))

    @staticmethod
    def _sums(variable):
        return bool(variable.adds or variable.subtracts)

    def _is_projected_total(self, variable):
        # A dataset may project its own earlier total instead of summing members.
        projected = getattr(
            self._population.simulation, "_stored_household_total", None
        )
        return projected is not None and projected(variable, self._period) is not None

    def _add(self, parts):
        """The sum of a variable's ``adds`` or ``subtracts``: a list, or the name
        of a parameter that holds one, of variables and parameters."""
        system = self._population.simulation.tax_benefit_system
        start = self._period.start
        if isinstance(parts, str):
            parts = get_parameter(system.parameters, parts)(start)
        total = 0
        for part in parts or []:
            if part in system.variables:
                total = total + self._mapped(system.get_variable(part))
            else:
                total = total + get_parameter(system.parameters, part)(start)
        return total

    def _mapped(self, variable):
        """A variable's amount for this entity, whichever entity it is for."""
        name, period = variable.name, self._period
        entity = self._population.entity
        if variable.entity.key == entity.key:
            return self(name, period)
        if variable.entity.is_person:
            found = self.people._find(name)
            return self._read(*(self._population.sum(item) for item in found))
        stored = self._population.simulation.calculate(name, period, map_to=entity.key)
        return self._read(*self._as_stored(np.asarray(stored)))
