"""Labour supply progression (intensive margin) dynamics module.

This module handles the intensive margin of labour supply - how people adjust their
working hours in response to policy changes. It implements the elasticity-based
methodology from the OBR's labour supply framework.

Reference: https://obr.uk/docs/dlm_uploads/NICS-Cut-Impact-on-Labour-Supply-Note.pdf
"""

import numpy as np
import pandas as pd
from policyengine_uk import Simulation
from policyengine_uk.dynamics.demographics import benunit_age_18_composition
from policyengine_uk.utils.marginal_rates import marginal_rate_step
from policyengine_uk.utils.measurement_branches import hold_deduction_status


def calculate_derivative(
    sim: Simulation,
    target_variable: str = "hbai_household_net_income_before_reset_to_zero",
    input_variable: str = "employment_income",
    year: int = 2025,
    count_adults: int = 2,
    delta: float = 1_000,
) -> pd.Series:
    """Calculate the marginal rate of change of target variable with respect to input variable.

    This function computes numerical derivatives by applying small changes to the input
    variable and measuring the resulting change in the target variable. This is used
    to estimate marginal tax rates and benefit withdrawal rates.

    Args:
        sim: PolicyEngine simulation object
        target_variable: Variable to measure changes in (by default HBAI net
            income before a negative income is reset to zero, so that the
            rate reflects the household's actual budget constraint)
        input_variable: Variable to change (typically employment_income)
        year: Year for calculation
        count_adults: Number of adults to apply changes to
        delta: Size of change to apply for derivative calculation (£), or
            0.1% of the input where that is larger, so that float32 rounding
            stays negligible at any level of the input

    Returns:
        Series of marginal retention rates, rounded to 4 decimal places, with
        NaN for people outside the first count_adults adults
    """
    # Get baseline values for input variable and identify adults. Work on plain
    # arrays: boolean-mask assignment into weighted MicroSeries fails with
    # recent microdf and pandas releases.
    input_variable_values = np.array(sim.calculate(input_variable, year))
    adult_index = np.asarray(sim.calculate("adult_index", year))
    entity_key = sim.tax_benefit_system.variables[input_variable].entity.key
    step = marginal_rate_step(input_variable_values, delta)
    stored_step = np.ones_like(np.asarray(input_variable_values))

    # Calculate baseline target values
    original_target_values = np.array(
        sim.calculate(target_variable, year, map_to=entity_key)
    )
    new_target_values = original_target_values.copy()

    # Keep the measurement inputs local, including the pre-step debt status.
    if getattr(sim, "changed_from_baseline", False):
        parent = sim
        sim = parent.clone()
        hold_deduction_status(parent, sim, year)

    # Apply the step to each adult sequentially to calculate marginal effects
    for i in range(count_adults):
        gets_pay_rise = np.asarray(adult_index == i + 1)
        new_input_variable_values = input_variable_values + gets_pay_rise * step
        sim.reset_calculations()
        sim.set_input(input_variable, year, new_input_variable_values)
        # Float32 rounds the higher input, so divide by the rise stored.
        stored_input_rise = (
            np.asarray(sim.calculate(input_variable, year)) - input_variable_values
        )
        stored_step[gets_pay_rise] = stored_input_rise[gets_pay_rise]
        new_target_values[gets_pay_rise] = np.asarray(
            sim.calculate(target_variable, year, map_to=entity_key)
        )[gets_pay_rise]

    # Calculate marginal rate as change in target per unit change in input
    rel_marginal_wages = pd.Series(
        (new_target_values - original_target_values) / stored_step
    )

    # Set non-adult observations to NaN
    rel_marginal_wages[~np.isin(adult_index, range(1, count_adults + 1))] = np.nan

    # Reset simulation to original state
    sim.reset_calculations()
    sim.set_input(input_variable, year, input_variable_values)

    return rel_marginal_wages.round(4)


def calculate_relative_income_change(
    sim: Simulation,
    target_variable: str = "hbai_household_net_income_before_reset_to_zero",
    year: int = 2025,
) -> pd.DataFrame:
    """Calculate relative change in income between baseline and scenario.

    This function compares the target variable values between the baseline
    simulation and the reform scenario to measure the income effect of the policy.

    Args:
        sim: PolicyEngine simulation built with a reform
        target_variable: Variable to measure changes in
        year: Year for calculation

    Returns:
        DataFrame with baseline, scenario, relative change, and absolute change columns
    """
    # Get income values from baseline and reform scenarios
    original_target_values = sim.current_law_simulation().calculate(
        target_variable, year, map_to="person"
    )
    reformed_target_values = sim.calculate(target_variable, year, map_to="person")
    original_target_values = pd.Series(
        original_target_values, index=reformed_target_values.index
    )

    # Calculate relative change, handling division by zero
    rel_change = (
        reformed_target_values - original_target_values
    ) / original_target_values
    rel_change[original_target_values == 0] = np.nan

    # Clip extreme values and fill NaN with 0
    rel_changes = rel_change.clip(-1, 1).fillna(0)

    return pd.DataFrame(
        {
            "baseline": original_target_values,
            "scenario": reformed_target_values,
            "rel_change": rel_changes,
            "abs_change": reformed_target_values - original_target_values,
        }
    )


def calculate_derivative_change(
    sim: Simulation,
    target_variable: str = "hbai_household_net_income_before_reset_to_zero",
    input_variable: str = "employment_income",
    year: int = 2025,
    count_adults: int = 2,
    delta: float = 1_000,
) -> pd.DataFrame:
    """Calculate change in marginal rates between baseline and scenario.

    This function computes how marginal tax rates or benefit withdrawal rates
    change as a result of the policy reform, which drives substitution effects
    in labour supply responses.

    Args:
        sim: PolicyEngine simulation built with a reform
        target_variable: Variable to measure marginal rates for
        input_variable: Variable to change for derivative calculation
        year: Year for calculation
        count_adults: Number of adults to calculate derivatives for
        delta: Size of change for derivative calculation (£)

    Returns:
        DataFrame with baseline, scenario, relative change, and absolute change in derivatives
    """
    # Calculate marginal rates under baseline and reform scenarios
    original_deriv = calculate_derivative(
        sim=sim.current_law_simulation(),
        target_variable=target_variable,
        input_variable=input_variable,
        year=year,
        count_adults=count_adults,
        delta=delta,
    )

    reformed_deriv = calculate_derivative(
        sim=sim,
        target_variable=target_variable,
        input_variable=input_variable,
        year=year,
        count_adults=count_adults,
        delta=delta,
    )
    original_deriv = pd.Series(original_deriv, index=reformed_deriv.index)

    # Calculate relative and absolute changes in marginal rates
    rel_change = reformed_deriv / original_deriv - 1
    abs_change = reformed_deriv - original_deriv

    # Clip extreme relative changes to avoid misleading results from small baseline derivatives
    rel_change = rel_change.clip(-1, 1)

    rel_change[rel_change == np.inf] = 0

    return pd.DataFrame(
        {
            "baseline": original_deriv,
            "scenario": reformed_deriv,
            "rel_change": rel_change,
            "abs_change": abs_change,
        }
    ).fillna(0)


def calculate_labour_substitution_elasticities(
    sim: Simulation,
    year: int = None,
) -> np.ndarray:
    """Calculate labour supply substitution elasticities by demographic group.

    Uses OBR elasticity estimates to assign substitution elasticities based on
    gender, partnership status, and presence/age of children. These elasticities
    measure how labour supply responds to changes in marginal tax rates.

    Reference: https://obr.uk/docs/dlm_uploads/NICS-Cut-Impact-on-Labour-Supply-Note.pdf

    Args:
        sim: PolicyEngine simulation object
        year: Year for calculation (the simulation's default period if None)

    Returns:
        Array of substitution elasticities for each person
    """
    # Get demographic characteristics for elasticity assignment
    gender = sim.calculate("gender", year)
    # OBR Tables A1/A2 include cohabiting couples; legal marriage is separate.
    is_couple = sim.calculate("is_couple", year, map_to="person")
    composition = benunit_age_18_composition(sim, year)
    has_children = composition["count_under_18"].values > 0
    youngest_child_age = composition["youngest_under_18_age"].values

    # Initialize elasticity array
    elasticities = np.zeros(gender.shape, dtype=float)

    # Married or cohabiting women - higher elasticities, especially with young children
    partnered_women = (gender == "FEMALE") & is_couple
    elasticities[partnered_women & ~has_children] = 0.14  # No children

    # Elasticities vary significantly by youngest child's age
    elasticities[partnered_women & has_children & (youngest_child_age <= 2)] = (
        0.301  # 0-2 years
    )
    elasticities[
        partnered_women
        & has_children
        & (youngest_child_age >= 3)
        & (youngest_child_age <= 4)
    ] = 0.439  # 3-4 years (highest)
    elasticities[
        partnered_women
        & has_children
        & (youngest_child_age >= 5)
        & (youngest_child_age <= 10)
    ] = 0.173  # 5-10 years
    elasticities[partnered_women & has_children & (youngest_child_age >= 11)] = (
        0.160  # 11+ years
    )

    # Lone parents - lower elasticities than partnered women, reflecting different constraints
    lone_parents = ~is_couple & has_children
    elasticities[lone_parents & (youngest_child_age <= 4)] = 0.094  # 0-4 years
    elasticities[
        lone_parents & (youngest_child_age >= 5) & (youngest_child_age <= 10)
    ] = 0.128  # 5-10 years
    elasticities[
        lone_parents & (youngest_child_age >= 11) & (youngest_child_age <= 18)
    ] = 0.136  # 11-18 years

    # Men (excluding lone fathers) - moderate, consistent elasticity
    elasticities[(gender == "MALE") & ~(~is_couple & has_children)] = 0.15

    # Single women without children - same as men
    elasticities[(gender == "FEMALE") & ~is_couple & ~has_children] = 0.15

    return elasticities


def calculate_labour_net_income_elasticities(
    sim: Simulation,
    year: int = None,
) -> np.ndarray:
    """Calculate labour supply income elasticities by demographic group.

    Uses OBR elasticity estimates to assign income elasticities based on
    gender, partnership status, and presence/age of children. These elasticities
    measure how labour supply responds to changes in unearned income.

    Reference: https://obr.uk/docs/dlm_uploads/NICS-Cut-Impact-on-Labour-Supply-Note.pdf
    Table A2 - Income elasticities

    Args:
        sim: PolicyEngine simulation object
        year: Year for calculation (the simulation's default period if None)

    Returns:
        Array of income elasticities for each person (typically negative)
    """
    # Get demographic characteristics for elasticity assignment
    gender = sim.calculate("gender", year)
    # OBR Tables A1/A2 include cohabiting couples; legal marriage is separate.
    is_couple = sim.calculate("is_couple", year, map_to="person")
    composition = benunit_age_18_composition(sim, year)
    has_children = composition["count_under_18"].values > 0
    youngest_child_age = composition["youngest_under_18_age"].values

    # Initialize elasticity array
    elasticities = np.zeros(gender.shape, dtype=float)

    # Married or cohabiting women - negative income elasticities (normal good)
    partnered_women = (gender == "FEMALE") & is_couple
    elasticities[partnered_women & ~has_children] = (
        0.0  # No income effect without children
    )

    # Stronger negative income effects with younger children
    elasticities[
        partnered_women & has_children & (youngest_child_age <= 2)
    ] = -0.185  # 0-2 years
    elasticities[
        partnered_women
        & has_children
        & (youngest_child_age >= 3)
        & (youngest_child_age <= 4)
    ] = -0.173  # 3-4 years
    elasticities[
        partnered_women
        & has_children
        & (youngest_child_age >= 5)
        & (youngest_child_age <= 10)
    ] = -0.102  # 5-10 years
    elasticities[
        partnered_women & has_children & (youngest_child_age >= 11)
    ] = -0.063  # 11+ years

    # Lone parents - smaller negative income effects than partnered women
    lone_parents = ~is_couple & has_children
    elasticities[lone_parents & (youngest_child_age <= 4)] = -0.037  # 0-4 years
    elasticities[
        lone_parents & (youngest_child_age >= 5) & (youngest_child_age <= 10)
    ] = -0.075  # 5-10 years
    elasticities[
        lone_parents & (youngest_child_age >= 11) & (youngest_child_age <= 18)
    ] = -0.054  # 11-18 years

    # Men (excluding lone fathers) - small negative income effect
    elasticities[(gender == "MALE") & ~(~is_couple & has_children)] = -0.05

    # Single women without children - same as men
    elasticities[(gender == "FEMALE") & ~is_couple & ~has_children] = -0.05

    return elasticities


def calculate_employment_income_change(
    employment_income: np.ndarray,
    derivative_changes: pd.DataFrame,
    income_changes: pd.DataFrame,
    substitution_elasticities: np.ndarray,
    income_elasticities: np.ndarray,
) -> np.ndarray:
    """Calculate total labour supply response combining substitution and income effects.

    This function implements the Slutsky equation decomposition of labour supply
    responses into substitution and income effects. The total response is the
    sum of these two components.

    Args:
        employment_income: Baseline employment income levels
        derivative_changes: Changes in marginal rates (substitution effect driver)
        income_changes: Changes in income levels (income effect driver)
        substitution_elasticities: Elasticities for substitution effects
        income_elasticities: Elasticities for income effects

    Returns:
        Array of employment income changes due to labour supply responses
    """
    earnings_base = np.maximum(employment_income, 0)

    # Calculate substitution effect: response to changes in marginal rates
    substitution_response = (
        earnings_base
        * derivative_changes["wage_rel_change"]
        * substitution_elasticities
    )

    # Calculate income effect: response to changes in unearned income
    income_response = (
        earnings_base * income_changes["income_rel_change"] * income_elasticities
    )

    # Total labour supply response is sum of substitution and income effects
    total_response = substitution_response + income_response

    # No response for people with non-positive employment income
    total_response[earnings_base == 0] = 0

    df = pd.DataFrame(
        {
            "substitution_response": substitution_response,
            "income_response": income_response,
            "total_response": total_response,
        }
    )

    return df.fillna(0)
