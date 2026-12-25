"""Employee Class 1 deducted in the carer benefits earnings test."""

import numpy as np
from policyengine_core.model_api import MONTH, MONTHS_IN_YEAR, WEEKS_IN_YEAR

from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.employee_ni import employee_additional_rate
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def _payroll_round(amount):
    # SI 2001/1004 reg. 12(1): discard an exact halfpenny. Remove binary
    # noise at the tie before taking the nearest penny.
    pence = np.round(amount * 100, 8)
    return np.ceil(pence - 0.5) / 100


def carers_class_1(person, period, parameters):
    """Rebuild the model's payroll bands before float32 storage loses ties."""
    income = exact_amount(person("ni_class_1_income", period))
    class_1 = parameters(period).gov.hmrc.national_insurance.class_1
    scale = class_1.employee_scale.components
    above = np.maximum(0, income - scale[2].threshold * WEEKS_IN_YEAR)
    main = np.maximum(0, income - scale[1].threshold * WEEKS_IN_YEAR) - above
    directors = class_1.directors.full_year_category_a_2022_23
    if directors.in_effect:
        # The model spreads an annual director charge over twelve months.
        # Round each annual band once, before any monthly allocation.
        annual = directors.employee_scale
        director_above = np.maximum(0, income - annual.thresholds[2])
        director_main = np.maximum(0, income - annual.thresholds[1]) - director_above
        charge = _payroll_round(director_main * annual.rates[1]) + _payroll_round(
            director_above * annual.rates[2]
        )
        director = person("is_full_year_category_a_director", period)

    total = np.zeros_like(income)
    for month in period.get_subperiods(MONTH):
        deduction = person("ni_class_1_employee", month)
        if is_supplied_input(person, "ni_class_1_employee", month, deduction):
            # An actual deduction takes precedence over the payroll estimate.
            total += exact_amount(deduction)
            continue
        additional = employee_additional_rate(parameters, month) * above
        monthly = _payroll_round((scale[1].rate * main + additional) / MONTHS_IN_YEAR)
        if directors.in_effect:
            monthly = np.where(director, charge / MONTHS_IN_YEAR, monthly)
        total += person("ni_class_1_primary_liable", month) * monthly
    return total
