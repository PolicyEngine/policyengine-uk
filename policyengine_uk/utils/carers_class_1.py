"""Employee Class 1 deducted in the carer benefits earnings test."""

import numpy as np
from policyengine_core.model_api import MONTH, MONTHS_IN_YEAR

from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.employee_ni import employee_additional_rate, model_payday
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    redefines,
    replaces_definition,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_employee import (
    ni_class_1_employee,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_employee_primary import (
    ni_class_1_employee_primary,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_employee_additional import (
    ni_class_1_employee_additional,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_primary_liable import (
    ni_class_1_primary_liable,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_income import (
    ni_class_1_income,
)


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


def _uses_model_ni(person, period, parameters):
    # Compare like fiscal months. The raw baseline still has calendar dates.
    from policyengine_uk.tax_benefit_system import processed_parameters

    baseline = processed_parameters()
    if replaces_definition(person, ni_class_1_income, period):
        return False
    for month in period.get_subperiods(MONTH):
        current = parameters(month).gov.hmrc.national_insurance.class_1.employee_scale
        original = baseline(month).gov.hmrc.national_insurance.class_1.employee_scale
        if (
            current.components[1] != original.components[1]
            or current.components[2].threshold != original.components[2].threshold
        ):
            return False
        # Handle entered amounts separately so a single supplied band
        # still leaves the other band to be estimated.
        if replaces_definition(person, ni_class_1_primary_liable, month):
            return False
        if any(
            redefines(person, variable, month)
            for variable in (
                ni_class_1_employee,
                ni_class_1_employee_primary,
                ni_class_1_employee_additional,
            )
        ):
            return False
    return True


def carers_class_1(person, period, parameters):
    """Rebuild the model's payroll bands before float32 storage loses ties."""
    if not _uses_model_ni(person, period, parameters):
        return exact_amount(person("ni_class_1_employee", period))
    income = exact_amount(person("ni_class_1_income", period))
    class_1 = parameters(period).gov.hmrc.national_insurance.class_1
    pay = income / MONTHS_IN_YEAR
    directors = class_1.directors.full_year_category_a_2022_23
    director = person("is_full_year_category_a_director", period)
    has_director = np.any(director)
    # Monthly amounts cover the tax years in which the threshold or the rate
    # changed after April. In the others only a declared director's annual
    # contribution is rebuilt.
    months = period.get_subperiods(MONTH)
    covered = all(
        hasattr(
            parameters(model_payday(month)).gov.hmrc.national_insurance.class_1.monthly,
            "primary_threshold",
        )
        for month in months
    )
    if not covered:
        modelled = exact_amount(person("ni_class_1_employee", period))
        if not has_director:
            return modelled
    if has_director:
        # Regulation 8(3) gives directors an annual earnings period.
        # Keep the special 2022–23 scale, including its reform overrides.
        annual = (
            directors.employee_scale
            if directors.in_effect
            else class_1.directors.annual_employee_scale
        )
        if len(annual.thresholds) < 3:
            return exact_amount(person("ni_class_1_employee", period))
        director_above = np.maximum(0, income - annual.thresholds[2])
        director_main = np.maximum(0, income - annual.thresholds[1]) - director_above
        director_primary = director_main * annual.rates[1]
        director_additional = director_above * annual.rates[2]
        director_monthly = (
            _payroll_round(director_primary + director_additional) / MONTHS_IN_YEAR
        )

    total = np.zeros_like(income)
    primary = additional = np.zeros_like(income)
    for month in months:
        deduction = _entered(person, month, "ni_class_1_employee")
        if deduction is not None:
            # An actual deduction takes precedence over the payroll estimate.
            total += deduction
            continue
        if covered:
            # Regulation 11(2A) and (3) prescribe distinct monthly amounts.
            bands = parameters(
                model_payday(month)
            ).gov.hmrc.national_insurance.class_1.monthly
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
            if has_director:
                monthly = np.where(director, director_monthly, monthly)
            total += liable * monthly
        else:
            if entered_primary is None:
                estimate = _payroll_round(primary)
                if has_director:
                    estimate = np.where(
                        director,
                        _payroll_round(director_primary) / MONTHS_IN_YEAR,
                        estimate,
                    )
                entered_primary = liable * estimate
            if entered_additional is None:
                estimate = _payroll_round(additional)
                if has_director:
                    estimate = np.where(
                        director,
                        _payroll_round(director_additional) / MONTHS_IN_YEAR,
                        estimate,
                    )
                entered_additional = liable * estimate
            total += entered_primary + entered_additional
    return total if covered else np.where(director, total, modelled)
