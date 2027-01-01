from policyengine_uk.model_api import Scenario, Variable
from policyengine_uk import Microsimulation
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.data.economic_assumptions import PROJECTION_END_YEAR
from policyengine_uk.utils.formula_origin import calculated_by
from policyengine_uk.utils.supplied_inputs import set_model_value, supplied_input
from policyengine_uk.utils.stored_draws import input_source
from policyengine_uk.utils.unrelated_inputs import rewrite_input
from policyengine_uk.utils.uc_work_related_requirements import (
    has_claimant_with_lcwra,
)
from policyengine_uk.variables.gov.dwp.universal_credit.disability_element.limited_work_ability.uc_LCWRA_element import (
    uc_LCWRA_element as _model_lcwra_element,
)
import numpy as np
import warnings
from weakref import WeakKeyDictionary
from policyengine_core.periods import instant, period as period_


# Universal Credit Act 2025: the first tax year of the rebalancing (2026-27,
# ss. 2 to 4) and the last the s. 4 duty covers (2029-30).
FIRST_REBALANCING_YEAR = 2026
SECTION_4_LAST_YEAR = 2029
# The tax years for which the scenario stores who is a new claimant: from the
# first year of the rebalancing to the end of the data's projection. In later
# active years the uc_LCWRA_element formula pays the same two amounts itself.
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
    first = min(
        int(entry.instant_str[:4])
        for entry in parameter.values_list
        if entry.value is not None
    )
    set_for = year
    while (amount := parameter(f"{set_for}-{FISCAL_YEAR_SAMPLE_DATE}")) is None:
        if set_for <= first:
            raise ValueError(
                f"No protected LCWRA amount is set for {year} or any earlier year."
            )
        set_for -= 1
    amount = float(amount)
    index = sim.tax_benefit_system.parameters.gov.economic_assumptions.indices.uc_health_element
    # A loop, because a call for each year would be too deep in far years.
    for later in range(set_for + 1, year + 1):
        if later > SECTION_4_LAST_YEAR:
            amount = amount * (
                index(f"{later}-{FISCAL_YEAR_SAMPLE_DATE}")
                / index(f"{later - 1}-{FISCAL_YEAR_SAMPLE_DATE}")
            )
        else:
            amount = protected_lcwra_floor(
                amount,
                _standard_allowances_monthly(sim, later - 1),
                _standard_allowances_monthly(sim, later),
                _relevant_cpi_factor(sim, later),
            )
    return amount


NEW_CLAIMANT_STATUS = "uc_receives_new_claimant_health_element"
NEW_CLAIMANT_DRAW = "uc_new_claimant_health_element_draw"
HEALTH_ELEMENT = "uc_LCWRA_element"
LCWRA_AMOUNT = "gov.dwp.universal_credit.elements.disabled.amount"
# A reform that reaches this year is taken to have no end: one given without
# dates in Scenario.parameter_changes ends here.
LAST_WARNED_YEAR = 2099


class UCHealthElementOverrideWarning(UserWarning):
    """An LCWRA amount reform is superseded by the rebalancing amounts."""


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

    def superseded(year):
        if not rebalancing.active(year):
            return False
        statutory_sample = instant(f"{year}-{FISCAL_YEAR_SAMPLE_DATE}")
        annual_sample = instant(f"{year}-01-01")
        return any(
            change.start <= statutory_sample <= change.stop for change in assignments
        ) or any(start <= annual_sample <= stop for start, stop in override_windows)

    years = [year for year in REBALANCING_YEARS if superseded(year)]
    # The amounts stay in force after the projection. Name each span of years.
    spans = []
    for year in range(REBALANCING_YEARS[-1] + 1, LAST_WARNED_YEAR + 1):
        if not superseded(year):
            continue
        if spans and spans[-1][1] == year - 1:
            spans[-1][1] = year
        else:
            spans.append([year, year])
    for first, last in spans:
        if last == LAST_WARNED_YEAR:
            years.append(f"{first} onwards")
        else:
            years.append(first if first == last else f"{first} to {last}")
    if years:
        warnings.warn(
            f"A reform to {LCWRA_AMOUNT} is superseded in "
            f"{', '.join(map(str, years))} by Universal Credit rebalancing amounts. "
            "For a health element reform in these years change "
            "gov.dwp.universal_credit.rebalancing.protected_health_element and "
            "gov.dwp.universal_credit.rebalancing.new_claimant_health_element. "
            "To abolish the health element, set "
            "gov.dwp.universal_credit.rebalancing.protected_health_element and "
            "gov.dwp.universal_credit.rebalancing.new_claimant_health_element "
            "to zero.",
            UCHealthElementOverrideWarning,
            stacklevel=2,
        )
        sim._uc_health_amount_warning_emitted = True


def _store_new_claimant_status(
    sim: Microsimulation, year: int, drawn, built_from_data: bool
) -> None:
    """Store which benefit units get the new-claimant LCWRA rate in a year.

    A value the situation or dataset supplies is used as given. Data without
    one takes the draw (``drawn``, each benefit unit's decision). A household
    situation without one keeps the status entered for an earlier year. With
    none at all it gets the protected amount (the variable's default): a draw
    there would make a household's award depend on its position among the other
    benefit units in the simulation. Either is stored as the model's own value,
    so that one entered later can be told from it.
    """
    # sim.get_array reads the simulation's own branch (and the branches it
    # inherits from); the holder's get_array reads only the default branch.
    if sim.get_array(NEW_CLAIMANT_STATUS, year) is not None:
        return
    if built_from_data:
        status = np.asarray(drawn, dtype=bool)
    else:
        status = np.asarray(sim.calculate(NEW_CLAIMANT_STATUS, year), dtype=bool)
    set_model_value(sim, NEW_CLAIMANT_STATUS, year, status)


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


# Only functions registered here are this internal amount wrapper. External
# wrappers, even ones copying function attributes, keep their own provenance.
_REBALANCING_FORMULA_ORIGINS = WeakKeyDictionary()


def lcwra_formula_origin(formula, period):
    """Resolve the formula delegated by our internal LCWRA amount wrapper."""
    if formula is None:
        return None
    original = _REBALANCING_FORMULA_ORIGINS.get(formula)
    return original.get_formula(period) if original is not None else formula


def _at_rebalancing_amounts(simulation, year: int, entitled, is_new_claimant):
    """The element of each benefit unit entitled to one, at the protected or
    the new claimants' amount of an active rebalancing year."""
    rebalancing = (
        simulation.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing
    )
    monthly_amount = np.where(
        is_new_claimant,
        # £217.26 a month from April 2026 (UC Act 2025 s. 2), frozen to
        # 2029-30 (s. 3) and uprated after.
        rebalancing.new_claimant_health_element(year),
        # One protected amount for every pre-2026 claimant (reg. 36).
        _protected_existing_health_element_monthly(simulation, year),
    )
    return np.where(entitled, monthly_amount * 12, 0.0)


def _add_rebalancing_formula(sim):
    """Give the element's formula the amounts of the rebalancing years: the
    rebalancing's own while it is active, and the counterfactual's while it is
    not. The formula the simulation had, the model's or a reform's, still
    decides which benefit units have the element."""
    system = sim.tax_benefit_system
    original = system.get_variable(HEALTH_ELEMENT)
    if getattr(original, "_has_rebalancing_formula", False):
        return

    class uc_LCWRA_element(Variable):
        def formula(benunit, period, parameters):
            current = original.get_formula(period)(benunit, period, parameters)
            year = period.start.year
            if year not in REBALANCING_YEARS:
                return current
            simulation = benunit.simulation
            p = parameters(period).gov.dwp.universal_credit
            if p.rebalancing.active:
                # The model's formula multiplies by the single amount, so £0 there
                # says nothing about who has the element.
                if calculated_by(benunit, HEALTH_ELEMENT, period, _model_lcwra_element):
                    entitled = has_claimant_with_lcwra(benunit, period)
                else:
                    entitled = current > 0
                is_new_claimant = benunit(NEW_CLAIMANT_STATUS, period)
                return _at_rebalancing_amounts(
                    simulation, year, entitled, is_new_claimant
                )
            if _lcwra_amount_is_overridden(simulation, year):
                return current
            amount = p.elements.disabled.amount
            if amount == 0:
                return current
            return current * _inactive_health_element_monthly(simulation, year) / amount

    _REBALANCING_FORMULA_ORIGINS[uc_LCWRA_element.formula] = original
    variable = system.update_variable(uc_LCWRA_element)
    variable._has_rebalancing_formula = True


def add_universal_credit_reform(sim: Microsimulation):
    """Apply the Universal Credit Act 2025 health element rates.

    The element's formula pays them, when a year is read. This stores what the
    formula cannot work out one year at a time: which benefit units are new
    claimants, from one draw for every year, so that a new claimant stays one
    while the share doesn't fall.

    The formula belongs to the simulation's tax-benefit system. Each UK
    simulation has its own; policyengine-core simulations given one system
    share the amounts.
    """
    _add_rebalancing_formula(sim)
    rebalancing = sim.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing

    # The seeded stream, drawn only for a year whose dataset supplies no
    # stored draw, and then once: each unit takes its position's value.
    uc_seed = None
    # rebalancing.new_claimant_share: WPI Economics' estimates for 2026-27 to
    # 2029-30, held after that (an assumption; see the parameter).
    new_claimant_share = rebalancing.new_claimant_share
    is_data = built_from_data(sim)
    calculated_before = False
    for year in REBALANCING_YEARS:
        entered = supplied_input(
            sim.get_variable_population(HEALTH_ELEMENT), HEALTH_ELEMENT, period_(year)
        )
        if entered is None and sim.get_array(HEALTH_ELEMENT, year) is not None:
            sim.delete_arrays(HEALTH_ELEMENT, year)
            calculated_before = True
        if not rebalancing.active(year):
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
        _store_new_claimant_status(sim, year, drawn, is_data)
        if entered is not None:
            # An entered element says who has one. It is paid at the
            # rebalancing's amounts too, and is still an entry.
            # Calculated, not read from storage: a status entered for some
            # households only is stored with the default for the others.
            is_new_claimant = np.asarray(
                sim.calculate(NEW_CLAIMANT_STATUS, year), dtype=bool
            )
            # The entry of the households that gave one, and nobody else's.
            rewrite_input(
                sim,
                HEALTH_ELEMENT,
                year,
                _at_rebalancing_amounts(sim, year, entered > 0, is_new_claimant),
            )
    if calculated_before:
        # Applied to a simulation that has calculated the element: whatever
        # read it is calculated again too.
        sim.drop_computed_arrays()

    # The standard allowance uplift is applied through the allowance's
    # uprating index (rebalancing/create_standard_allowance_uprating.py), so a
    # reform to the amount itself is used as given.
    warn_shadowed_lcwra_reform(sim)


universal_credit_july_2025_reform = Scenario(
    simulation_modifier=add_universal_credit_reform,
)
