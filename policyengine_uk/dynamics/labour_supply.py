"""Labour supply dynamics module for PolicyEngine UK.

This module coordinates labour supply responses by combining progression (intensive margin)
and participation (extensive margin) models. It implements the methodology from the OBR's
labour supply elasticity framework to estimate how changes in tax and benefit policies
affect employment and working hours.

Reference: https://obr.uk/docs/dlm_uploads/NICS-Cut-Impact-on-Labour-Supply-Note.pdf
"""

import numpy as np
import pandas as pd
from policyengine_uk import Simulation
from microdf import MicroDataFrame
from pydantic import BaseModel
from typing import Optional

from policyengine_uk.utils.current_law import store_response

from .progression import (
    calculate_derivative_change,
    calculate_relative_income_change,
    calculate_labour_substitution_elasticities,
    calculate_labour_net_income_elasticities,
    calculate_employment_income_change,
)
from .participation import (
    apply_participation_responses,
)


def calculate_excluded_from_labour_supply_responses(
    sim: Simulation, count_adults: int = 2, year: int = None
):
    """Calculate which individuals are excluded from labour supply responses.

    Excludes self-employed, full-time students, aged 60+, and individuals
    outside the specified adult range.

    Args:
        sim: PolicyEngine simulation object
        count_adults: Number of adults to include in calculations
        year: Year for calculation (the simulation's default period if None)

    Returns:
        Boolean array indicating which individuals are excluded
    """
    # Exclude self-employed, full-time students, aged 60+, and adult_index == (0, >= count_adults + 1)
    employment_status = sim.calculate("employment_status", year)
    self_employed = np.isin(employment_status, ["FT_SELF_EMPLOYED", "PT_SELF_EMPLOYED"])
    student = employment_status == "STUDENT"
    age = sim.calculate("age", year)
    age_60_plus = age >= 60
    adult_index = sim.calculate("adult_index", year)
    excluded = (
        self_employed
        | student
        | age_60_plus
        | (adult_index == 0)
        | (adult_index >= count_adults + 1)
    )
    return excluded.values


class FTEImpacts(BaseModel):
    """Data model for FTE impacts of labour supply responses."""

    substitution_response_ftes: float
    """FTE impact from substitution effects."""
    income_response_ftes: float
    """FTE impact from income effects."""
    total_response_ftes: float
    """Total FTE impact from both substitution and income effects."""

    participation_response_employment: Optional[float] = None
    """FTE impact from participation responses, if available."""
    participation_response_ftes: Optional[float] = None
    """FTE impact from participation responses, if available."""

    ftes: Optional[float] = None
    """Total FTE impact across all responses."""


class LabourSupplyResponseData(BaseModel):
    progression: pd.DataFrame
    """DataFrame containing intensive margin (progression) responses."""
    participation: Optional[pd.DataFrame] = None
    """DataFrame containing extensive margin (participation) responses, if available."""

    # Specific outputs for comparison with OBR outputs
    fte_impacts: FTEImpacts
    """FTE impacts of labour supply responses, including both progression and participation."""

    model_config = {
        "arbitrary_types_allowed": True,
    }


def apply_labour_supply_responses(
    sim: Simulation,
    target_variable: str = "hbai_household_net_income_before_reset_to_zero",
    input_variable: str = "employment_income",
    year: int = 2025,
    count_adults: int = 2,
    delta: float = 1_000,
) -> pd.DataFrame:
    """Apply labour supply responses to simulation and return the response vector.

    This is the main function for applying dynamic labour supply responses to
    a PolicyEngine simulation. It coordinates both intensive margin (progression)
    and extensive margin (participation) responses to policy changes.

    Args:
        sim: PolicyEngine simulation built with a reform
        target_variable: Variable that drives labour supply decisions. The
            default is HBAI net income before HBAI resets a negative income
            to zero: the household's actual budget constraint. The reset is
            a statistical convention; measured on the reset figure, a pay
            rise for a household below zero would look fully withdrawn.
        input_variable: Variable representing labour supply (typically employment_income)
        year: Year for calculation
        count_adults: Number of adults to calculate responses for
        delta: Size of change for marginal rate calculation (£)

    Returns:
        DataFrame with labour supply response information
    """
    follow_obr = (
        sim.tax_benefit_system.parameters.gov.dynamic.obr_labour_supply_assumptions(
            year
        )
    )
    if (not follow_obr) or (not sim.compares_with_current_law):
        return

    # Calculate income changes using household_net_income
    baseline_income = sim.current_law_simulation().calculate(
        target_variable, year, map_to="person"
    )
    reform_income = sim.calculate(target_variable, year, map_to="person")

    baseline_income = baseline_income
    reform_income = reform_income
    baseline_income = pd.Series(baseline_income, index=reform_income.index)

    # Calculate relative changes
    income_rel_change = np.where(
        baseline_income != 0,
        (reform_income - baseline_income) / baseline_income,
        0,
    )

    # Apply intensive margin responses (progression model)
    progression_responses = apply_progression_responses(
        sim=sim,
        target_variable=target_variable,
        input_variable=input_variable,
        year=year,
        count_adults=count_adults,
        delta=delta,
        pre_calculated_income_rel_change=income_rel_change,
    )

    # Apply extensive margin responses (participation model)
    participation_responses = (
        None  # = apply_participation_responses(sim=sim, year=year)
    )

    # Add FTE impacts to the response data
    fte_impacts = FTEImpacts(
        substitution_response_ftes=progression_responses[
            "substitution_response_ftes"
        ].sum(),
        income_response_ftes=progression_responses["income_response_ftes"].sum(),
        total_response_ftes=progression_responses["total_response_ftes"].sum(),
        participation_response_employment=(
            participation_responses["participation_change"].sum()
            if participation_responses is not None
            else None
        ),
        participation_response_ftes=(
            participation_responses["participation_change_ftes"].sum()
            if participation_responses is not None
            else None
        ),
    )

    fte_impacts.ftes = fte_impacts.total_response_ftes + (
        fte_impacts.participation_response_ftes
        if fte_impacts.participation_response_ftes is not None
        else 0
    )

    # For now, return only progression responses since participation is placeholder
    # TODO: Combine progression and participation responses when participation model is implemented
    return LabourSupplyResponseData(
        progression=progression_responses,
        participation=participation_responses,
        fte_impacts=fte_impacts,
    )


def apply_progression_responses(
    sim: Simulation,
    target_variable: str = "hbai_household_net_income_before_reset_to_zero",
    input_variable: str = "employment_income",
    year: int = 2025,
    count_adults: int = 2,
    delta: float = 1_000,
    pre_calculated_income_rel_change: np.ndarray = None,
) -> pd.DataFrame:
    """Apply progression (intensive margin) labour supply responses.

    This function handles the intensive margin of labour supply by calculating
    how individuals adjust their working hours in response to policy changes.

    Args:
        sim: PolicyEngine simulation built with a reform
        target_variable: Variable that drives labour supply decisions. The
            default is HBAI net income before HBAI resets a negative income
            to zero: the household's actual budget constraint. The reset is
            a statistical convention; measured on the reset figure, a pay
            rise for a household below zero would look fully withdrawn.
        input_variable: Variable representing labour supply (typically employment_income)
        year: Year for calculation
        count_adults: Number of adults to calculate responses for
        delta: Size of change for marginal rate calculation (£)

    Returns:
        DataFrame with progression response information
    """
    # Calculate changes in marginal rates (drives substitution effects)
    derivative_changes = calculate_derivative_change(
        sim=sim,
        target_variable=target_variable,
        input_variable=input_variable,
        year=year,
        count_adults=count_adults,
        delta=delta,
    )

    derivative_changes = derivative_changes.rename(
        columns={col: f"deriv_{col}" for col in derivative_changes.columns}
    )
    derivative_changes["person_id"] = sim.calculate("person_id", year).values

    # Add in actual implied wages
    gross_wage = sim.calculate("employment_income", year) / sim.calculate(
        "hours_worked", year
    )
    gross_wage = gross_wage.fillna(0).replace([np.inf, -np.inf], 0)
    derivative_changes["wage_gross"] = gross_wage
    derivative_changes["wage_baseline"] = (
        gross_wage * derivative_changes["deriv_baseline"]
    )
    derivative_changes["wage_scenario"] = (
        gross_wage * derivative_changes["deriv_scenario"]
    )
    derivative_changes["wage_rel_change"] = (
        (derivative_changes["wage_scenario"] / derivative_changes["wage_baseline"] - 1)
        .replace([np.inf, -np.inf, np.nan], 0)
        .fillna(0)
    )
    derivative_changes["wage_abs_change"] = (
        derivative_changes["wage_scenario"] - derivative_changes["wage_baseline"]
    )

    # Calculate changes in income levels (drives income effects)
    if pre_calculated_income_rel_change is not None:
        n_people = len(sim.calculate("person_id", year))
        income_changes = pd.DataFrame(
            {
                "baseline": np.zeros(n_people),
                "scenario": np.zeros(n_people),
                "rel_change": pre_calculated_income_rel_change,
                "abs_change": np.zeros(n_people),
            }
        )
    else:
        income_changes = calculate_relative_income_change(sim, target_variable, year)

    income_changes = income_changes.rename(
        columns={col: f"income_{col}" for col in income_changes.columns}
    )

    df = pd.concat([derivative_changes, income_changes], axis=1).fillna(0)

    # Get elasticity parameters by demographic group
    substitution_elasticities = calculate_labour_substitution_elasticities(sim, year)
    income_elasticities = calculate_labour_net_income_elasticities(sim, year)

    df["income_elasticity"] = income_elasticities
    df["substitution_elasticity"] = substitution_elasticities

    # Get baseline employment income levels
    employment_income = sim.calculate(input_variable, year)

    df["employment_income"] = employment_income
    df["hours_per_week"] = sim.calculate("hours_worked", year) / 52

    # Calculate total labour supply response
    response_df = calculate_employment_income_change(
        employment_income=employment_income,
        derivative_changes=derivative_changes,
        income_changes=income_changes,
        substitution_elasticities=substitution_elasticities,
        income_elasticities=income_elasticities,
    )

    df = pd.concat([df, response_df], axis=1)

    # Apply relative {substitution, income, total} changes to hours as well,
    # using the same factor for all response types.
    # People without employment income have no hours to change.
    earnings = df["employment_income"].to_numpy(dtype=float)
    ftes_per_pound = np.divide(
        df["hours_per_week"].to_numpy(dtype=float) / 37.5,
        earnings,
        out=np.zeros(len(df)),
        where=earnings > 0,
    )
    for response_type in [
        "substitution_response",
        "income_response",
        "total_response",
    ]:
        df[f"{response_type}_ftes"] = (
            df[response_type].to_numpy(dtype=float) * ftes_per_pound
        )

    excluded = calculate_excluded_from_labour_supply_responses(
        sim, count_adults=count_adults, year=year
    )

    # Zero excluded people's rows. mask returns a new frame, so this works
    # when columns wrap read-only arrays (pandas copy-on-write).
    df = df.mask(pd.Series(excluded, index=df.index), 0, axis=0)

    df["excluded"] = excluded

    # Excluded people get no response.
    response = np.where(excluded, 0, response_df["total_response"].to_numpy())

    # Apply the labour supply response to the simulation
    sim.reset_calculations()
    store_response(sim, input_variable, year, employment_income + response)

    weight = sim.calculate("household_weight", year, map_to="person").values

    result = MicroDataFrame(df, weights=weight)

    return result[~result.excluded].drop(columns=["excluded"])
