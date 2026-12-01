from policyengine_uk.model_api import Scenario, Variable, where
from policyengine_uk import Microsimulation
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.data.economic_assumptions import PROJECTION_END_YEAR
from policyengine_uk.utils.formula_origin import calculated_by
from policyengine_uk.utils.supplied_inputs import (
    get_stored_input,
    set_model_value,
    supplied_input,
)
from policyengine_uk.utils.stored_draws import input_source
from policyengine_uk.variables.gov.dwp.universal_credit.disability_element.limited_work_ability.uc_LCWRA_element import (
    has_lcwra_claimant,
    uc_LCWRA_element as NativeLCWRAElement,
)
import numpy as np
import warnings
from dataclasses import dataclass, replace
from weakref import WeakKeyDictionary
from policyengine_core.periods import instant, period as period_


# Universal Credit Act 2025: the first tax year of the rebalancing (2026-27,
# ss. 2 to 4) and the last the s. 4 duty covers (2029-30).
FIRST_REBALANCING_YEAR = 2026
SECTION_4_LAST_YEAR = 2029
# The tax years in which the scenario sets the element: from the first year of
# the rebalancing to the end of the data's projection. Other code reads this
# (for example to warn that a reform to elements.disabled.amount does not reach
# these years' awards). Later years fall to the uc_LCWRA_element formula, which
# pays every claimant the new-claimant amount.
REBALANCING_YEARS = range(FIRST_REBALANCING_YEAR, PROJECTION_END_YEAR + 1)


# The standard allowance amounts the protected LCWRA amount is paired with in
# the Universal Credit Act 2025 s. 4(2) duty: every amount of the allowance.
STANDARD_ALLOWANCE_TYPES = (
    "SINGLE_YOUNG",
    "SINGLE_OLD",
    "COUPLE_YOUNG",
    "COUPLE_OLD",
)


def protected_lcwra_floor(
    previous_amount: float,
    previous_standard_allowances: dict,
    standard_allowances: dict,
    cpi_factor: float,
) -> float:
    """The lowest protected LCWRA amount the Universal Credit Act 2025 allows.

    s. 4(2): for each standard allowance amount, the protected LCWRA amount
    plus that allowance must be at least the previous tax year's sum,
    increased by the relevant CPI percentage (never below 0%, s. 4(4)(a)). s. 3
    switches off the element's ordinary uprating, so the amount otherwise stays
    where it was. All amounts are monthly.
    """
    factor = max(float(cpi_factor), 1.0)
    required = max(
        (previous_amount + previous_standard_allowances[claimant_type]) * factor
        - standard_allowances[claimant_type]
        for claimant_type in STANDARD_ALLOWANCE_TYPES
    )
    return max(float(previous_amount), required)


def _standard_allowances_monthly(sim: Microsimulation, year: int) -> dict:
    amounts = sim.tax_benefit_system.parameters(
        str(year)
    ).gov.dwp.universal_credit.standard_allowance.amount
    return {
        claimant_type: float(amounts[claimant_type])
        for claimant_type in STANDARD_ALLOWANCE_TYPES
    }


def _relevant_cpi_factor(sim: Microsimulation, year: int) -> float:
    """1 + the relevant CPI percentage for a tax year (UC Act 2025 s. 4(4)(a)):
    the CPI 12-month rate in the September before it. The 0% floor is applied
    in :func:`protected_lcwra_floor`."""
    inputs = sim.tax_benefit_system.parameters.gov.economic_assumptions.statutory_uprating_inputs
    return 1 + float(inputs.cpi_september(f"{year - 1}-09-01"))


# The date the fiscal-year annualisation samples a parameter at
# (policyengine_uk.utils.parameters).
FISCAL_YEAR_SAMPLE_DATE = "04-30"


def _protected_amount_parameter(sim: Microsimulation):
    return sim.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing.protected_health_element


def _protected_existing_health_element_monthly(
    sim: Microsimulation, year: int
) -> float:
    """The protected LCWRA amount for a tax year, monthly.

    UC Regs 2013 reg. 36 gives one amount to every pre-2026, severe conditions
    criteria or terminally ill claimant, whatever their age or couple status
    (£429.80 for 2026-27, SI 2026/113 reg. 3(3)(b)). Any non-null amount,
    legislated or set by a reform, is used as given. A tax year whose amount
    is null (not yet legislated):

    - to 2029-30 takes the s. 4 floor from the year before;
    - from 2030-31 takes the year before's amount uprated by the element's
      uprating index. The row stays in reg. 36 (s. 2 only relabels it), s. 4
      covers only 2026-27 to 2029-30, and s. 3 disapplies the SSAA 1992
      s. 150 up-rating only in the tax years ending 5 April 2026 to 5 April
      2029, so the review in 2029-30 governs the April 2030 rate again. The
      index is the one the new-claimant amount follows
      (``rebalancing/create_health_element_uprating.py``): the benefit
      uprating index, held in any year the freeze is in force, never falling.
    """
    parameter = _protected_amount_parameter(sim)
    amount = parameter(f"{year}-{FISCAL_YEAR_SAMPLE_DATE}")
    if amount is not None:
        return float(amount)
    first = min(
        int(entry.instant_str[:4])
        for entry in parameter.values_list
        if entry.value is not None
    )
    if year <= first:
        raise ValueError(
            f"No protected LCWRA amount is set for {year} or any earlier year."
        )
    previous = _protected_existing_health_element_monthly(sim, year - 1)
    if year > SECTION_4_LAST_YEAR:
        index = sim.tax_benefit_system.parameters.gov.economic_assumptions.indices.uc_health_element
        return previous * (
            index(f"{year}-{FISCAL_YEAR_SAMPLE_DATE}")
            / index(f"{year - 1}-{FISCAL_YEAR_SAMPLE_DATE}")
        )
    return protected_lcwra_floor(
        previous,
        _standard_allowances_monthly(sim, year - 1),
        _standard_allowances_monthly(sim, year),
        _relevant_cpi_factor(sim, year),
    )


NEW_CLAIMANT_STATUS = "uc_receives_new_claimant_health_element"
NEW_CLAIMANT_DRAW = "uc_new_claimant_health_element_draw"
LCWRA_ELEMENT = "uc_LCWRA_element"
LCWRA_AMOUNT = "gov.dwp.universal_credit.elements.disabled.amount"


class UCHealthElementOverrideWarning(UserWarning):
    """An LCWRA amount reform is superseded by the rebalancing inputs."""


def warn_shadowed_lcwra_reform(sim) -> None:
    """Warn once when a reformed amount is read in an active rebalancing year.

    Statutory changes are sampled when annualising the LCWRA parameter;
    overrides of the built parameters are read at 1 January. Construction
    and Scenario.apply defer this check until all their changes have run,
    so a reform that also switches rebalancing off does not warn.
    """
    from policyengine_uk.utils.dated_reforms import legacy_override_bounds

    if getattr(sim, "_defer_uc_health_warning", False) or getattr(
        sim, "_uc_health_amount_warning_emitted", False
    ):
        return
    system = getattr(sim, "tax_benefit_system", None)
    if system is None:
        return
    assignments = [
        change
        for change in getattr(system, "dated_assignments", ())
        if change.path == LCWRA_AMOUNT
    ]
    override_windows = [
        legacy_override_bounds(change, system.parameters)
        for change in getattr(system, "legacy_overrides", ())
        if change.path == LCWRA_AMOUNT
    ]
    if not assignments and not override_windows:
        return
    rebalancing = system.parameters.gov.dwp.universal_credit.rebalancing
    years = []
    for year in REBALANCING_YEARS:
        if not rebalancing.active(year):
            continue
        statutory_sample = instant(f"{year}-{FISCAL_YEAR_SAMPLE_DATE}")
        annual_sample = instant(f"{year}-01-01")
        if any(
            change.start <= statutory_sample <= change.stop for change in assignments
        ) or any(start <= annual_sample <= stop for start, stop in override_windows):
            years.append(year)
    if years:
        warnings.warn(
            f"A reform to {LCWRA_AMOUNT} is superseded in "
            f"{', '.join(map(str, years))} by Universal Credit rebalancing inputs. "
            "For a health element reform in these years change "
            "gov.dwp.universal_credit.rebalancing.protected_health_element and "
            "gov.dwp.universal_credit.rebalancing.new_claimant_health_element.",
            UCHealthElementOverrideWarning,
            stacklevel=2,
        )
        sim._uc_health_amount_warning_emitted = True


def _new_claimant_health_element_status(
    sim: Microsimulation, year: int, drawn, built_from_data: bool
) -> np.ndarray:
    """Which benefit units get the new-claimant LCWRA rate in a year.

    A value the situation or dataset supplies is used as given. Data without
    one takes the draw (``drawn``, each benefit unit's decision), recorded
    as an input. A household situation without one gets the protected amount
    (the variable's default): a draw there would make a household's award
    depend on its position among the other benefit units in the simulation.
    """
    # sim.get_array reads the simulation's own branch (and the branches it
    # inherits from); the holder's get_array reads only the default branch.
    supplied = sim.get_array(NEW_CLAIMANT_STATUS, year)
    if supplied is not None:
        return np.asarray(supplied, dtype=bool)
    if built_from_data:
        status = np.asarray(drawn, dtype=bool)
    else:
        status = np.zeros(
            sim.get_variable_population(NEW_CLAIMANT_STATUS).count, dtype=bool
        )
    sim.set_input(NEW_CLAIMANT_STATUS, year, status)
    return status


def new_claimants_by_draw(draw, share) -> np.ndarray:
    """Benefit units whose draw falls below the new-claimant share, compared
    in float64: a stored draw is a float32 value, and comparing it with a
    Python float in float32 would round the share first."""
    return np.asarray(draw, dtype=np.float64) < share


def _lcwra_amount_is_overridden(sim, year: int) -> bool:
    """An explicit LCWRA amount keeps precedence over the inactive path."""
    from policyengine_uk.utils.dated_reforms import legacy_override_bounds
    from policyengine_uk.tax_benefit_system import (
        reform_parameter_defines,
        parameter_reads_calendar_years,
    )

    system = sim.tax_benefit_system
    overrides = list(getattr(system, "legacy_overrides", ()))
    # Single-day constructor overrides run after this modifier. Respect
    # their requested window before caching an inactive award.
    for dated in getattr(sim, "_building_dated_reforms", None) or ():
        _, pending = dated.read(
            reform_parameter_defines(),
            calendar_years=parameter_reads_calendar_years(),
        )
        overrides.extend(pending)
    statutory_sample = instant(f"{year}-{FISCAL_YEAR_SAMPLE_DATE}")
    annual_sample = instant(f"{year}-01-01")
    return any(
        change.path == LCWRA_AMOUNT and change.start <= statutory_sample <= change.stop
        for change in getattr(system, "dated_assignments", ())
    ) or any(
        change.path == LCWRA_AMOUNT and start <= annual_sample <= stop
        for change in overrides
        for start, stop in [legacy_override_bounds(change, system.parameters)]
    )


def _inactive_health_element_monthly(sim, year: int) -> float:
    """The CPI-only counterfactual, independent of previous paid awards.

    Anchor 2026-27 to the pre-Act amount increased by September 2025 CPI,
    rounded to monthly pennies. This is a scenario convention, not an
    enacted LCWRA rate or a uniquely required SSAA 1992 s.150 rounding rule.
    Later years follow the ordinary benefit index from that 2026 anchor.
    """
    parameters = sim.tax_benefit_system.parameters
    before = parameters(str(FIRST_REBALANCING_YEAR - 1)).gov
    anchor = round(
        float(before.dwp.universal_credit.elements.disabled.amount)
        * _relevant_cpi_factor(sim, FIRST_REBALANCING_YEAR),
        2,
    )
    anchor_index = parameters(str(FIRST_REBALANCING_YEAR)).gov.benefit_uprating_cpi
    return anchor * parameters(str(year)).gov.benefit_uprating_cpi / anchor_index


@dataclass(frozen=True)
class _HealthElementRebalancing:
    """Keep the rates and source of a rebalanced award."""

    protected: float
    new_claimant: float
    supplied: np.ndarray | None
    dependencies: frozenset[str]
    recalculate: bool = False

    def apply(self, award, new_claimant):
        """Reprice positive awards while keeping nil and negative entries."""
        result = np.array(award)
        positive = result > 0
        result[positive & ~new_claimant] = self.protected
        result[positive & new_claimant] = self.new_claimant
        return result


def forget_rebalanced_health_element(sim, branch, period):
    """Keep a later explicit award in place, even at the same amount."""
    holder = sim.get_holder(LCWRA_ELEMENT)
    records = getattr(holder, "_uc_health_element_rebalancing", {})
    key = (branch, period)
    if key in records:
        holder._uc_health_element_rebalancing = {
            slot: rates for slot, rates in records.items() if slot != key
        }
    getattr(sim, "_model_values", {}).pop((LCWRA_ELEMENT, branch, period), None)


def invalidate_rebalanced_health_elements(sim, name, period):
    """Refresh build-time awards after an input store, using the same rates."""
    holder = sim.populations["benunit"]._holders.get(LCWRA_ELEMENT)
    records = getattr(holder, "_uc_health_element_rebalancing", None)
    if not records:
        return
    visible = sim._get_visible_branch_names()
    records = records.copy()
    for (stored_branch, award_period), rates in tuple(records.items()):
        if stored_branch not in visible or rates.recalculate:
            continue
        value = get_stored_input(holder, award_period, stored_branch)
        if value is None:
            continue
        if rates.supplied is None:
            if name not in rates.dependencies:
                continue
            key = (LCWRA_ELEMENT, stored_branch, award_period)
            model_value = getattr(sim, "_model_values", {}).get(key)
            if model_value is None or not np.array_equal(value, model_value):
                continue
            holder.delete_arrays(award_period, stored_branch)
            del sim._model_values[key]
            records[stored_branch, award_period] = replace(rates, recalculate=True)
        elif (
            name == NEW_CLAIMANT_STATUS
            and award_period == period
            and stored_branch == holder._branch_storing(award_period, sim.branch_name)
        ):
            # Keep the entry supplied. Reprice its original amount, even if
            # the previous rate changed a positive entry to zero.
            status = sim.get_array(NEW_CLAIMANT_STATUS, award_period)
            holder._set(
                award_period,
                rates.apply(rates.supplied, status),
                sim.branch_name,
                is_input=True,
            )
            records[sim.branch_name, award_period] = rates
    holder._uc_health_element_rebalancing = records


# Only functions registered here are this internal amount wrapper. External
# wrappers, even ones copying function attributes, keep their own provenance.
_INACTIVE_HEALTH_ELEMENT_ORIGINS = WeakKeyDictionary()


def lcwra_formula_origin(formula, period):
    """Resolve the formula delegated by our internal LCWRA amount wrapper."""
    if formula is None:
        return None
    original = _INACTIVE_HEALTH_ELEMENT_ORIGINS.get(formula)
    return original.get_formula(period) if original is not None else formula


def _add_health_element_formula(sim):
    """Calculate the counterfactual and refresh rebalanced model awards."""
    system = sim.tax_benefit_system
    original = system.get_variable("uc_LCWRA_element")
    if getattr(original, "_inactive_health_element_formula", False):
        return

    class uc_LCWRA_element(Variable):
        def formula(benunit, period, parameters):
            original_formula = original.get_formula(period)
            year = period.start.year
            if year not in REBALANCING_YEARS:
                return original_formula(benunit, period, parameters)
            simulation = benunit.simulation
            holder = benunit.get_holder(LCWRA_ELEMENT)
            recorded = getattr(holder, "_uc_health_element_rebalancing", {})
            for branch in simulation._get_visible_branch_names():
                rates = recorded.get((branch, period))
                if rates is not None and rates.recalculate:
                    new_claimant = benunit(NEW_CLAIMANT_STATUS, period)
                    if calculated_by(
                        benunit, LCWRA_ELEMENT, period, NativeLCWRAElement
                    ):
                        return where(
                            has_lcwra_claimant(benunit, period),
                            where(new_claimant, rates.new_claimant, rates.protected),
                            0,
                        )
                    current = original_formula(benunit, period, parameters)
                    return rates.apply(
                        simulation._cast_formula_result(current, original),
                        new_claimant,
                    )
            current = original_formula(benunit, period, parameters)
            p = parameters(period).gov.dwp.universal_credit
            if p.rebalancing.active or _lcwra_amount_is_overridden(simulation, year):
                return current
            amount = p.elements.disabled.amount
            if amount == 0:
                return current
            return current * _inactive_health_element_monthly(simulation, year) / amount

    _INACTIVE_HEALTH_ELEMENT_ORIGINS[uc_LCWRA_element.formula] = original
    variable = system.update_variable(uc_LCWRA_element)
    variable._inactive_health_element_formula = True


def add_universal_credit_reform(sim: Microsimulation):
    _add_health_element_formula(sim)
    rebalancing = sim.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing

    # The seeded stream, drawn only for a year whose dataset supplies no
    # stored draw, and then once: each unit takes its position's value.
    uc_seed = None
    # rebalancing.new_claimant_share: WPI Economics' estimates for 2026-27 to
    # 2029-30, held after that (an assumption; see the parameter).
    new_claimant_share = rebalancing.new_claimant_share
    new_claimant_health_element = rebalancing.new_claimant_health_element
    is_data = built_from_data(sim)
    for year in REBALANCING_YEARS:
        if not rebalancing.active(year):
            population = sim.get_variable_population("uc_LCWRA_element")
            if (
                supplied_input(population, "uc_LCWRA_element", period_(year))
                is not None
            ):
                continue
            # Recalculate through the formula, preserving user-supplied awards.
            sim.delete_arrays("uc_LCWRA_element", year)
            continue
        # Data without a status for the year takes the dataset's stored draw
        # where one reaches the year, else the seeded stream.
        drawn = None
        if is_data and sim.get_array(NEW_CLAIMANT_STATUS, year) is None:
            share = new_claimant_share(year)
            draw_population = sim.get_variable_population(NEW_CLAIMANT_DRAW)
            if input_source(draw_population, NEW_CLAIMANT_DRAW, year) is not None:
                drawn = new_claimants_by_draw(
                    sim.calculate(NEW_CLAIMANT_DRAW, year), share
                )
            else:
                if uc_seed is None:
                    generator = np.random.default_rng(43)
                    uc_seed = generator.random(len(sim.calculate("benunit_id")))
                drawn = new_claimants_by_draw(uc_seed, share)
        is_post_2025_claimant = _new_claimant_health_element_status(
            sim, year, drawn, is_data
        )
        period = period_(year)
        holder = sim.get_holder(LCWRA_ELEMENT)
        current = sim.calculate(LCWRA_ELEMENT, year)
        supplied = supplied_input(holder.population, LCWRA_ELEMENT, period)
        records = getattr(holder, "_uc_health_element_rebalancing", {})
        stored_branch = holder._branch_storing(period, sim.branch_name)
        previous = records.get((stored_branch, period))
        if (
            supplied is not None
            and previous is not None
            and previous.supplied is not None
        ):
            supplied = previous.supplied
        rates = _HealthElementRebalancing(
            protected=_protected_existing_health_element_monthly(sim, year) * 12,
            new_claimant=new_claimant_health_element(year) * 12,
            supplied=None if supplied is None else np.array(supplied),
            # Count prior requests and already stored inputs as possible reads.
            # The raw award can pick up an upstream result from the cache.
            dependencies=frozenset(sim._get_requested_variables()).union(
                key[0] for key in sim._user_input_keys
            ),
        )
        set_model_value(
            sim, LCWRA_ELEMENT, period, rates.apply(current, is_post_2025_claimant)
        )
        if get_stored_input(holder, period, sim.branch_name) is not None:
            holder._uc_health_element_rebalancing = {
                **records,
                (sim.branch_name, period): rates,
            }

    # The standard allowance uplift is applied through the allowance's
    # uprating index (rebalancing/create_standard_allowance_uprating.py), so a
    # reform to the amount itself is used as given.
    warn_shadowed_lcwra_reform(sim)


universal_credit_july_2025_reform = Scenario(
    simulation_modifier=add_universal_credit_reform,
)
