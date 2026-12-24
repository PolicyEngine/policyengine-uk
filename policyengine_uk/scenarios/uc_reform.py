from policyengine_uk.model_api import Scenario, Variable
from policyengine_uk import Microsimulation
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.data.economic_assumptions import PROJECTION_END_YEAR
from policyengine_uk.utils.measurement_branches import BEHAVIOURAL_RESPONSES
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    same_array,
    set_model_value,
    supplied_input,
)
from policyengine_uk.utils.stored_draws import input_source
from policyengine_uk.utils.uc_work_related_requirements import (
    award_includes_lcwra_element,
)
import numpy as np
import warnings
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


LCWRA_ELEMENT = "uc_LCWRA_element"
NEW_CLAIMANT_STATUS = "uc_receives_new_claimant_health_element"
NEW_CLAIMANT_DRAW = "uc_new_claimant_health_element_draw"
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
        _store_drawn_status(sim, year, status)
    else:
        status = np.zeros(
            sim.get_variable_population(NEW_CLAIMANT_STATUS).count, dtype=bool
        )
        sim.set_input(NEW_CLAIMANT_STATUS, year, status)
    return status


def _store_drawn_status(sim, year: int, status) -> None:
    """Store a status the model drew, and note that it did, so that a later
    change to the dataset's stored draw can change it."""
    sim.set_input(NEW_CLAIMANT_STATUS, year, status)
    drawn = getattr(sim, "_drawn_new_claimant_statuses", frozenset())
    sim._drawn_new_claimant_statuses = drawn | {(sim.branch_name, period_(year))}


def _drew_status(sim, year: int) -> bool:
    """Whether the model drew the new-claimant status ``sim`` holds for the
    year, and nobody has stored another one since."""
    holder = sim.get_holder(NEW_CLAIMANT_STATUS)
    period = period_(year)
    slot = holder._branch_storing(period, sim.branch_name), period
    return slot in sim._drawn_new_claimant_statuses


def _new_claimants_now(sim, branch, year: int):
    """The new-claimant statuses for ``year`` from the inputs ``branch``, a
    branch of ``sim``, holds now, and whether they come from a stored draw.

    A status the model drew follows the dataset's stored draw, compared with
    the share read when the scenario ran. Without a stored draw it stays, and
    so does a status that a caller or a dataset supplied.
    """
    stored = np.asarray(branch.calculate(NEW_CLAIMANT_STATUS, year), dtype=bool)
    draw = _stored_draw(branch, year) if _drew_status(sim, year) else None
    if draw is None:
        return stored, False
    share = sim._rebalanced_new_claimant_shares[year]
    return new_claimants_by_draw(draw, share), True


def _stored_draw(sim, year: int):
    """The dataset's stored draw that reaches ``year``, or None. This reads the
    stored array and calculates nothing, so it leaves ``sim`` as it was."""
    population = sim.get_variable_population(NEW_CLAIMANT_DRAW)
    source = input_source(population, NEW_CLAIMANT_DRAW, year)
    if source is None:
        return None
    holder = population.get_holder(NEW_CLAIMANT_DRAW)
    return holder._get_array_from_storage(source.period, source.branch_name)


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
_INACTIVE_HEALTH_ELEMENT_ORIGINS = WeakKeyDictionary()


def lcwra_formula_origin(formula, period):
    """Resolve the formula delegated by our internal LCWRA amount wrapper."""
    if formula is None:
        return None
    original = _INACTIVE_HEALTH_ELEMENT_ORIGINS.get(formula)
    return original.get_formula(period) if original is not None else formula


def _add_inactive_health_element_formula(sim):
    """Keep the counterfactual as calculated output, invalidated by reforms."""
    system = sim.tax_benefit_system
    original = system.get_variable("uc_LCWRA_element")
    if getattr(original, "_inactive_health_element_formula", False):
        return

    class uc_LCWRA_element(Variable):
        def formula(benunit, period, parameters):
            current = original.get_formula(period)(benunit, period, parameters)
            year = period.start.year
            if year not in REBALANCING_YEARS:
                return current
            simulation = benunit.simulation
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


class RebalancedAward(np.ndarray):
    """The simulation's record (``_model_values``) of an award this scenario
    stored, which tells it from a value other code stored with
    ``set_model_value``. Indexing and copying keep the type, so the record keeps
    it in a clone, a branch and a household subset."""


def _rebalanced_award(sim, year: int, is_new_claimant, amounts) -> np.ndarray:
    """Each benefit unit's element for the year: the protected or the
    new-claimant amount (``amounts``, annual) where the award includes one."""
    # Copy: calculate returns the simulation's cached array, and the writes
    # below must reach the cache only through set_input.
    health_element = np.array(sim.calculate(LCWRA_ELEMENT, year))
    if _formula_amount(sim, year) == 0:
        # The formula gives nobody an amount, so ask who has the element.
        has_health_element = np.asarray(
            award_includes_lcwra_element(sim.populations["benunit"], period_(year)),
            dtype=bool,
        )
    else:
        has_health_element = health_element > 0
    protected, new_claimant = amounts
    health_element[has_health_element & ~is_new_claimant] = protected
    health_element[has_health_element & is_new_claimant] = new_claimant
    return health_element


def _formula_amount(sim, year: int) -> float:
    """The monthly amount the element's formula pays in ``year``."""
    parameters = sim.tax_benefit_system.parameters(str(year))
    return parameters.gov.dwp.universal_credit.elements.disabled.amount


def _store_rebalanced_award(sim, year: int, award) -> None:
    # Stored as an input, so that reforms keep it, but still the model's
    # own element unless one was entered (the benefit cap's LCWRA
    # exception reads entries differently).
    set_model_value(sim, "uc_LCWRA_element", year, award)
    records = getattr(sim, "_model_values", None) or {}
    key = ("uc_LCWRA_element", sim.branch_name, period_(year))
    if key in records:
        records[key] = records[key].view(RebalancedAward)


def _stored_rebalanced_award(sim, year: int):
    """The award this scenario stored for the year, or None if there is none or
    a caller or other code has stored another value."""
    name = "uc_LCWRA_element"
    holder = sim.get_holder(name)
    period = period_(year)
    branch_name = holder._branch_storing(period, sim.branch_name)
    records = getattr(sim, "_model_values", None) or {}
    record = records.get((name, branch_name, period))
    if isinstance(record, RebalancedAward) and same_array(
        record, holder.get_array(period, sim.branch_name)
    ):
        return record
    return None


def _stored_rebalanced_awards(sim) -> dict:
    """The awards this scenario stored on ``sim`` that it can work out again,
    by year. An award that a caller or other code stored is not one."""
    name = "uc_LCWRA_element"
    system = sim.tax_benefit_system
    if system.variables[name].is_neutralized:
        return {}
    stored = {}
    for year in getattr(sim, "_rebalanced_health_amounts", {}):
        record = _stored_rebalanced_award(sim, year)
        if record is not None:
            stored[year] = record
    return stored


def _awards_from_inputs(sim, years) -> dict:
    """What ``sim``'s inputs give now for each of ``years``: the award, and the
    new-claimant status where it comes from a stored draw, else None.

    They are worked out on a temporary branch, so ``sim`` keeps its stored
    awards and caches nothing worked out without them. The branch has no
    behavioural response, as when the simulation is built: the element's
    formula reads earnings on its way to the Employment and Support Allowance
    work test, and a response would be measured without the stored awards.
    """
    variables = sim.tax_benefit_system.variables
    with sim.temporary_branch("rebalanced-awards") as branch:
        # A tracer of its own, so that a caller's trace shows only what the
        # caller calculated.
        branch.trace = False
        no_response = np.zeros(sim.persons.count)
        for year in years:
            branch.delete_arrays("uc_LCWRA_element", year)
            for response in BEHAVIOURAL_RESPONSES:
                if not variables[response].is_neutralized:
                    branch.set_input(response, year, no_response)
        # Start from inputs alone, without working out the awards on the
        # branch as well.
        branch._refresh_calculated_values()
        branch._rebalanced_awards_stale = False
        results = {}
        for year in years:
            status, from_draw = _new_claimants_now(sim, branch, year)
            amounts = sim._rebalanced_health_amounts[year]
            award = _rebalanced_award(branch, year, status, amounts)
            results[year] = award, status if from_draw else None
        return results


def _store_changed(sim, results, stored) -> None:
    """Store each award and drawn status of ``results`` that differs from the
    one ``sim`` holds. If one can't be stored, put back all of them."""
    population = sim.get_variable_population(LCWRA_ELEMENT)
    held = {
        name: population.get_holder(name).clone(population, share_arrays=True)
        for name in (LCWRA_ELEMENT, NEW_CLAIMANT_STATUS)
    }
    keys, records = set(sim._user_input_keys), dict(sim._model_values)
    drawn = sim._drawn_new_claimant_statuses
    try:
        for year, (award, status) in results.items():
            if status is not None and not np.array_equal(
                status, sim.get_array(NEW_CLAIMANT_STATUS, year)
            ):
                _store_drawn_status(sim, year, status)
            if not same_array(award, stored[year]):
                _store_rebalanced_award(sim, year, award)
    except BaseException:
        population._holders.update(held)
        sim._user_input_keys, sim._model_values = keys, records
        sim._drawn_new_claimant_statuses = drawn
        raise


def refresh_rebalanced_awards(sim) -> None:
    """Work out again the awards this scenario stored, from the inputs now.

    ``Simulation.calculate`` calls this before an outermost calculation once an
    input has changed or a caller has reset the calculations. Core keeps a
    stored award like any input, so it would not follow the change. Who gets
    the element, and at which rate, follows the inputs. The two amounts and the
    share of new claimants stay those read when the scenario ran, because a
    later edit of a parameter does not reach the stored awards. Only awards
    that differ are stored: all of them, or none if there is an error.
    """
    sim._rebalanced_awards_stale = False
    try:
        stored = _stored_rebalanced_awards(sim)
        if not stored:
            return
        _store_changed(sim, _awards_from_inputs(sim, stored), stored)
    except BaseException:
        # The next calculation tries again.
        sim._rebalanced_awards_stale = True
        raise
    # Storing an award counts as an input change, but the awards are now right.
    sim._rebalanced_awards_stale = False


def baselines_of(sim) -> list:
    """``sim``'s baseline, that baseline's own baseline, and so on."""
    chain = [sim]
    while True:
        baseline = getattr(chain[-1], "baseline", None)
        if baseline is None or any(baseline is known for known in chain):
            return chain[1:]
        chain.append(baseline)


def _recorded_status(sim, year: int):
    """The new-claimant status ``sim`` holds as an input for the year, or None.
    This scenario records one for each year it runs for."""
    status = sim.get_array(NEW_CLAIMANT_STATUS, year)
    population = sim.get_variable_population(NEW_CLAIMANT_STATUS)
    if status is None or not is_supplied_input(
        population, NEW_CLAIMANT_STATUS, period_(year), status
    ):
        return None
    return np.asarray(status, dtype=bool)


def new_claimants_in_populations(sim, donor) -> dict:
    """Which of ``donor``'s benefit units are new claimants, by year, for the
    years in which ``sim`` has the rebalancing switched on and ``donor`` does
    not. ``sim`` is about to take ``donor``'s populations, and neither changes.

    ``donor`` stored no awards for these years, and may hold no status. The
    status is what a new simulation of the same people would have: the one
    ``donor`` holds; for a household situation without one, False; for data, the
    dataset's stored draw against ``sim``'s share. For data without a stored
    draw it is the one the model drew for these benefit units when it built a
    baseline of ``donor``, because it makes that draw only in
    :func:`add_universal_credit_reform`. A status that a caller has since stored
    on that baseline is not one.

    Returns the status for each year, and whether the model drew it.

    Raises:
        ValueError: If none of these gives a status.
    """
    already_stored = getattr(donor, "_rebalanced_health_amounts", {})
    ids = donor.populations["benunit"].ids
    statuses, unknown = {}, []
    for year in getattr(sim, "_rebalanced_health_amounts", {}):
        if year in already_stored:
            continue
        status, drawn = _recorded_status(donor, year), False
        if status is None and not built_from_data(donor):
            status = np.zeros(len(ids), dtype=bool)
        if status is None:
            drawn = True
            draw = _stored_draw(donor, year)
            if draw is not None:
                share = sim._rebalanced_new_claimant_shares[year]
                status = new_claimants_by_draw(draw, share)
        for baseline in baselines_of(donor):
            if (
                status is None
                and np.array_equal(baseline.populations["benunit"].ids, ids)
                and _drew_status(baseline, year)
            ):
                status = _recorded_status(baseline, year)
        if status is None:
            unknown.append(year)
        statuses[year] = status, drawn
    if unknown:
        raise ValueError(
            "Cannot take the populations of a simulation of survey data that has "
            "the Universal Credit rebalancing "
            "(gov.dwp.universal_credit.rebalancing.active) switched off in "
            f"{', '.join(map(str, unknown))}, when it is on here or in the "
            "baseline: nothing says which benefit units are new claimants, who "
            "get a lower health element. Build this simulation from the dataset "
            f"instead, or first set {NEW_CLAIMANT_STATUS} for those years on the "
            "other simulation."
        )
    return statuses


def fit_awards_to_taken_populations(sim, donor, new_claimants: dict) -> None:
    """Keep stored awards on ``sim`` only for the years in which it has the
    rebalancing switched on, and for every such year, after it has taken
    ``donor``'s populations. Its next calculation works them out again if they
    may follow other rules than its own.

    ``new_claimants`` is what :func:`new_claimants_in_populations` gave before
    ``sim`` took them. An element that a caller entered stays in every year.
    """
    name = "uc_LCWRA_element"
    if sim.tax_benefit_system.variables[name].is_neutralized:
        return
    own_years = getattr(sim, "_rebalanced_health_amounts", {})
    for year in REBALANCING_YEARS:
        if year not in own_years and _stored_rebalanced_award(sim, year) is not None:
            # The other simulation's award. Here the formula gives the element.
            sim.delete_arrays(name, year)
    if (
        donor._rebalanced_awards_stale
        or getattr(donor, "changed_from_baseline", False)
        or getattr(sim, "changed_from_baseline", False)
    ):
        # The awards donor stored may follow other rules than sim's, or inputs
        # that donor has since changed.
        sim._mark_rebalanced_awards_stale()
    for year, (status, drawn) in new_claimants.items():
        if sim.get_array(NEW_CLAIMANT_STATUS, year) is None:
            if drawn:
                _store_drawn_status(sim, year, status)
            else:
                sim.set_input(NEW_CLAIMANT_STATUS, year, status)
        if sim.get_array(name, year) is None:
            # Nil until the next calculation, which works out the award.
            count = sim.get_variable_population(name).count
            _store_rebalanced_award(sim, year, np.zeros(count))
            sim._rebalanced_awards_stale = True


def add_universal_credit_reform(sim: Microsimulation):
    # A calculation below must not work the awards out again while they are
    # being stored: without amounts, refresh_rebalanced_awards does nothing.
    # An input changed before this scenario ran still has to reach them after.
    awards_stale = getattr(sim, "_rebalanced_awards_stale", False)
    sim._rebalanced_health_amounts = {}
    # A status kept from an earlier run keeps the share it was drawn with.
    shares = dict(getattr(sim, "_rebalanced_new_claimant_shares", {}))
    _add_inactive_health_element_formula(sim)
    rebalancing = sim.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing

    # The seeded stream, drawn only for a year whose dataset supplies no
    # stored draw, and then once: each unit takes its position's value.
    uc_seed = None
    # rebalancing.new_claimant_share: WPI Economics' estimates for 2026-27 to
    # 2029-30, held after that (an assumption; see the parameter).
    new_claimant_share = rebalancing.new_claimant_share
    new_claimant_health_element = rebalancing.new_claimant_health_element
    is_data = built_from_data(sim)
    amounts = {}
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
        needs_status = sim.get_array(NEW_CLAIMANT_STATUS, year) is None
        if needs_status or year not in shares:
            shares[year] = new_claimant_share(year)
        if is_data and needs_status:
            share = shares[year]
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
        # Monthly amounts * 12.
        amounts[year] = (
            # One protected amount for every pre-2026 claimant (reg. 36).
            _protected_existing_health_element_monthly(sim, year) * 12,
            # New claimants: £217.26 a month from April 2026 (UC Act 2025
            # s. 2), frozen to 2029-30 (s. 3) and uprated after.
            new_claimant_health_element(year) * 12,
        )
        if _formula_amount(sim, year) == 0:
            # A reform made before the build pays nobody the element here.
            amounts[year] = (0.0, 0.0)
        _store_rebalanced_award(
            sim,
            year,
            _rebalanced_award(sim, year, is_post_2025_claimant, amounts[year]),
        )
    # What refresh_rebalanced_awards pays if an input changes later.
    sim._rebalanced_health_amounts = amounts
    sim._rebalanced_new_claimant_shares = shares
    sim._rebalanced_awards_stale = awards_stale

    # The standard allowance uplift is applied through the allowance's
    # uprating index (rebalancing/create_standard_allowance_uprating.py), so a
    # reform to the amount itself is used as given.
    warn_shadowed_lcwra_reform(sim)


universal_credit_july_2025_reform = Scenario(
    simulation_modifier=add_universal_credit_reform,
)
