"""Values supplied as inputs, as distinct from values the engine fills in.

The engine stores more than the inputs it is given. An input variable that is
not set for a period may inherit a previously known value
(``auto_carry_over_input_variables``), and calculated values are cached next to
inputs. A holder's known periods include both. policyengine-core records each
(variable, branch, period) that ``set_input`` stores in
``Simulation._user_input_keys``. From 3.32.27 (policyengine-core#561), core
forgets the record of an input that ``Holder.delete_arrays`` deletes, and each
clone gets its own copy of the record.

The record can still outlive the value it names. A value cached over an input
takes that storage tier (memory or disk) off the holder's record of where the
input is (``Holder._user_input_storage``), but leaves the entry in
``_user_input_keys``. So every helper here reads a supplied value only if it is
still stored, and only from a tier in which ``Holder._stores_user_input``
finds the input: one that the holder records the input in and that holds a
value the engine did not calculate (see ``stored_supplied_value``). A missing
value, or one carried over, calculated or cached into the same tier, is not
supplied; an input stored on disk under a value cached in memory still is.

``Simulation.build_from_populations`` installs new populations, and so new
holders, but core keeps the record of the values they replace
(policyengine-core#605). Core can refill the period with a derived value.
Removing the obsolete key keeps the input record consistent with the current
holders. ``Simulation.build_from_populations`` keeps only the records of values
the new holders store. It copies populations from another simulation,
with that simulation's records of the inputs they hold, rather than share them
(``copy_other_populations``, ``keep_population_records``). ``Simulation.calculate``
forgets the records of a variable in ``SUPPLIED_INPUT_VARIABLES`` whose stored
value is gone before the engine can refill it, and the helpers only answer for
those variables. ``Simulation.delete_arrays`` forgets such records too, for any
variable it deletes.

Stored draws ask a narrower question: not whether an input survives, but
whether a calculation reads it. ``_counted_input`` answers it for
``policyengine_uk.utils.stored_draws``. For a period, the engine reads the
first branch, of this one and those it was made from, that stores a value,
and in that branch memory before disk (``Holder._branch_storing``,
``Holder._get_array_from_storage``). So ``_counted_input`` counts a recorded
input only on that branch, and only while the tier the engine reads there
holds it (``_engine_read_storage``). A child branch's value over a parent's
input, or a value cached in memory over an input on disk, leaves the input
supplied (``supplied_input`` returns it) but unread, and ``_counted_input``
does not count it. For a variable that is not neutralised, an input
``_counted_input`` counts is the value ``Holder.get_array`` reads, and
``supplied_input`` returns it too.

A scenario that stores a value the model calculated (``set_model_value``)
records it as the model's, and the helpers do not return it. The record of
such a value lasts only while it is the value stored: ``Simulation`` forgets
it when ``set_input`` stores a value for its period, whatever the value (an
input set for a longer or shorter period that stores nothing there leaves
it), when ``delete_arrays`` removes it, and when a rebuild installs
populations that do not hold it, and a clone or branch gets its own copy of
the record.

``supplied_input_arrays`` answers for every variable. It includes values
``set_model_value`` stored, which ``is_model_value`` tells apart.

``is_supplied_input`` also answers for every variable. It takes a value the
engine has already returned and says whether that value is the input supplied
for its period. It needs no entry in ``SUPPLIED_INPUT_VARIABLES``, because it
cannot read a record whose value is gone as supplied. It reads the stored
input as ``supplied_input`` does. policyengine-core, from the version
pyproject.toml requires, stores every value the engine fills in (a formula
result, or a carried-over, uprated or default value) as derived, and
``stored_supplied_value`` never reads a derived value. And the stored input
must equal the value the engine returned.
"""

import enum
import sys
from functools import cache
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
from policyengine_core import periods
from policyengine_core.data import Dataset
from policyengine_core.holders.helpers import _is_input as _stored_as_input_in
from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import Period
from policyengine_core.simulations.simulation import _latest_input_key

from policyengine_uk.utils.unrelated_inputs import told_not_supplied, unrelated_rows


# Variables that formulas ask about through the helpers below.
# pension_credit_reported_capital and housing_benefit_reported_capital
# distinguish missing (-1) from zero directly, without a supplied-value check.
SUPPLIED_INPUT_VARIABLES = frozenset(
    {
        "additional_state_pension",
        "adjusted_net_income",
        "adp_daily_living_category",
        "adp_mobility_category",
        "basic_state_pension",
        "benefit_cap_welfare_benefits",
        "benunit_reported_capital",
        "bus_fare_spending",
        "bus_in_london_trips",
        "carbon_consumption",
        "carer_support_payment",
        "carer_support_payment_pre_couple_limit",
        "carer_support_payment_pre_overlap",
        "carers_allowance",
        "carers_allowance_earnings",
        "carers_allowance_pre_couple_limit",
        "carers_allowance_pre_overlap",
        "cdp_care_category",
        "cdp_mobility_category",
        "council_tax_reduction_liable_person",
        "cps_baseline_marriage_allowance_debit",
        "current_education",
        "disability_premium",
        "dla",
        "pip",
        "early_years_term_share_before_school",
        "electricity_consumption_kwh",
        "extended_childcare_entitlement_term_share",
        "extended_childcare_entitlement_total_per_child",
        "gas_consumption_kwh",
        "guarantee_credit",
        "housing_benefit_applicable_amount",
        "housing_benefit_applicable_income",
        "housing_benefit_applicable_income_childcare_element",
        "housing_benefit",
        "housing_benefit_applicable_income_disregard",
        "housing_benefit_childcare_earnings_limit",
        "housing_benefit_claimant_has_limited_capability_for_work",
        "housing_benefit_pre_benefit_cap",
        "housing_benefit_specified_or_temporary_accommodation_disregard",
        "housing_benefit_wtc_disregard",
        "household_uc_company_holding_pool_scale",
        "household_uc_pool_company_holdings",
        "household_uc_reported_financial_capital",
        "in_HE",
        "in_plan_2_course_period",
        "is_in_full_time_education",
        "is_claimant_or_partner",
        "is_couple",
        "is_entitled_to_carer_benefit",
        "is_hbai_dependent_child",
        "is_married",
        "is_pension_credit_eligible",
        "lifetime_isa_countable_capital",
        "local_bus_trips",
        "local_bus_uncapped_single_fare",
        "maintenance_loan_household_income",
        "maintenance_loan_living_arrangement",
        "maintenance_loan_sponsor_income",
        "miscellaneous_income_trading_allowance_deduction",
        "monthly_domestic_energy_consumption",
        "national_insurance",
        "net_income",
        "new_state_pension",
        "ni_class_1_employee",
        "ni_class_1_employee_additional",
        "ni_class_1_employee_primary",
        "ni_class_1_income",
        "ni_class_4_losses_brought_forward",
        "ni_class_4_trading_loss",
        "ni_epg_full_rate_applies",
        "ni_pip_supplementary_payment_weeks",
        "other_local_bus_trips",
        "pays_scottish_income_tax",
        "pays_welsh_income_tax",
        "pension_credit",
        "pension_credit_deemed_income",
        "pension_credit_entitlement",
        "personal_allowance",
        "pip_dl_activity_points",
        "pip_dl_category",
        "pip_dl_communicating_verbally",
        "pip_dl_dressing_and_undressing",
        "pip_dl_engaging_with_people",
        "pip_dl_making_budgeting_decisions",
        "pip_dl_managing_therapy",
        "pip_dl_managing_toilet_needs",
        "pip_dl_points",
        "pip_dl_preparing_food",
        "pip_dl_reading_and_understanding",
        "pip_dl_taking_nutrition",
        "pip_dl_washing_and_bathing",
        "pip_m_activity_points",
        "pip_m_category",
        "pip_m_moving_around",
        "pip_m_planning_and_following_journeys",
        "pip_m_points",
        "receives_carer_benefit",
        "receives_carer_support_payment",
        "receives_carers_allowance",
        "relation_type",
        "savings_credit",
        "sda",
        "self_employment_income",
        "share_like_capital",
        "share_like_capital_with_sale_expenses",
        "share_like_capital_without_sale_expenses",
        "state_pension_addon_weekly_base",
        "state_pension_flat_share",
        "state_pension_increase_in_payment",
        "state_pension_reported",
        "state_pension_split_type",
        "targeted_childcare_entitlement",
        "tenure_type",
        "trading_allowance_deduction",
        "trading_loss",
        "uc_carer_element",
        "uc_childcare_element",
        "uc_expected_hours",
        "uc_income_reduction",
        "uc_is_adopter_in_first_year",
        "uc_is_in_pregnancy_or_post_confinement_period",
        "uc_is_responsible_carer",
        "uc_is_responsible_foster_parent_of_child_under_one",
        "uc_LCWRA_element",
        "uc_maximum_childcare_element_amount",
        "uc_young_adult_housing_costs_excluded",
        "universal_childcare_entitlement",
        "universal_credit",
        "universal_credit_pre_benefit_cap",
        "winter_fuel_allowance",
        "winter_fuel_payment",
        # Stored inputs the dataset build assigns. Their readers ask whether a
        # dataset supplied them before they read them.
        "pip_phase_in_draw",
        "uc_new_claimant_health_element_draw",
        "would_claim_student_loan",
    }
)

# Stored inputs only a dataset or a user supplies: set_model_value refuses
# them, so the model never stores its own value where the engine would read
# one of these.
REQUIRED_STORED_INPUTS = frozenset(
    {
        "pip_phase_in_draw",
        "uc_new_claimant_health_element_draw",
        "would_claim_student_loan",
    }
)


# Variables whose input for an earlier year a formula reads even in a year that
# has an input of its own: an assessed year's PIP points and an earlier year's
# category of PIP or Adult Disability Payment, the Class 4 balance of
# earlier losses, the evidence of earlier study for a maintenance loan, the
# weeks already paid of Northern Ireland's PIP supplementary payment, the
# mobility categories that vehicle excise duty reads for standard mobility, and
# the adoptions and foster placements that name a couple's responsible carer. A
# single-year export warns about earlier inputs supplied after construction
# and about earlier supplementary weeks supplied at construction too.
# test_dataset_export_later_inputs.py lists the files that
# read earlier inputs, so a new one there is a prompt to add to this set.
READS_EARLIER_INPUTS = frozenset(
    {
        "adp_daily_living_category",
        "adp_mobility_category",
        "current_education",
        "in_HE",
        "ni_class_4_trading_loss",
        "ni_pip_supplementary_payment_weeks",
        "pip_dl_activity_points",
        "pip_dl_category",
        "pip_dl_communicating_verbally",
        "pip_dl_dressing_and_undressing",
        "pip_dl_engaging_with_people",
        "pip_dl_making_budgeting_decisions",
        "pip_dl_managing_therapy",
        "pip_dl_managing_toilet_needs",
        "pip_dl_points",
        "pip_dl_preparing_food",
        "pip_dl_reading_and_understanding",
        "pip_dl_taking_nutrition",
        "pip_dl_washing_and_bathing",
        "pip_m_activity_points",
        "pip_m_category",
        "pip_m_moving_around",
        "pip_m_planning_and_following_journeys",
        "pip_m_points",
        "trading_loss",
        "uc_is_adopter_in_first_year",
        "uc_is_responsible_foster_parent_of_child_under_one",
    }
)


def _check_registered(variable_name: str) -> None:
    if variable_name not in SUPPLIED_INPUT_VARIABLES:
        raise ValueError(
            f"{variable_name} is not in SUPPLIED_INPUT_VARIABLES, so "
            "Simulation.calculate does not keep its input records in step "
            "with storage. Add it there before asking whether it was supplied."
        )


def _visible_branch_names(simulation) -> List[str]:
    """The branch names readable by Core's ``Holder.get_array``, in order."""
    names = []
    branch = simulation
    if branch.branch_name == "default":
        return ["default"]
    while branch is not None:
        names.append(branch.branch_name)
        branch = getattr(branch, "parent_branch", None)
    if "default" not in names:
        names.append("default")
    return list(dict.fromkeys(names))


def drop_missing_supplied_inputs(simulation, variable_name: str) -> None:
    """Forget each record of ``variable_name`` as an input, on this branch
    or one it was made from, whose stored value is gone."""
    input_keys = getattr(simulation, "_user_input_keys", None)
    if not input_keys:
        return
    branch_names = set(_visible_branch_names(simulation))
    holder = simulation.get_holder(variable_name)
    input_keys.difference_update(
        {
            (name, branch_name, period)
            for name, branch_name, period in input_keys
            if name == variable_name
            and branch_name in branch_names
            and holder._get_array_from_storage(period, branch_name) is None
        }
    )


def _engine_read_storage(holder, period: Period, branch_name: str):
    """The storage tier (memory or disk) the engine reads for ``period`` on
    ``branch_name``, if it holds the input recorded there; otherwise None.

    The engine reads memory before disk. That tier must hold a value the
    engine did not calculate, the simulation must record the input
    (``Simulation._user_input_keys``), and the holder's record of where the
    input went (``Holder._user_input_storage``) must list the tier, as
    ``policyengine_core.holders.helpers._is_input`` decides. A slot restored
    with no such record uses its tier's mark instead. Unlike
    ``_supplied_value_storage``, an input on disk under a value cached in
    memory does not count: the engine reads the cache.
    """
    for storage_name, storage in (
        ("memory", holder._memory_storage),
        ("disk", holder._disk_storage),
    ):
        if storage is not None and storage.has(period, branch_name):
            if _stored_as_input_in(holder, period, branch_name, storage_name):
                return storage
            return None
    return None


def _counted_input(simulation, holder, key) -> Optional[np.ndarray]:
    """The value of the recorded input ``key`` if the engine reads it for its
    period on this simulation's branch, and it is not the model's own value
    (``set_model_value``); otherwise None.

    ``stored_draws`` names a draw's source with this, so it counts only the
    input a calculation reads (see the module docstring). ``supplied_input``
    and the other general helpers count every recorded input that survives.
    """
    name, branch_name, period = key
    if holder._branch_storing(period, simulation.branch_name) != branch_name:
        return None
    storage = _engine_read_storage(holder, period, branch_name)
    if storage is None:
        return None
    value = storage.get(period, branch_name)
    if value is None or _is_model_value(simulation, key, value):
        return None
    return value


def supplied_input_periods(population, variable_name: str) -> List[Period]:
    """Periods for which ``variable_name`` was supplied as an input, on this
    branch or one it was made from, and the supplied value is still stored,
    earliest first. A period whose input a value carried over, calculated or
    cached in its place has replaced is left out."""
    _check_registered(variable_name)
    return _supplied_periods(population, variable_name)


def _supplied_periods(population, variable_name: str) -> List[Period]:
    """``supplied_input_periods``, for any variable."""
    simulation = population.simulation
    branch_names = set(_visible_branch_names(simulation))
    input_keys = getattr(simulation, "_user_input_keys", None) or ()
    holder = population.get_holder(variable_name)
    return sorted(
        {
            period
            for name, branch_name, period in input_keys
            if name == variable_name
            and branch_name in branch_names
            # Checked without reading the value, which may be on disk, unless
            # the model stored a value for the period (set_model_value).
            and _supplied_without_reading(
                simulation, holder, (name, branch_name, period)
            )
            and not told_not_supplied(population, variable_name, period)
        },
        key=lambda period: period.start,
    )


def latest_supplied_input_period(
    population, variable_name: str, before: Period
) -> Optional[Period]:
    """The latest period starting before ``before`` for which
    ``variable_name`` was supplied as an input (see
    ``supplied_input_periods``), or None. policyengine-core's carry-over
    order picks the latest (``_latest_input_key``): a period of the
    variable's own unit before one of another unit, then the one that starts
    last, then the one that ends last, so two periods that start on the same
    day never leave the choice to the order they were stored in."""
    definition_period = population.simulation.tax_benefit_system.get_variable(
        variable_name
    ).definition_period
    earlier = [
        period
        for period in supplied_input_periods(population, variable_name)
        if period.start < before.start
    ]
    return max(
        earlier,
        key=lambda period: _latest_input_key(period, definition_period),
        default=None,
    )


def supplied_by(population, variable_name: str, period: Period) -> bool:
    """Whether ``variable_name`` was supplied as an input for ``period`` or an
    earlier period, so that the value read for ``period`` is supplied data
    (carried forward from the latest earlier input if need be), not a
    default."""
    return any(
        supplied_period.start <= period.start
        for supplied_period in supplied_input_periods(population, variable_name)
    )


def stored_as_input(population, variable_name: str, period: Period) -> bool:
    """Whether the value stored for ``variable_name`` and ``period``, on this
    branch or one it was made from, was set as an input: supplied, or the
    model's own (``set_model_value``). A value the engine carried over from
    an earlier period, or cached after a calculation, is not.

    The holder answers from the input record of the simulation bound to it,
    which also tells a tier's input from a cache in the other tier.
    ``Simulation.build_from_populations`` copies holders from another
    simulation into this one with their records (``copy_other_populations``),
    so a value the other simulation calculated stays calculated, and one
    supplied there stays supplied, in this simulation and its clones and
    branches."""
    _check_registered(variable_name)
    holder = population.get_holder(variable_name)
    branch_name = holder._branch_storing(period, population.simulation.branch_name)
    return (
        branch_name is not None
        and holder._is_input(period, branch_name)
        and not told_not_supplied(population, variable_name, period)
    )


def rows_given(population, variable_name: str, period: Period) -> np.ndarray:
    """The rows whose value for ``period`` was set as an input
    (``stored_as_input``): every row, or, where a situation gave the input to
    some households only, the rows of those households."""
    if not stored_as_input(population, variable_name, period):
        return np.zeros(population.count, dtype=bool)
    missing = unrelated_rows(
        population.get_holder(variable_name), period, population.simulation.branch_name
    )
    return np.ones(population.count, dtype=bool) if missing is None else ~missing


def reads_nonderived_value(holder, period: Period, branch_name: str) -> bool:
    """Whether the exact value Core reads from storage is marked non-derived.

    Use the storage keys directly through ``has`` and ``is_derived``. In particular,
    a period reconstructed from a disk key can differ from the queried period
    even when both resolve to the same slot.
    """
    for name in holder._readable_branches(branch_name):
        for storage in (holder._memory_storage, holder._disk_storage):
            if storage is not None and storage.has(period, name):
                return not storage.is_derived(period, name)
    return False


# Variable attributes that describe a variable without changing what Core
# calculates for it.
DESCRIPTIVE_ATTRIBUTES = frozenset(
    {
        "_explicit_attribute_names",
        "baseline_variable",
        "category",
        "cerfa_field",
        "documentation",
        "hidden_input",
        "index_in_module",
        "label",
        "metadata",
        "module_name",
        "reference",
        "unit",
    }
)


def _comparable(value):
    """``value``, with an Enum class or member given by its name and members.
    Core loads each variable file as a module of its own, so two systems, or
    a system and an import of the file, hold different classes for the same
    Enum."""
    if isinstance(value, type) and issubclass(value, enum.Enum):
        return (value.__name__, tuple((m.name, m.value) for m in value))
    if isinstance(value, enum.Enum):
        return (type(value).__name__, value.name, value.value)
    return value


def calculation_definition(variable, period: Period) -> dict:
    """Every attribute Core calculates ``variable`` from for ``period``: all
    but the descriptive ones, with the formula for the period, by its code,
    in place of the formulas, the entity by its key, and Enums by their
    members (``_comparable``)."""
    definition = {
        name: _comparable(value)
        for name, value in vars(variable).items()
        if name not in DESCRIPTIVE_ATTRIBUTES | {"entity", "formulas"}
    }
    formula = variable.get_formula(period)
    definition["formula"] = None if formula is None else formula.__code__
    definition["entity"] = variable.entity.key
    return definition


@cache
def _model_variable(variable_class):
    return variable_class()


def redefines(population, variable_class, period: Period) -> bool:
    """Whether the simulation's tax-benefit system defines the variable that
    ``variable_class`` defines differently for ``period``. A reform can change
    anything Core calculates it from: neutralize it, give it another formula
    for the period or none, or change its default, its defined_for, what it
    sums or its period."""
    variable = population.simulation.tax_benefit_system.get_variable(
        variable_class.__name__
    )
    return calculation_definition(variable, period) != calculation_definition(
        _model_variable(variable_class), period
    )


def uses_outside_definition(population) -> bool:
    """Whether any variable in the simulation's tax-benefit system comes from
    a class defined outside the model's own code, as a structural reform's
    does. Its formula can read any other variable, so a formula that relies on
    what the model's own variables read has to allow for it. The model's
    reforms and scenarios are its own code, and a neutralized variable keeps
    its class and reads nothing."""
    model = f"{Path(__file__).parents[1]}/"
    tests = f"{model}tests/"
    for variable in population.simulation.tax_benefit_system.variables.values():
        module = sys.modules.get(type(variable).__module__)
        source = getattr(module, "__file__", None) or ""
        if not source.startswith(model) or source.startswith(tests):
            return True
    return False


def replaces_definition(population, variable_class, period: Period) -> bool:
    """Whether the simulation can give the variable that ``variable_class``
    defines a value for ``period`` other than the one that definition
    calculates: a reform redefines it (``redefines``), or a caller sets an
    input for the period (``stored_as_input``), as a scenario does with its
    own value (``set_model_value``). A cached formula result is not an input,
    even in populations taken from another simulation or in their clones and
    branches."""
    if redefines(population, variable_class, period):
        return True
    return stored_as_input(population, variable_class.__name__, period)


def supplied_input(
    population, variable_name: str, period: Period
) -> Optional[np.ndarray]:
    """The value of ``variable_name`` for ``period`` if it was supplied as an
    input, on this branch or the nearest one it was made from, and is still
    stored; otherwise None. A value the engine carried over from an earlier
    period, or cached after a calculation, is not an input, including one
    cached over the input."""
    _check_registered(variable_name)
    # During Core conversion the single-year snapshot reads supplied inputs
    # before choosing its columns. Keep multi-year leave outside that snapshot.
    simulation = population.simulation
    if isinstance(getattr(simulation, "dataset", None), Dataset):
        from policyengine_uk.utils.statutory_parental_pay import retain_leave_inputs

        retain_leave_inputs(simulation, period)
    return _supplied_value(population, variable_name, period)


def is_supplied_input(population, variable_name: str, period: Period, value) -> bool:
    """Whether ``value``, which the engine returned for ``variable_name`` and
    ``period``, is the input supplied for that period (from a situation, a
    dataset or ``Simulation.set_input``), on this branch or the nearest one it
    was made from.

    It is not where the engine worked the value out: from a formula, or by
    carrying over or uprating another period's input. Nor is a value the model
    stored itself (``set_model_value``), or the default a neutralized variable
    reads as. With no record of inputs (policyengine-core's legacy mode), no
    value counts as supplied.

    This answers for any variable (see the module docstring). A caller that
    walks variables named by parameters, which a reform can change, cannot
    list them in ``SUPPLIED_INPUT_VARIABLES``."""
    variable = population.simulation.tax_benefit_system.get_variable(variable_name)
    if variable.is_neutralized:
        return False
    supplied = _supplied_value(population, variable_name, period)
    if supplied is None:
        return False
    # The engine works out the rows of households the input was not given for
    # (see ``utils.unrelated_inputs``), so only the other rows hold it.
    missing = unrelated_rows(
        population.get_holder(variable_name), period, population.simulation.branch_name
    )
    if missing is None:
        return np.array_equal(supplied, value)
    return np.shape(value) == np.shape(supplied) and np.array_equal(
        np.asarray(supplied)[~missing], np.asarray(value)[~missing]
    )


# Values the model stored itself (set_model_value) that an export still holds: a
# simulation built from it then keeps who was drawn as a new claimant, also at
# another share or from fewer rows.
EXPORTED_MODEL_VALUES = frozenset({"uc_receives_new_claimant_health_element"})


def _supplied_value(population, variable_name: str, period: Period):
    """``supplied_input``, for any variable."""
    if told_not_supplied(population, variable_name, period):
        return None
    return _supplied_in_store(population, variable_name, period)


def supplied_rows(population, variable_name: str, period: Period) -> np.ndarray:
    """The rows that hold an input supplied for ``period``.

    ``is_supplied_input`` gives one answer for everybody, so a formula that asks
    it runs again for the households with another answer. This answers row by
    row, and the formula runs once."""
    simulation = population.simulation
    if (
        simulation.tax_benefit_system.get_variable(variable_name).is_neutralized
        or _supplied_in_store(population, variable_name, period) is None
    ):
        return np.zeros(population.count, dtype=bool)
    missing = unrelated_rows(
        population.get_holder(variable_name), period, simulation.branch_name
    )
    return np.ones(population.count, dtype=bool) if missing is None else ~missing


def _supplied_in_store(population, variable_name: str, period: Period):
    """The supplied value, whichever households the formula now running is
    worked out for."""
    simulation = population.simulation
    input_keys = getattr(simulation, "_user_input_keys", None) or ()
    holder = population.get_holder(variable_name)
    for branch_name in _visible_branch_names(simulation):
        if (variable_name, branch_name, period) in input_keys:
            # Read the stored input itself: Holder.get_array would fall back
            # to other branches' values, including cached calculations, and
            # reads memory before disk whatever each holds. A record can
            # outlive its input (see above); then look on the branch this one
            # was made from, as policyengine-core's
            # Simulation._get_recorded_input_array does.
            value = stored_supplied_value(holder, period, branch_name)
            if value is not None:
                # A value the model stored itself (set_model_value) is not
                # supplied, though the engine keeps it like an input.
                if _is_model_value(
                    simulation, (variable_name, branch_name, period), value
                ):
                    return None
                # A neutralized variable reads as its default, as it does
                # through the engine. (PolicyEngine-UK builds no
                # gov.abolitions parameters, so there is no abolition switch
                # to honour here.)
                variable = simulation.tax_benefit_system.get_variable(variable_name)
                if variable.is_neutralized:
                    return holder.default_array()
                return value
    return None


def exported_input(
    simulation, variable_name: str, period: Period
) -> Tuple[bool, List[Period]]:
    """Whether a dataset for the year ``period`` can hold the input supplied for
    ``variable_name``, and the periods of the inputs it leaves out that the
    simulation may read in that year, earliest first.

    A dataset gives each value as the input for its own year, and many formulas
    ask whether an input was supplied for exactly that year (``supplied_input``,
    ``is_supplied_input``): a trading loss supplied for one year, for example, is
    not a new Class 4 loss in the next. So only an input supplied for the whole
    year itself can go in. One supplied for an earlier year, or for months, is
    left out even where the simulation carries it into the year.

    A neutralized or abolished variable reads as its default, so neither applies.
    A value of ``EXPORTED_MODEL_VALUES`` stored for the year goes in too.
    """
    variable = simulation.tax_benefit_system.get_variable(variable_name)
    if variable.is_neutralized or simulation._abolished(variable_name, period):
        return False, []
    if (
        variable_name in EXPORTED_MODEL_VALUES
        and simulation._get_recorded_input_array(variable_name, period) is not None
    ):
        return True, []
    population = simulation.get_variable_population(variable_name)
    supplied = [
        each
        for each in _supplied_periods(population, variable_name)
        if each.start.year <= period.start.year
    ]
    own = None
    if variable.definition_period == period.unit:
        # Core stores a year under its text, so it reads "month:2026-01:12" as 2026.
        own = next((each for each in supplied if str(each) == str(period)), None)
    exported = (
        own is not None and _supplied_value(population, variable_name, own) is not None
    )
    if exported and variable_name not in READS_EARLIER_INPUTS:
        return True, []
    return exported, [each for each in supplied if each is not own]


def supplied_input_arrays(simulation) -> List[Tuple[str, Period, np.ndarray]]:
    """Every value ``simulation`` was given as an input and still stores, on
    its own branch, with its variable and the period it is stored for.

    Ordered by variable and period, so that the same simulation always gives
    the same list.
    """
    input_keys = getattr(simulation, "_user_input_keys", None) or ()
    arrays = []
    for variable_name, branch_name, period in input_keys:
        if branch_name != simulation.branch_name:
            continue
        value = stored_supplied_value(
            simulation.get_holder(variable_name), period, branch_name
        )
        if value is not None:
            arrays.append((variable_name, period, value))
    return sorted(arrays, key=lambda item: (item[0], item[1].start, str(item[1])))


def stored_supplied_value(holder, period: Period, branch_name: str):
    """The supplied value ``holder`` still stores for ``period``, or None.

    A record can outlive its stored value (see above), and a value calculated
    later can take its place in one tier while the input survives in the
    other. So read only a tier in which ``Holder._stores_user_input`` finds
    the input: one that the holder records the input in (either tier when it
    records none) and that holds a value it did not calculate, memory first.
    Reading memory before disk regardless could return a value cached over an
    input stored on disk.
    """
    storage = _supplied_value_storage(holder, period, branch_name)
    return None if storage is None else storage.get(period, branch_name)


def _supplied_value_storage(holder, period: Period, branch_name: str):
    """The storage (memory or disk) from which ``stored_supplied_value``
    reads, or None if the supplied value is gone."""
    for location, storage in (
        ("memory", holder._memory_storage),
        ("disk", holder._disk_storage),
    ):
        if storage is not None and holder._stores_user_input(
            period, branch_name, location
        ):
            return storage
    return None


def _supplied_without_reading(simulation, holder, key) -> bool:
    """Whether ``supplied_input`` finds a supplied value for ``key`` on its
    own branch. Reads the value only if the model stored one for the period
    (``set_model_value``), to tell the two apart."""
    _, branch_name, period = key
    storage = _supplied_value_storage(holder, period, branch_name)
    if storage is None:
        return False
    model_values = getattr(simulation, "_model_values", None) or {}
    if key not in model_values:
        return True
    return not _is_model_value(simulation, key, storage.get(period, branch_name))


def _is_model_value(simulation, key, value) -> bool:
    model_values = getattr(simulation, "_model_values", None) or {}
    written = model_values.get(key)
    return written is not None and np.array_equal(written, value)


def is_model_value(simulation, variable_name: str, period: Period, value) -> bool:
    """Whether ``value``, stored for ``variable_name`` and ``period`` on this
    simulation's branch, is the model's own value (``set_model_value``)
    rather than a supplied one."""
    return _is_model_value(
        simulation, (variable_name, simulation.branch_name, period), value
    )


def set_model_value(simulation, variable_name: str, period, value) -> None:
    """Store ``value`` for ``variable_name`` and ``period`` with ``set_input``,
    as the model's own value rather than a supplied one, unless the period's
    value was supplied already.

    ``set_input`` records the value as an input, and the engine keeps
    recorded inputs when a reform is applied, so a scenario that adjusts a
    calculated amount must store it that way. ``supplied_input`` and
    ``supplied_input_periods`` do not return the stored value while it is
    the one stored here. A later ``Simulation.set_input`` for the period is
    supplied, whatever its value, and so is any value stored after
    ``delete_arrays`` removes this one or a rebuild installs populations that
    do not hold it (see ``forget_replaced_model_values``,
    ``drop_missing_model_values`` and ``keep_population_records``). If the
    value was supplied before (a scenario adjusting a user's entry), the new
    value stays supplied.

    This can hold a calculation for any variable except those in
    ``REQUIRED_STORED_INPUTS``, which only a dataset or a user supplies."""
    if variable_name in REQUIRED_STORED_INPUTS:
        raise ValueError(
            f"{variable_name} holds only values a dataset or a user supplies, "
            "so set_model_value refuses it. Store a supplied value with "
            "Simulation.set_input."
        )
    period = periods.period(period)
    population = simulation.get_variable_population(variable_name)
    already_supplied = _supplied_value(population, variable_name, period) is not None
    simulation.set_input(variable_name, period, value)
    if already_supplied:
        return
    branch_name = simulation.branch_name
    stored = population.get_holder(variable_name)._get_array_from_storage(
        period, branch_name
    )
    if stored is not None:
        model_values = getattr(simulation, "_model_values", None)
        if model_values is None:
            model_values = {}
            simulation._model_values = model_values
        model_values[(variable_name, branch_name, period)] = np.array(stored)


# ``Simulation`` keeps the record of model values in step with what it stores
# through the helpers below. Each simulation, clone or branch has its own
# record, as core gives each its own record of inputs.


def model_value_input_records(simulation, variable_name: str) -> dict:
    """For each model value of ``variable_name`` on this branch, the entry
    policyengine-core keeps for the input stored for its period, to pass to
    ``forget_replaced_model_values`` after a ``set_input``.

    Core replaces a period's entry (``Holder._user_input_storage``) each time
    it stores an input there, even an equal value, so a changed entry shows
    the call stored one."""
    model_values = getattr(simulation, "_model_values", None)
    if not model_values:
        return {}
    keys = [
        key
        for key in model_values
        if key[0] == variable_name and key[1] == simulation.branch_name
    ]
    if not keys:
        return {}
    holder = simulation.get_holder(variable_name)
    records = getattr(holder, "_user_input_storage", None) or {}
    return {key: records.get(_input_slot(holder, key)) for key in keys}


def forget_replaced_model_values(simulation, variable_name: str, before) -> None:
    """Forget each model value whose period a ``set_input`` stored a value
    for since ``before`` (``model_value_input_records``) was taken: a value
    set there is supplied, even one equal to the model's.

    An input set for another period can leave the model value in place, and
    then it stays the model's. Core stores an input for a longer period of
    the variable's own unit (such as ``year:2026:2``) under that period,
    which a calculation for one year does not read. For a period of another
    unit, ``set_input_divide_by_period`` and ``set_input_dispatch_by_period``
    store only in years that hold no input, so an input for part of a year,
    or for twelve months, stores nothing in a year that holds a model value
    (``set_input_divide_by_period`` raises an error if it is inconsistent
    with that value)."""
    if not before:
        return
    holder = simulation.get_holder(variable_name)
    records = getattr(holder, "_user_input_storage", None) or {}
    model_values = simulation._model_values
    for key, record in before.items():
        if records.get(_input_slot(holder, key)) is not record:
            model_values.pop(key, None)


def _input_slot(holder, key):
    """The key of core's entry for the input stored for a model value."""
    _, branch_name, period = key
    return (branch_name, str(holder._storage_period(period)))


def drop_missing_model_values(simulation, variable_name: str) -> None:
    """Forget each model value of ``variable_name``, on this branch or one it
    was made from, whose stored value is gone, so that a value stored there
    later is supplied, even one equal to the model's."""
    model_values = getattr(simulation, "_model_values", None)
    if not model_values:
        return
    branch_names = set(_visible_branch_names(simulation))
    holder = simulation.get_holder(variable_name)
    for key in [
        key
        for key in model_values
        if key[0] == variable_name
        and key[1] in branch_names
        and holder._get_array_from_storage(key[2], key[1]) is None
    ]:
        del model_values[key]


def _made_elsewhere(simulation, owner) -> bool:
    return owner is not None and owner is not simulation


def _records_of(holder):
    """What the simulation bound to ``holder`` records of the values it holds:
    the input keys whose input survives in either storage tier, the model
    values (``set_model_value``) still stored, and whether that simulation
    keeps no input record (core's legacy mode, which no ``Simulation``
    constructor leaves, where every stored value counts as an input)."""
    name = holder.variable.name
    source = holder.simulation
    source_keys = getattr(source, "_user_input_keys", None)
    if source_keys is None:
        keys = {
            (name, branch_name, holder._storage_period(period))
            for branch_name, period in holder.get_known_branch_periods()
        }
        return keys, {}, True
    # Ask each tier: a cache in memory can hide an input on disk.
    keys = {
        key
        for key in source_keys
        if key[0] == name
        and any(
            _stored_as_input_in(holder, key[2], key[1], tier)
            for tier in ("memory", "disk")
        )
    }
    # Compare each model value with the stored input, not with what storage
    # returns first, which can be that cache.
    source_model_values = getattr(source, "_model_values", None) or {}
    model_values = {
        key: value
        for key, value in source_model_values.items()
        if key[0] == name
        and _is_model_value(source, key, get_stored_input(holder, key[2], key[1]))
    }
    return keys, model_values, False


def copy_other_populations(simulation, populations):
    """Return the populations ``simulation`` builds from: ``populations``,
    with a copy bound to ``simulation`` of each population and holder another
    simulation made. Also return, for each copied holder, what that
    simulation recorded of the inputs and model values it holds.

    Core installs the populations it is given and points each at the new
    simulation, but leaves each holder bound to the simulation that made it,
    and keeps the new simulation's record of the values they replace
    (policyengine-core#605). Two live simulations would then share holders,
    and the holder's records and storage settings would be those of one of
    them: an input either stores goes into that one's record, and the other
    neither records it nor recalculates what depends on it. So each
    simulation gets its own copy, as ``Simulation.clone`` makes, and the
    other simulation keeps its populations, values and records. A copy holds
    what the original held when the copy was made, and inputs either stores
    later do not reach the other. The copy shares each in-memory array with
    the original (``share_arrays``, see core's ``InMemoryStorage.clone``) only
    until ``keep_population_records`` has dropped the calculated ones and
    copied the rest. Values of a variable that ``simulation``'s tax-benefit
    system does not have are left out. Populations no simulation has taken yet
    (from ``instantiate_entities``) are installed as they are."""
    person_key = simulation.tax_benefit_system.person_entity.key
    copy_all = _made_elsewhere(simulation, populations[person_key].simulation)
    copied = {
        key
        for key, population in populations.items()
        if copy_all or _made_elsewhere(simulation, population.simulation)
    }
    # Read each record while the holder is bound to the simulation that
    # made it, before copying.
    records = {
        (key, name): _records_of(holder)
        for key, population in populations.items()
        for name, holder in population._holders.items()
        if key in copied or _made_elsewhere(simulation, holder.simulation)
    }
    result = dict(populations)
    if person_key in copied:
        result[person_key] = populations[person_key].clone(
            simulation, share_arrays=True
        )
    for key in copied - {person_key}:
        result[key] = populations[key].clone(
            simulation, result[person_key], share_arrays=True
        )
    for key in copied:
        _own_structure(result[key])
    adopted = []
    variables = simulation.tax_benefit_system.variables
    for (key, name), record in records.items():
        population = result[key]
        if name not in variables:
            # A reform removed it here. Loading data skips such a variable too.
            del population._holders[name]
            continue
        holder = population._holders[name]
        if key not in copied:
            holder = holder.clone(population, share_arrays=True)
            population._holders[name] = holder
        holder.simulation = simulation
        adopted.append((holder, *record))
    return result, adopted


def _own_structure(population) -> None:
    """Give a population made by ``clone`` its own copy of the identifiers and
    memberships, which core's ``clone`` shares. The identifiers can be a column
    of the dataset the original was built from."""
    for name in (
        "ids",
        "_members_entity_id",
        "_members_role",
        "_members_position",
        "_ordered_members_map",
    ):
        value = population.__dict__.get(name)
        if value is not None:
            setattr(population, name, value.copy())


def _own_arrays(holder) -> None:
    """Copy every array a holder made by ``clone`` still shares with the
    original. An original's array can in turn be a column of its dataset, so a
    change there would reach this holder too. Values on disk need no copy:
    core reads each into a new array, and writes over no file a clone reads."""
    storage = holder._memory_storage
    for key in storage._shared:
        if key in storage._arrays:
            storage._arrays[key] = storage._arrays[key].copy()
    storage.__dict__.pop("_shared", None)
    omissions = getattr(holder, "_split_omissions", None)
    if omissions:
        holder._split_omissions = {
            slot: missing.copy() for slot, missing in omissions.items()
        }
    september = getattr(holder, "_september_inputs", None)
    if september:
        holder._september_inputs = {
            slot: values.copy() for slot, values in september.items()
        }


def _match_storage(holder, simulation) -> None:
    """Give a copied holder the storage settings ``simulation`` gives the
    holders it makes (``Holder.__init__``), keeping what it stores: a holder
    copied from a simulation with another ``memory_config`` would otherwise
    read this simulation's missing one when it stores a value."""
    config = getattr(simulation, "memory_config", None)
    name = holder.variable.name
    on_disk = bool(config) and name not in config.priority_variables
    if on_disk and holder._disk_storage is None:
        holder._disk_storage = holder.create_disk_storage()
    holder._on_disk_storable = on_disk
    holder._do_not_store = bool(config) and name in config.variables_to_drop


def keep_population_records(simulation, adopted) -> None:
    """Keep ``simulation``'s records of inputs and model values for the values
    its populations hold, and only those, after ``copy_other_populations``.

    A copied holder brings each input and model value the simulation that
    made it recorded and it still stores, and drops every other value: that
    simulation may have calculated or carried it over before an input
    changed, or under another tax-benefit system, so this simulation
    calculates it again. A holder this simulation made keeps this
    simulation's records. Records of values the new populations do not hold
    go, as do the values. A holder copied from a simulation with no input
    record (core's legacy mode, where every stored value counts as an input)
    keeps every value it stores, with a record of each."""
    adopted_ids = {id(holder) for holder, *_ in adopted}
    own_names = {
        name
        for population in simulation.populations.values()
        for name, holder in population._holders.items()
        if holder.simulation is simulation and id(holder) not in adopted_ids
    }
    input_keys = getattr(simulation, "_user_input_keys", None)
    own_model_values = getattr(simulation, "_model_values", None) or {}
    kept_keys = {key for key in input_keys or () if key[0] in own_names}
    model_values = {
        key: value for key, value in own_model_values.items() if key[0] in own_names
    }
    for holder, keys, values, legacy in adopted:
        kept_keys.update(keys)
        model_values.update({key: value.copy() for key, value in values.items()})
    # Install new containers rather than edit the old ones, so that nothing
    # still holding an old one sees the change.
    if input_keys is not None:
        simulation._user_input_keys = kept_keys
    simulation._model_values = model_values
    for holder, keys, values, legacy in adopted:
        if not legacy:
            holder._drop_computed()
        _own_arrays(holder)
        _match_storage(holder, simulation)
    # Reinstall the observations once the new holders have their own records.
    for name, when, values in simulation.__dict__.pop("_pending_leave_inputs", ()):
        simulation.set_input(name, when, values)


def copy_model_values(simulation, clone) -> None:
    """Give a clone of ``simulation`` its own copy of the record, so that what
    either stores later does not change what the other reads as supplied."""
    model_values = getattr(simulation, "_model_values", None)
    if model_values is not None:
        clone._model_values = dict(model_values)
