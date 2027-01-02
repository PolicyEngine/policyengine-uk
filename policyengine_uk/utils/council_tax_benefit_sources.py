"""The source selected by the standard Council Tax Reduction formula.

These diagnostics describe computation, not entitlement or policy effects.
"""

import numpy as np
import pandas as pd
from policyengine_core.periods import YEAR, period as period_

from policyengine_uk.variables.gov.dwp.council_tax_benefit import (
    _select_council_tax_benefit,
    council_tax_benefit,
)

_AWARD = "council_tax_benefit"


def _calendar_year(value):
    period = period_(value)
    if (
        period.unit != YEAR
        or period.size != 1
        or period.start.month != 1
        or period.start.day != 1
    ):
        raise ValueError("CTR source diagnostics require one calendar year.")
    return period


def _check_formula(simulation, period):
    variable = simulation.tax_benefit_system.variables[_AWARD]
    formula = variable.get_formula(period)
    # Core loads variable files under system-specific module names.
    if (
        variable.is_neutralized
        or variable.defined_for is not None
        or formula is None
        or formula.__code__ != council_tax_benefit.formula.__code__
    ):
        raise ValueError(
            "CTR source diagnostics require the standard final award formula; "
            "wrapped or replaced formulas are not supported."
        )
    holder = simulation.get_holder(_AWARD)
    if holder.get_input_periods(simulation.branch_name):
        raise ValueError(
            "CTR source diagnostics cannot classify a final award override."
        )


def _aligned(baseline, reform):
    for entity in ("person", "benunit", "household"):
        left, right = baseline.populations[entity], reform.populations[entity]
        if (
            not pd.Index(left.ids).is_unique
            or not pd.Index(right.ids).is_unique
            or not np.array_equal(left.ids, right.ids)
        ):
            raise ValueError(
                "CTR comparisons require aligned unique population identifiers."
            )
        if entity != "person":

            def roles(population):
                return [getattr(role, "key", None) for role in population.members_role]

            if not np.array_equal(
                left.members_entity_id, right.members_entity_id
            ) or roles(left) != roles(right):
                raise ValueError(
                    "CTR comparisons require aligned memberships and roles."
                )


def council_tax_benefit_sources(simulation, period):
    """Return a detached benunit-indexed frame with source and actual amount.

    Sources are SIMULATED, REPORTED or SUPPRESSED, including when the amount
    is zero. Only calendar years and the standard final formula are supported.
    Any visible final-award input, model-stored override, neutralization, or
    wrapped or replaced final formula raises ValueError. Reported-benefit inputs and
    parameter reforms remain supported.
    """
    period = _calendar_year(period)
    _check_formula(simulation, period)
    amount = simulation.calculate(_AWARD, period)
    # Formula calculations are derived. An effective non-derived stored
    # value can bypass the formula even without a supplied-input record.
    holder = simulation.get_holder(_AWARD)
    if holder.get_array(
        period, simulation.branch_name
    ) is not None and not holder.is_derived(period, simulation.branch_name):
        raise ValueError(
            "CTR source diagnostics cannot classify a final award override."
        )
    claimant = simulation.calculate("council_tax_reduction_claimant_benunit", period)
    supported = simulation.calculate("council_tax_reduction_scheme_supported", period)
    household_simulates = simulation.populations["benunit"].household(
        "council_tax_reduction_household_has_simulated_claim", period
    )
    source = _select_council_tax_benefit(
        claimant,
        supported,
        "SIMULATED",
        "REPORTED",
        np.where(household_simulates, "SUPPRESSED", "REPORTED"),
    )
    return pd.DataFrame(
        {"source": np.array(source, copy=True), "amount": np.array(amount, copy=True)},
        index=pd.Index(
            np.array(simulation.populations["benunit"].ids, copy=True),
            name="benunit_id",
        ),
    )


def compare_council_tax_benefit_sources(baseline, reform, period):
    """Compare two explicitly supplied simulations with the same population.

    source_changed compares branch identity, independently of award amounts.
    Identifiers must be unique and identically ordered, with the same group
    memberships and roles. No baseline is inferred from a simulation.
    """
    if baseline is None or reform is None:
        raise ValueError("CTR source comparison requires two simulations.")
    period = _calendar_year(period)
    _aligned(baseline, reform)
    _check_formula(baseline, period)
    _check_formula(reform, period)
    before = council_tax_benefit_sources(baseline, period)
    after = council_tax_benefit_sources(reform, period)
    return pd.DataFrame(
        {
            "baseline_source": before.source.to_numpy(copy=True),
            "reform_source": after.source.to_numpy(copy=True),
            "source_changed": before.source.to_numpy() != after.source.to_numpy(),
            "baseline_amount": before.amount.to_numpy(copy=True),
            "reform_amount": after.amount.to_numpy(copy=True),
        },
        index=before.index.copy(deep=True),
    )
