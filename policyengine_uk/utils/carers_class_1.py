"""Employee Class 1 deducted in the carer benefits earnings test."""

import numpy as np
from policyengine_core.model_api import MONTH, MONTHS_IN_YEAR

from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.employee_ni import employee_additional_rate, model_payday
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def _payroll_round(amount):
    # SI 2001/1004 reg. 12(1): discard an exact halfpenny. Remove binary
    # noise at the tie before taking the nearest penny.
    pence = np.round(amount * 100, 8)
    return np.ceil(pence - 0.5) / 100


def _entered(person, month, name):
    value = person(name, month)
    if is_supplied_input(person, name, month, value):
        return exact_amount(value)
    return None


def carers_class_1(person, period, parameters):
    """Rebuild the model's payroll bands before float32 storage loses ties."""
    income = exact_amount(person("ni_class_1_income", period))
    class_1 = parameters(period).gov.hmrc.national_insurance.class_1
    pay = income / MONTHS_IN_YEAR
    directors = class_1.directors.full_year_category_a_2022_23
    if directors.in_effect:
        # The model spreads an annual director charge over twelve months.
        # Round each annual band once, before any monthly allocation.
        annual = directors.employee_scale
        director_above = np.maximum(0, income - annual.thresholds[2])
        director_main = np.maximum(0, income - annual.thresholds[1]) - director_above
        director_primary = (
            _payroll_round(director_main * annual.rates[1]) / MONTHS_IN_YEAR
        )
        director_additional = (
            _payroll_round(director_above * annual.rates[2]) / MONTHS_IN_YEAR
        )
        director = person("is_full_year_category_a_director", period)

    total = np.zeros_like(income)
    for month in period.get_subperiods(MONTH):
        deduction = _entered(person, month, "ni_class_1_employee")
        if deduction is not None:
            # An actual deduction takes precedence over the payroll estimate.
            total += deduction
            continue
        # Regulation 11(2A) and (3) prescribe distinct monthly amounts.
        bands = parameters(
            model_payday(month)
        ).gov.hmrc.national_insurance.class_1.monthly
        if not hasattr(bands, "primary_threshold"):
            return exact_amount(person("ni_class_1_employee", period))
        above = np.maximum(0, pay - bands.upper_earnings_limit)
        main = np.maximum(0, pay - bands.primary_threshold) - above
        primary = bands.main_rate * main
        additional = employee_additional_rate(parameters, month) * above
        entered_primary = _entered(person, month, "ni_class_1_employee_primary")
        entered_additional = _entered(person, month, "ni_class_1_employee_additional")
        liable = person("ni_class_1_primary_liable", month)
        # Round the combined estimate once. Never round a supplied part again.
        if entered_primary is None and entered_additional is None:
            monthly = _payroll_round(primary + additional)
            if directors.in_effect:
                monthly = np.where(
                    director, director_primary + director_additional, monthly
                )
            total += liable * monthly
        else:
            if entered_primary is None:
                estimate = _payroll_round(primary)
                if directors.in_effect:
                    estimate = np.where(director, director_primary, estimate)
                entered_primary = liable * estimate
            if entered_additional is None:
                estimate = _payroll_round(additional)
                if directors.in_effect:
                    estimate = np.where(director, director_additional, estimate)
                entered_additional = liable * estimate
            total += entered_primary + entered_additional
    return total
