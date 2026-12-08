# Standard library imports
import os
import copy
import warnings
from contextlib import contextmanager, nullcontext
from importlib.metadata import version
from typing import Any, Dict, Optional, Union, Type, List

# Third-party imports
import numpy as np
import pandas as pd

# PolicyEngine core imports
from policyengine_core.data import Dataset
from policyengine_core.enums import Enum as CoreEnum
from policyengine_core.periods import Period, period as period_
from policyengine_core.parameters import Parameter
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.simulations.simulation import (
    _uprating_index_value,
)
from policyengine_core.tools.hugging_face import download_huggingface_dataset
from policyengine_core.tracers import FullTracer, SimpleTracer

from policyengine_uk.utils.dated_reforms import read_parameter_changes
from policyengine_uk.utils.parameters import (
    check_parameter_not_removed,
    uk_fiscal_year_period,
)

# PolicyEngine UK imports
from policyengine_uk.data.dataset_schema import (
    UKMultiYearDataset,
    UKSingleYearDataset,
)
from policyengine_uk.utils.entity_ids import ENTITY_ID_VARIABLES, check_entity_ids
from policyengine_uk.utils.scenario import ConstructionReformState, Scenario
from policyengine_uk.data.economic_assumptions import (
    BEREAVEMENT_SPLIT_INPUTS,
    STORED_HOUSEHOLD_TOTALS,
    extend_single_year_dataset,
    reset_growthfactor_uprating,
    stored_total_uprating,
    uprating_input_fingerprint,
)
from policyengine_uk.data.dataset_sources import materialize_gcs_dataset_url
from policyengine_uk.data.core_route_checks import (
    check_identifiers,
    check_supplied_periods,
)
from policyengine_uk.data.energy_price_basis import core_dataset_energy_price_basis
from policyengine_uk.data.savings_income_projection import (
    SAVINGS_INCOME_PROJECTION_KEY,
    core_dataset_savings_income_projection,
    resolve_savings_income_projection,
)
from policyengine_uk.data.input_dataframe import (
    dataset_from_input_dataframe,
    hold_identifiers_in,
    with_identifiers_in_each_year,
)
from policyengine_uk.data.isa_income import (
    ISA_INCOME_CONTRACT_KEY,
    MISSING_CONTRACT,
    ISA_INTEREST,
    SAVINGS_INTEREST,
    TAX_FREE_INTEREST,
    contract_envelope,
    contracts_for_years,
    has_isa_interest_detail_input,
    latest_input,
    normalized_dataset,
    read_h5_contract,
    read_object_contract,
    resolve_contracts,
    simulation_contract,
)
from policyengine_uk.data.capital_gains_projection import (
    CapitalGainsProjection,
    CGT_INPUTS,
    CGT_DATASET_INPUTS,
    CGT_INDEX_PATH,
    UnusedCapitalGainsProjectionWarning,
    add_capital_gains_projection,
    capital_gains_application_metadata,
)
from policyengine_uk.utils.dependencies import get_variable_dependencies
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.input_dataframe_export import input_dataframe
from policyengine_uk.utils.measurement_branches import (
    drop_calculated_values,
    drop_calculated_years,
    retained_input_variables,
)
from policyengine_uk.utils.subsample import subsample_simulation
from policyengine_uk.utils.supplied_inputs import (
    SUPPLIED_INPUT_VARIABLES,
    copy_model_values,
    copy_other_populations,
    drop_missing_model_values,
    drop_missing_supplied_inputs,
    forget_replaced_model_values,
    keep_population_records,
    model_value_input_records,
)
from policyengine_uk.utils.stored_draws import (
    REGISTERED_DRAW_NAMES,
    STUDENT_LOAN_TAKE_UP,
    calculation,
    check_boolean_input,
    check_draw_answer,
    check_new_draw_input,
    check_option_request,
    input_source,
)
from policyengine_uk.reforms import create_structural_reforms_from_parameters
from policyengine_uk.parameters.gov.simulation.labour_supply_responses.aliases import (
    canonicalize_parameter_changes,
)

from .tax_benefit_system import (
    CountryTaxBenefitSystem,
    DEFAULT_DATASET_ENV_VAR,
    parameter_reads_calendar_years,
)


def _projects_data(situation, dataset) -> bool:
    """Whether building from this source projects a dataset's later years.

    ``extend_single_year_dataset`` projects a single-year dataset from the
    parameters: one read from a file or URL (including the default dataset),
    a ``UKSingleYearDataset`` or a policyengine-core ``Dataset``. A situation,
    a DataFrame and a multi-year dataset are taken as given.
    """
    if situation is not None:
        return False
    return not isinstance(dataset, (pd.DataFrame, UKMultiYearDataset))


def _scenario_assignments(scenario) -> list:
    """A scenario's statutory-timeline changes: ``parameter_changes``, then
    each of its ``dated_reforms``, in order."""
    assignments = []
    if scenario.parameter_changes:
        assignments += read_parameter_changes(
            _canonical_parameter_paths(scenario.parameter_changes),
            calendar_years=parameter_reads_calendar_years(),
        )
    assignments += scenario.dated_assignments(order_start=len(assignments))
    return assignments


def _canonical_parameter_paths(changes: dict) -> dict:
    """Changes keyed by canonical parameter paths (labour supply aliases)."""
    return canonicalize_parameter_changes(changes)


from microdf import MicroDataFrame


class _InputKeyLog(set):
    """A simulation's record of inputs stored by a reform or scenario modifier.

    policyengine-core records each input in the simulation's
    ``_user_input_keys`` as (variable, branch, period). ``Holder._set`` adds
    the key once it has stored the value, again when it replaces one, and on
    every route: ``Simulation.set_input``, ``Holder.set_input``, a
    ``set_input`` helper, another thread. A value core does not store adds
    no key: one ``Simulation.set_input`` gets for a period after the
    variable's end, one for a neutralized variable, or one for a sub-period
    that a ``set_input`` helper skips because it already holds an input.
    This set also adds each key to every set in ``logs``: one for each
    operation being applied to the simulation, the innermost last.

    A copy or pickle of it is a plain set, so a simulation deep-copied or
    pickled while an operation runs logs nothing. A shallow copy of the
    simulation shares its record, as it shares its holders.
    """

    def __init__(self, keys=(), logs: list = ()):
        super().__init__(keys)
        self.logs = logs

    def add(self, key) -> None:
        super().add(key)
        for log in self.logs:
            log.add(key)

    def __reduce__(self):
        return set, (list(self),)


# The logs (see _InputKeyLog) of the reforms or scenario modifiers running,
# by the id of the simulation they apply to, while they do.
# Kept outside the simulation, because core's clone copies its __dict__:
# a clone or branch made while a reform runs must not log for it.
_input_key_logs: Dict[int, list] = {}


# Simulation.calculate: a variable that is not a stored draw read in a
# simulation built from data.
_UNCHECKED = object()


# Cache for fully-loaded, uprated, enum-pre-encoded multi-year datasets keyed
# by URL and, when selected, the CGT projection fingerprint and runtime.
# Avoids repeating HDF5 reading (0.84s), uprating (0.69s) and enum
# encoding (0.67s) on every Simulation() call after the first.
_url_dataset_cache: dict = {}
# The uprating fingerprint of current law, for each CGT projection selection
# (None: no projection), computed once. Only datasets uprated under current
# law are cached: a simulation whose uprating inputs differ builds its own.
_current_law_uprating_fingerprints: dict = {}


def _current_law_uprating_fingerprint(capital_gains_projection) -> str:
    key = (
        None
        if capital_gains_projection is None
        else capital_gains_projection.fingerprint
    )
    if key not in _current_law_uprating_fingerprints:
        system = (
            CountryTaxBenefitSystem()
            if capital_gains_projection is None
            else CountryTaxBenefitSystem(
                capital_gains_projection=capital_gains_projection
            )
        )
        _current_law_uprating_fingerprints[key] = uprating_input_fingerprint(
            system.parameters
        )
    return _current_law_uprating_fingerprints[key]


def get_default_dataset_url() -> str:
    dataset_url = os.environ.get(DEFAULT_DATASET_ENV_VAR)
    if dataset_url:
        return dataset_url
    raise ValueError(
        "Simulation() requires an explicit dataset when no situation is provided. "
        f"Pass dataset=..., or set {DEFAULT_DATASET_ENV_VAR} to opt into a default dataset."
    )


def _pre_encode_enum_columns(
    dataset: UKMultiYearDataset, tbs: "CountryTaxBenefitSystem"
) -> None:
    """Convert string enum columns in a dataset to int16 in-place.

    Run once before caching; subsequent loads use encode()'s fast integer path.
    Also stores a mapping of column name -> possible_values on each
    UKSingleYearDataset so callers can decode back to strings when needed.
    """
    for year in dataset.years:
        single_year = dataset[year]
        enum_columns: dict = {}
        for table_name in single_year.table_names:
            table = getattr(single_year, f"_{table_name}")
            for col_name in list(table.columns):
                if col_name not in tbs.variables:
                    continue
                var_def = tbs.variables[col_name]
                if var_def.value_type != CoreEnum:
                    continue
                arr = table[col_name].values
                if not isinstance(arr, np.ndarray):
                    arr = np.asarray(arr, dtype=object)
                from microcosm.geo import GeographyConflictError
                from policyengine_uk.utils.oa_resolver import (
                    UK_GEOGRAPHY_CONSTRAINT_VARIABLES,
                    enum_array_to_names,
                )

                is_uk_geo_col = col_name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                if arr.dtype.kind in ("i", "u"):
                    n_members = len(var_def.possible_values._member_names_)
                    if arr.size > 0 and ((arr < 0).any() or (arr >= n_members).any()):
                        bad = arr[(arr < 0) | (arr >= n_members)].tolist()
                        err_cls = (
                            GeographyConflictError if is_uk_geo_col else ValueError
                        )
                        raise err_cls(
                            f"Invalid {var_def.possible_values.__name__} enum ordinal(s): "
                            f"{bad!r} (expected 0..{n_members - 1})."
                        )
                    # Already integer - record possible_values if not yet seen
                    enum_columns[col_name] = var_def.possible_values
                    continue
                if (is_uk_geo_col and arr.dtype.kind in ("b", "f")) or (
                    arr.dtype == object
                    and any(
                        (isinstance(v, (int, np.integer)) and not isinstance(v, bool))
                        or (
                            is_uk_geo_col
                            and isinstance(v, (bool, np.bool_, float, np.floating))
                        )
                        or hasattr(v, "name")
                        for v in arr.tolist()
                    )
                ):
                    arr = enum_array_to_names(
                        arr,
                        var_def.possible_values,
                        error_cls=GeographyConflictError
                        if is_uk_geo_col
                        else ValueError,
                    )

                def _is_missing_scalar(val) -> bool:
                    if val is None:
                        return True
                    if isinstance(val, (str, bytes)):
                        return False
                    try:
                        na = pd.isna(val)
                        return bool(na) if np.ndim(na) == 0 else False
                    except (TypeError, ValueError):
                        return False

                if (
                    col_name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                    and "UNKNOWN"
                    not in getattr(var_def.possible_values, "_member_map_", {})
                    and any(
                        _is_missing_scalar(v)
                        or (
                            (v.decode("utf-8") if isinstance(v, bytes) else str(v))
                            .strip()
                            .upper()
                            in ("", "UNKNOWN")
                        )
                        for v in arr.tolist()
                    )
                ):
                    norm_strs = []
                    for v in arr.tolist():
                        if _is_missing_scalar(v):
                            norm_strs.append("")
                        else:
                            s_v = (
                                v.decode("utf-8") if isinstance(v, bytes) else str(v)
                            ).strip()
                            norm_strs.append("" if s_v.upper() == "UNKNOWN" else s_v)
                    table[col_name] = np.array(norm_strs, dtype=object)
                    enum_columns[col_name] = var_def.possible_values
                    continue
                if (
                    col_name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                    and "UNKNOWN"
                    in getattr(var_def.possible_values, "_member_map_", {})
                ):
                    if any(
                        _is_missing_scalar(v)
                        or (
                            (
                                v.decode("utf-8") if isinstance(v, bytes) else str(v)
                            ).strip()
                            == ""
                        )
                        for v in arr.tolist()
                    ):
                        arr = np.array(
                            [
                                "UNKNOWN"
                                if (
                                    _is_missing_scalar(v)
                                    or (
                                        (
                                            v.decode("utf-8")
                                            if isinstance(v, bytes)
                                            else str(v)
                                        ).strip()
                                        == ""
                                    )
                                )
                                else (
                                    v.decode("utf-8")
                                    if isinstance(v, bytes)
                                    else str(v)
                                ).strip()
                                for v in arr.tolist()
                            ],
                            dtype=object,
                        )
                if col_name in (
                    "region",
                    "country",
                    "local_authority",
                    "brma",
                ) and arr.dtype.kind in ("O", "U", "S"):
                    from policyengine_uk.utils.oa_resolver import (
                        canonicalize_uk_enum_name,
                    )

                    member_map = getattr(var_def.possible_values, "_member_map_", {})
                    row_has_auth_oa: list[bool] = [False] * len(arr)
                    if "oa_code" in table.columns:
                        for row_idx_oa, raw_oa_v in enumerate(
                            table["oa_code"].to_numpy().tolist()[: len(arr)]
                        ):
                            oa_s = (
                                raw_oa_v.decode("utf-8")
                                if isinstance(raw_oa_v, bytes)
                                else ("" if pd.isna(raw_oa_v) else str(raw_oa_v))
                            ).strip()
                            if oa_s and oa_s.upper() != "UNKNOWN":
                                row_has_auth_oa[row_idx_oa] = True
                    canon_vals = []
                    for row_idx_v, v in enumerate(arr.tolist()):
                        c_val = canonicalize_uk_enum_name(
                            var_def.possible_values,
                            v.decode("utf-8") if isinstance(v, bytes) else str(v),
                        )
                        if (
                            c_val not in member_map
                            and row_idx_v < len(row_has_auth_oa)
                            and row_has_auth_oa[row_idx_v]
                            and "UNKNOWN" in member_map
                        ):
                            c_val = "UNKNOWN"
                        canon_vals.append(c_val)
                    arr = np.array(canon_vals, dtype=object)
                try:
                    encoded = var_def.possible_values.encode(arr)
                except ValueError as exc:
                    if is_uk_geo_col:
                        raise GeographyConflictError(str(exc)) from exc
                    raise
                table[col_name] = encoded.view(np.ndarray).astype(np.int16)
                enum_columns[col_name] = var_def.possible_values
        single_year._enum_columns = enum_columns


class Simulation(CoreSimulation):
    """UK-specific simulation class for calculating tax and benefit outcomes.

    Extends the core simulation functionality with UK-specific features
    and data handling capabilities.
    """

    default_input_period: int = 2025
    default_calculation_period: int = 2025
    baseline: "Simulation"

    calculated_periods: List[str] = []
    _variable_dependencies: Dict[str, List[str]] = None
    dataset = None
    # True when built from survey or other microdata rather than a situation
    # dictionary. Variables that impute unobserved detail across a population
    # (such as months_since_last_birthday) read it through
    # utils.data_source.built_from_data; unlike the sum of weights, it stays
    # true for a region or constituency filtered from the data. The builders
    # set it, so rebuilding a simulation in place keeps it right.
    built_from_dataset: bool = False
    # True when part of the scenario is applied before data load, so the
    # parameters the data is built with may not be current law's. Such a
    # simulation neither reads nor writes the URL dataset cache.
    _scenario_before_data_load: bool = False

    def __init__(
        self,
        scenario: Optional[Scenario] = None,
        situation: Optional[Dict] = None,
        dataset: Optional[
            Union[
                pd.DataFrame,
                str,
                os.PathLike,
                UKSingleYearDataset,
                UKMultiYearDataset,
            ]
        ] = None,
        trace: bool = False,
        reform: Dict | Type[Reform] | tuple = None,
        capital_gains_projection: CapitalGainsProjection | None = None,
    ):
        """Initialize a UK simulation.

        Args:
            scenario: A Scenario object defining a modification to the simulation
            situation: A dictionary describing the situation to simulate
            dataset: Data source - can be DataFrame, URL string, or Dataset object
            trace: Whether to enable detailed tracing of calculations
            reform: A parameter-change dict, a structural Reform class, or
                a tuple of these applied in order (see Scenario.from_reform)
            capital_gains_projection: Optional common baseline gains projection,
                shared with the reform's baseline. Omit to retain GDP per capita.
        """
        self._defer_uc_health_warning = True
        self._cgt_input_provenance = {}
        self._cgt_defaulted_periods = set()
        self._cgt_calculation_depth = 0
        self._external_input_change_pending = False
        self._cgt_operation_inputs = set()
        self._cgt_warned_unused = False
        self._cgt_warning_enabled = False
        # Initialize tax-benefit rules
        self.tax_benefit_system = (
            CountryTaxBenefitSystem()
            if capital_gains_projection is None
            else CountryTaxBenefitSystem(
                capital_gains_projection=capital_gains_projection
            )
        )

        # Migrate Reform to Scenario

        if reform is not None:
            scenario = Scenario.from_reform(reform)
        # Only a construction-time reference: preserve the existing reading
        # of this scenario's single-day leftovers while rejecting unreadable
        # overrides from a user modifier's separate from_reform call.
        self._building_dated_reforms = scenario.dated_reforms if scenario else None
        self._construction_reform_state = None

        self.branch_name = "default"
        self.invalidated_caches = set()
        self.debug: bool = False
        self.trace: bool = trace
        self.tracer: SimpleTracer = SimpleTracer() if not trace else FullTracer()
        self.opt_out_cache: bool = False
        self.max_spiral_loops: int = 10
        self.memory_config = None
        self._data_storage_dir: Optional[str] = None
        self.disable_economic_assumptions: bool = False

        self.branches: Dict[str, Simulation] = {}

        # What the scenario applies before the data is built and after it. A
        # scenario is one or the other; a sum of scenarios applied at
        # different times runs each part's modifier at the part's own time.
        before_data_load, after_data_load = (
            scenario.parts_by_data_load() if scenario is not None else (None, None)
        )
        self._scenario_before_data_load = before_data_load is not None

        # A scenario's parameter changes rebuild the parameters from the
        # statutory tree, so they come before its modifier, whose edits a
        # rebuild would discard. A sum's parameter changes all come with its
        # before-load part. Without one, they come before the data is built
        # when they change what the dataset's uprating reads (a growth rate,
        # say), so the data's projected years follow them; otherwise just
        # after.
        after_parameters_before_data = (
            before_data_load is None
            and after_data_load is not None
            and _projects_data(situation, dataset)
            and self._scenario_changes_uprating_inputs(after_data_load)
        )
        if before_data_load is not None:
            self.apply_scenario_parameters(before_data_load)
            self._construction_reform_state = ConstructionReformState(self)
            if before_data_load.simulation_modifier is not None:
                before_data_load.simulation_modifier(self)
            self._construction_reform_state.observe_user_edits(self)
        elif after_parameters_before_data:
            self.apply_scenario_parameters(after_data_load)
        self._refresh_capital_gains_projection()
        # Build simulation from appropriate source
        if situation is not None:
            self.build_from_situation(situation)
        elif isinstance(dataset, (str, os.PathLike)):
            self.build_from_dataset_source(dataset)
        elif isinstance(dataset, pd.DataFrame):
            self.build_from_dataframe(dataset)
        elif isinstance(dataset, Dataset):
            self.build_from_dataset(dataset)
        elif isinstance(dataset, UKSingleYearDataset):
            self.build_from_single_year_dataset(dataset)
        elif isinstance(dataset, UKMultiYearDataset):
            self.build_from_multi_year_dataset(dataset)
        elif dataset is None:
            self.build_from_dataset_source(get_default_dataset_url())
        else:
            raise ValueError(f"Unsupported dataset type: {dataset.__class__}")

        # Parameter changes that leave the data's uprating alone come here,
        # before the steps below that read the parameters: the Universal
        # Credit rebalancing inputs and the structural reforms switched on by
        # parameters. Changes a scenario's modifier makes after data load
        # (including single-day reform-dict keys) leave the data as built.
        if after_data_load is not None and not after_parameters_before_data:
            self.apply_scenario_parameters(after_data_load)
        if self._construction_reform_state is None and self._building_dated_reforms:
            self._construction_reform_state = ConstructionReformState(self)

        # Universal Credit reform (July 2025). Needs closer integration in the baseline,
        # but adding here for ease of toggling on/off via the 'active' parameter.
        from policyengine_uk.scenarios import universal_credit_july_2025_reform

        universal_credit_july_2025_reform.simulation_modifier(self)

        # Apply structural modifiers

        self.tax_benefit_system.reset_parameter_caches()

        # Apply structural reforms based on parameters. Core applies a reform
        # to the tax-benefit system, so reforms that set inputs (such as
        # disable_simulated_benefits and adjust_budgets) reach the simulation
        # through it. Core's own constructor sets this link; this one does not
        # call it, so set it here (apply_reform also sets it for each reform).
        self.tax_benefit_system.simulation = self
        structural_reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters,
            period_(self.default_input_period),
        )
        if structural_reform is not None:
            self.apply_reform(structural_reform)

        self.move_values("capital_gains", "capital_gains_before_response")
        self.move_values("employment_income", "employment_income_before_lsr")
        self.move_values(
            "employee_pension_contributions",
            "employee_pension_contributions_reported",
        )
        # Dataset totals must not mask journey-based fare policy formulas.
        # The reported amount remains available for legacy data and Wales.
        self.move_values("bus_fare_spending", "bus_fare_spending_reported")

        self.input_variables = self.get_known_variables()

        if scenario is not None:
            self.baseline = Simulation(
                scenario=None,
                situation=situation,
                dataset=dataset,
                trace=trace,
                capital_gains_projection=capital_gains_projection,
            )
        else:
            # Finish framework input invalidation before copying the baseline.
            if self._external_input_change_pending:
                drop_calculated_values(self)
                self._external_input_change_pending = False
            self.baseline = self.clone()
        # Whether this simulation may differ from its baseline: it was built
        # with a reform, whose baseline is a separate current-law simulation,
        # or was changed after it was built (apply_reform,
        # drop_computed_arrays), when its baseline is the copy made here.
        # Branches copy it.
        self.changed_from_baseline = scenario is not None
        self.baseline.changed_from_baseline = False
        self.baseline._cgt_warning_enabled = False
        self.baseline._defer_uc_health_warning = False
        self.baseline._building_dated_reforms = None
        self.baseline._construction_reform_state = None

        self.calculated_periods = []

        if after_data_load is not None:
            if self._construction_reform_state is not None:
                self._construction_reform_state.refresh_framework(self)
            if after_data_load.simulation_modifier is not None:
                with self._preserve_stored_inputs():
                    after_data_load.simulation_modifier(self)
                drop_calculated_values(self)
                self._external_input_change_pending = False
        self._refresh_capital_gains_projection()
        self._capture_cgt_supplied_inputs()
        self._cgt_warning_enabled = True
        from policyengine_uk.scenarios.uc_reform import warn_shadowed_lcwra_reform

        self._defer_uc_health_warning = False
        self._building_dated_reforms = None
        self._construction_reform_state = None
        warn_shadowed_lcwra_reform(self)

    def _refresh_capital_gains_projection(self) -> None:
        projection = self.tax_benefit_system.capital_gains_projection
        if self.disable_economic_assumptions and projection is not None:
            raise ValueError(
                "An explicit capital gains projection cannot be combined with "
                "no_economic_assumptions. Omit the projection to freeze economic assumptions."
            )
        # Scenario modifiers may edit growth or generated indices after the
        # normal processing, including plain-dict Reform overrides.
        add_capital_gains_projection(self.tax_benefit_system.parameters, projection)
        self.tax_benefit_system.reset_parameter_caches()

    @contextmanager
    def _record_stored_inputs(self):
        """Record actual stores, including overwrites and custom input routes."""
        logs = _input_key_logs.setdefault(id(self), [])
        stored = set()
        logs.append(stored)
        self._user_input_keys = getattr(self, "_user_input_keys", None) or set()
        try:
            yield stored
        finally:
            logs.pop()
            if not logs:
                del _input_key_logs[id(self)]
            # A plain set again, unless an enclosing operation is still logging.
            self._user_input_keys = set(self._user_input_keys)

    @contextmanager
    def _preserve_stored_inputs(self):
        """Name inputs an operation stores and retains, for later resets."""
        with self._record_stored_inputs() as stored:
            yield
        # Preserve the existing construction/reform input-name contract.
        # Later direct stores are also retained by retained_input_variables;
        # calculated values do not become inputs. An operation that raises
        # names nothing it stored itself (a reform it applied first has named
        # its own). Assign a new list: a clone or branch shares its parent's.
        input_variables = getattr(self, "input_variables", None)
        if input_variables is not None:
            branches = set(self._get_visible_branch_names())
            supplied = {
                name
                for name, branch, _ in stored & self._user_input_keys
                if branch in branches
            }
            added = sorted(supplied - set(input_variables))
            if added:
                self.input_variables = list(input_variables) + added

    def apply_reform(self, reform: dict | tuple | Type[Reform]) -> None:
        """Apply a runtime reform while keeping generated CGT assumptions coherent."""
        # Reforms that set inputs (disable_simulated_benefits, adjust_budgets)
        # reach the simulation through its tax-benefit system's link. A clone
        # or branch may share its parent's system, so link the system to this
        # simulation while the reform is applied, then restore the link.
        system = self.tax_benefit_system
        linked = getattr(system, "simulation", None)
        system.simulation = self
        try:
            with self._preserve_stored_inputs():
                super().apply_reform(reform)
                self._refresh_capital_gains_projection()
        finally:
            if linked is not None:
                system.simulation = linked
        # A reform applied to a built simulation changes it from its baseline.
        if getattr(self, "baseline", None) is not None:
            self.changed_from_baseline = True

    def drop_computed_arrays(self) -> int:
        """Drop every calculated value, as core does, and mark a built
        simulation as changed from its baseline: core advises the drop after
        a change to a simulation's parameters, and policyengine.py drops
        after each step that changes a built simulation (its _apply_step)."""
        dropped = super().drop_computed_arrays()
        if getattr(self, "baseline", None) is not None:
            self.changed_from_baseline = True
        return dropped

    @property
    def _user_input_keys(self) -> set:
        # policyengine-core's record of the simulation's inputs, kept in
        # __dict__ as core keeps it. While a reform or scenario modifier runs on
        # this simulation, a set assigned here becomes a log (see
        # _InputKeyLog), so a record core replaces mid-reform still logs: a
        # branch's, when an operation on its parent rebuilds it, or one
        # rebuilt when the system is rebound.
        try:
            return self.__dict__["_user_input_keys"]
        except KeyError:
            raise AttributeError("_user_input_keys") from None

    @_user_input_keys.setter
    def _user_input_keys(self, keys) -> None:
        logs = _input_key_logs.get(id(self))
        if logs and keys is not None:
            keys = _InputKeyLog(keys, logs)
        self.__dict__["_user_input_keys"] = keys

    @_user_input_keys.deleter
    def _user_input_keys(self) -> None:
        try:
            del self.__dict__["_user_input_keys"]
        except KeyError:
            raise AttributeError("_user_input_keys") from None

    def delete_arrays(self, variable: str, period: Period = None) -> None:
        super().delete_arrays(variable, period)
        # From policyengine-core 3.32.27 (policyengine-core#561) the deletion
        # forgets the input records of the values it removes, but not records
        # that a population rebuild left with no stored value
        # (policyengine-core#605). Drop those too, before carry-over can refill
        # the period and input export would count the refill as an input.
        # Inspect storage after core's deletion to honour period containment
        # and the current branch, ancestor branches and default branch.
        drop_missing_supplied_inputs(self, variable)
        # A value stored later in a period whose model value (set_model_value)
        # is gone is supplied, even one equal to the deleted value.
        drop_missing_model_values(self, variable)
        if variable in CGT_DATASET_INPUTS:
            records = getattr(self, "_cgt_input_provenance", {}).get(variable, {})
            holder = self.get_holder(variable)
            for recorded_period in list(records):
                if holder.get_array(period_(recorded_period), self.branch_name) is None:
                    del records[recorded_period]

    def build_from_populations(self, populations) -> None:
        # Take a copy of what another simulation made, so that neither changes
        # the other's values or records.
        populations, adopted = copy_other_populations(self, populations)
        super().build_from_populations(populations)
        # Formulas read the fast cache, so drop what it holds for the replaced
        # populations, as _start_new_population does.
        if getattr(self, "_fast_cache", None) is not None:
            self._fast_cache = {}
        # Keep the records of inputs and model values (set_model_value) of
        # the values the new populations hold, and only those: an equal value
        # a rebuild stores later (from a situation or a frame) is supplied.
        keep_population_records(self, adopted)

    def set_input(self, variable_name: str, period: Period, value) -> None:
        if variable_name in REGISTERED_DRAW_NAMES:
            # Before core stores anything: never during a calculation, and
            # never over a value calculated from an earlier state.
            check_new_draw_input(self, variable_name)
        elif variable_name == STUDENT_LOAN_TAKE_UP:
            # Before core casts the values: a missing value would load as True.
            check_boolean_input(variable_name, value)
        # What is set here is supplied, even a value equal to the model's own,
        # so forget the model value (set_model_value) of each period the call
        # stores a value for, and only those. set_model_value records its
        # value as the model's after this call.
        records = model_value_input_records(self, variable_name)
        # This depth covers every calculate call, including nongains
        # variables. A formula can write to a new branch whose own depth is
        # zero while an ancestor is calculating. Core already invalidates
        # that branch's affected dependencies; keep its unrelated caches.
        # Direct edits with every ancestor idle must refresh dependent values
        # before the next outermost calculation.
        calculation = self
        while calculation is not None and not getattr(
            calculation, "_cgt_calculation_depth", 0
        ):
            calculation = getattr(calculation, "parent_branch", None)
        external = (
            getattr(self, "input_variables", None) is not None
            and calculation is None
            and not getattr(self, "_loading_dataset", False)
        )
        from policyengine_uk.utils.oa_resolver import (
            normalize_nullable_uk_geo_input,
        )

        value = normalize_nullable_uk_geo_input(variable_name, value)
        prepared_geo = None
        skip_raw_super_set = False
        if external:
            from policyengine_uk.utils.oa_resolver import (
                UK_REDUNDANT_DERIVED_INPUTS,
                prepare_post_init_geography_input,
            )

            prepared_geo = prepare_post_init_geography_input(
                self, variable_name, period, value
            )
            if (
                prepared_geo is not None
                and variable_name in UK_REDUNDANT_DERIVED_INPUTS
            ):
                skip_raw_super_set = True
        stored = set()
        try:
            recording = (
                self._record_stored_inputs() if external else nullcontext(stored)
            )
            with recording as stored:
                if not skip_raw_super_set:
                    super().set_input(variable_name, period, value)
        finally:
            forget_replaced_model_values(self, variable_name, records)
            if external and stored:
                self._external_input_change_pending = True
        # Inputs do not carry back, so give the simulation its identifiers
        # for the year the input starts in if it holds them only for later
        # years. See ``policyengine_uk.data.input_dataframe.hold_identifiers_in``.
        hold_identifiers_in(self, variable_name, period)
        if variable_name in CGT_DATASET_INPUTS:
            self._capture_cgt_supplied_inputs(variable_name, replace_period=period)
        if prepared_geo is not None:
            from policyengine_uk.utils.oa_resolver import (
                apply_post_init_geography_input,
            )

            apply_post_init_geography_input(self, super().set_input, prepared_geo)

    def clone(self, *args, **kwargs) -> "Simulation":
        clone = super().clone(*args, **kwargs)
        clone._construction_reform_state = copy.deepcopy(
            getattr(self, "_construction_reform_state", None)
        )
        copy_model_values(self, clone)
        clone._cgt_input_provenance = copy.deepcopy(
            getattr(self, "_cgt_input_provenance", {})
        )
        clone._cgt_calculation_depth = 0
        clone._cgt_operation_inputs = set()
        clone._cgt_defaulted_periods = set(getattr(self, "_cgt_defaulted_periods", ()))
        clone._isa_income_contracts = copy.deepcopy(
            getattr(self, "_isa_income_contracts", {})
        )
        clone._savings_income_projection = getattr(
            self, "_savings_income_projection", None
        )
        return clone

    def _isa_latest_input(self, name, period, *, earlier=False):
        return latest_input(self, name, period, earlier=earlier)

    def has_isa_interest_detail_input(self, period) -> bool:
        """Whether this branch supplies an applicable ISA cash-interest detail.

        Computed caches are excluded, as in Core's carry-over input rule. A
        future detail cannot change an earlier year's aggregate.
        """
        return has_isa_interest_detail_input(self, period)

    def _isa_stored_exemption(self, period):
        # Core can store a rolling year or a longer YEAR input as given. The
        # latter carries its whole amount into a queried year; it is not a
        # sum of calendar-year flows. Use the same first definition-year
        # anchor when translating that stored amount in either direction.
        return self.calculate(TAX_FREE_INTEREST, period_(period).start.period("year"))

    def _record_derived(self, variable_name):
        # The value depends on which other periods hold inputs, as an uprated
        # one does in Core, so an input set for any period can change it.
        history = getattr(self, "_get_store_history", None)
        if callable(history):
            # Store-history tracking is available in newer Core releases;
            # the declared minimum already caches formula results without it.
            from policyengine_core.data_storage.store_history import (
                next_sequence_number,
            )

            history().record_derived(variable_name, next_sequence_number())

    def _index_growth(self, index_name, source, period):
        # Core's uprating factor: the ratio of the index at the two starts,
        # or 1 where the index has no value or is zero at the source.
        if index_name is None:
            return 1
        index = self.tax_benefit_system.parameters.get_child(index_name)
        source_index = _uprating_index_value(index, source.start)
        target_index = _uprating_index_value(index, period.start)
        return (
            target_index / source_index
            if source_index not in (None, 0) and target_index is not None
            else 1
        )

    def _latest_source(self, name, period):
        source = self._isa_latest_input(name, period, earlier=True)
        if source is None:
            # Core first uprates strictly earlier annual inputs, then carries
            # an input starting on the query date if there was none earlier.
            source = self._isa_latest_input(name, period)
        return source

    def _abolished(self, name, period) -> bool:
        # Core's own test for gov.abolitions, which a reform may supply and
        # the baseline does not: without the node, nothing is abolished.
        try:
            return bool(self.tax_benefit_system.parameters(period).gov.abolitions[name])
        except Exception:
            return False

    def _carries_over(self, variable) -> bool:
        # Core's own test for carrying over an input with no index.
        return (
            self.tax_benefit_system.auto_carry_over_input_variables
            and variable.calculate_output is None
        )

    def _stands_for_stored_parts(self, variable, period) -> bool:
        # A stored total means the sum of the parts STORED_HOUSEHOLD_TOTALS
        # names for it, each a plain input. Grow it only while the variable
        # still sums exactly those parts, each once, with nothing subtracted,
        # and each part still reads its inputs: the total's own period, a
        # float Core doesn't round, no computation prerequisite, no formula,
        # sum or subtraction for this period, no defined_for mask, not
        # neutralized or abolished, and an index or Core's carry-over to bring
        # an earlier input forward. Anything a reform changes there leaves the
        # total to Core, as in data with no stored total.
        parts = STORED_HOUSEHOLD_TOTALS.get(variable.name)
        if (
            parts is None
            or not built_from_data(self)
            or variable.get_formula(period) is not None
            or variable.subtracts
            or sorted(variable.adds or ()) != sorted(parts)
        ):
            return False
        for name in parts:
            part = self.tax_benefit_system.variables.get(name)
            if (
                part is None
                or part.definition_period != variable.definition_period
                or part.value_type is not float
                or part.requires_computation_after
                or part.get_formula(period) is not None
                or part.adds
                or part.subtracts
                or part.defined_for is not None
                or part.is_neutralized
                or self._abolished(name, period)
                or not (part.uprating is not None or self._carries_over(part))
            ):
                return False
        return True

    def _stored_household_total(self, variable, period):
        # A dataset that stores a household total keeps it, projected like
        # its parts, in every year (#2740). Core serves the stored total for
        # each year the data hold. For a later year it runs the variable's
        # sum of person balances, which such data need not hold, so grow the
        # latest stored total instead, as Core grows an input with `uprating`.
        # Which years hold the total or its parts decides the result.
        if not self._stands_for_stored_parts(variable, period):
            return None
        self._record_derived(variable.name)
        source = self._latest_source(variable.name, period)
        if source is None:
            return None
        for part in variable.adds:
            part_source = self._isa_latest_input(part, period)
            if part_source is None:
                continue
            native = self.tax_benefit_system.variables[part].definition_period
            if part_source.start > source.start or part_source.unit != native:
                # Person balances stored for a later year than the total give
                # the newer observation, and Core doesn't uprate a balance
                # stored in another unit, so their sum stands.
                return None
        try:
            index_name = stored_total_uprating(self.tax_benefit_system, variable.name)
        except ValueError:
            # Parts that grow by different indices give the total no index of
            # its own, so their sum stands.
            return None
        # The grown total reads none of the parts, so record them: a part
        # input that a branch sets later for a later year then replaces it.
        for part in variable.adds:
            self._record_derived(part)
        stored = self.get_holder(variable.name).get_array(source, self.branch_name)
        return stored * self._index_growth(index_name, source, period)

    def _run_formula(self, variable, population, period):
        if variable.name in STORED_HOUSEHOLD_TOTALS:
            stored = self._stored_household_total(variable, period)
            if stored is not None:
                return stored
        result = super()._run_formula(variable, population, period)
        if (
            result is not None
            or variable.name != SAVINGS_INTEREST
            or period.unit != "year"
            or simulation_contract(self, period.start.year)["projection"]
            != "legacy_gross"
        ):
            return result

        # This is fallback, after Core's explicit input/abolition checks and
        # policy formulas. Preserve the old gross history even past the last
        # materialized dataset year; new additive records use Core normally.
        self._record_derived(variable.name)
        source = self._latest_source(variable.name, period)
        holder = self.get_holder(variable.name)
        if source is None:
            gross = holder.default_array()
        else:
            gross = holder.get_array(source, self.branch_name)
            if (
                simulation_contract(self, source.start.year)["representation"]
                == "additive"
            ):
                gross = gross + self._isa_stored_exemption(source)
            gross = gross * self._index_growth(variable.uprating, source, period)
        return gross - self.calculate(TAX_FREE_INTEREST, period)

    @staticmethod
    def _cgt_supplied_record() -> dict:
        return {
            "status": "supplied",
            "method": "supplied_input",
            "source_period": None,
            "projection_fingerprint": None,
        }

    def _capture_cgt_supplied_inputs(
        self, variable_name: str = None, replace_period=None
    ) -> None:
        # Situation builders may write directly through Holder.set_input.
        if not hasattr(self, "populations"):
            return
        provenance = self._cgt_input_provenance
        variables = (variable_name,) if variable_name else CGT_DATASET_INPUTS
        replacement = period_(replace_period) if replace_period is not None else None
        for variable in variables:
            holder = self.get_holder(variable)
            records = provenance.setdefault(variable, {})
            for input_period in holder.get_input_periods(self.branch_name):
                key = str(input_period)
                if key not in records or input_period == replacement:
                    records[key] = self._cgt_supplied_record()

    def _cgt_present_provenance(self) -> dict:
        if not hasattr(self, "populations"):
            return {}
        records = {
            variable: {
                period: record
                for period, record in records.items()
                if self.get_holder(variable).get_array(
                    period_(period), self.branch_name
                )
                is not None
            }
            for variable, records in self._cgt_input_provenance.items()
        }
        # Neutralization returns a default before Core reads or caches arrays.
        # Keep the loaded origin separately so undoing it cannot erase history.
        for variable, period in self._cgt_defaulted_periods:
            if self._cgt_is_neutralized(variable, period_(period)):
                records.setdefault(variable, {})[period] = self._cgt_default_record()
        return records

    @staticmethod
    def _cgt_default_record() -> dict:
        return {
            "status": "default",
            "method": "default",
            "source_period": None,
            "projection_fingerprint": None,
        }

    def _cgt_is_neutralized(self, variable_name: str, period: Period) -> bool:
        variable = self.tax_benefit_system.get_variable(variable_name)
        if variable.is_neutralized:
            return True
        try:
            return bool(
                self.tax_benefit_system.parameters(period).gov.abolitions[variable_name]
            )
        except (AttributeError, KeyError):
            return False

    def _cgt_projected_record(self, method: str, source_period) -> dict:
        projection = self.tax_benefit_system.parameters.get_child(
            CGT_INDEX_PATH
        ).metadata["projection"]
        return {
            "status": "projected",
            "method": method,
            "source_period": str(source_period),
            "projection_fingerprint": projection.get("fingerprint"),
            "projection_name": projection["name"],
        }

    def _extend_dataset_with_cgt_provenance(self, dataset):
        """Retain the origin of inputs materialised by this loader only."""
        source_year = int(dataset.time_period)
        variables = [v for v in CGT_DATASET_INPUTS if v in dataset.person.columns]
        extended = extend_single_year_dataset(
            dataset, self.tax_benefit_system.parameters
        )
        # This private, in-memory annotation travels with the URL-cache value.
        # External multi-year files have no certified projection history.
        extended._cgt_extension_provenance = {
            variable: {
                str(year): self._cgt_projected_record("dataset_extension", year - 1)
                for year in extended.years
                if year > source_year
            }
            for variable in variables
        }
        return extended

    def _restore_cgt_extension_provenance(self, dataset) -> None:
        for variable, records in getattr(
            dataset, "_cgt_extension_provenance", {}
        ).items():
            restored = copy.deepcopy(records)
            if self.disable_economic_assumptions:
                # The loader reset these amounts to their base-year values.
                restored = {
                    period: {
                        "status": "unknown",
                        "method": "model_calculation",
                        "source_period": None,
                        "projection_fingerprint": None,
                    }
                    for period in restored
                }
            self._cgt_input_provenance.setdefault(variable, {}).update(restored)

    def _cgt_calculation_record(
        self, variable_name: str, period: Period, neutralized: bool = False
    ) -> dict:
        """Describe ordinary annual input uprating without inferring external history."""
        if neutralized:
            return self._cgt_default_record()
        holder = self.get_holder(variable_name)
        stored = holder.get_array(period, self.branch_name)
        record = self._cgt_input_provenance.get(variable_name, {}).get(str(period))
        if stored is not None and record is not None:
            return record
        inputs = [
            p
            for p in holder.get_input_periods(self.branch_name)
            if holder.get_array(p, self.branch_name) is not None
        ]
        if stored is not None and period in inputs:
            return self._cgt_supplied_record()
        unknown = {
            "status": "unknown",
            "method": "model_calculation",
            "source_period": None,
            "projection_fingerprint": None,
        }
        variable = holder.variable
        if (
            period.unit != "year"
            or period.size != 1
            or variable.defined_for is not None
            or variable.get_formula(period.start) is not None
            or variable.uprating != CGT_INDEX_PATH
        ):
            return unknown
        earlier = [p for p in inputs if p.unit == "year" and p.start < period.start]
        if earlier and not variable.is_neutralized:
            # Core breaks same-start ties by period end. Avoid certifying the
            # less common multi-year input route as ordinary annual uprating.
            source = max(earlier, key=lambda p: (p.start, p.stop))
            if source.size != 1:
                return unknown
            return self._cgt_projected_record("input_uprating", source)
        if inputs and not variable.is_neutralized:
            # Non-annual carry-over, or another route outside this contract.
            if any(p.start <= period.start for p in inputs):
                return unknown
        return self._cgt_default_record()

    def _warn_unused_cgt_projection(self, period: Period) -> None:
        projection = self.tax_benefit_system.capital_gains_projection
        if (
            not self._cgt_warning_enabled
            or self._cgt_warned_unused
            or self.branch_name != "default"
            or projection is None
            or period.start.year <= projection.base_year
        ):
            return
        records = self._cgt_present_provenance()
        covered = {
            variable: records.get(variable, {}).get(str(period))
            for variable in CGT_INPUTS
        }
        if any(
            record and record["status"] == "projected" for record in covered.values()
        ):
            return
        supplied = [
            variable
            for variable, record in covered.items()
            if record
            and record["status"] == "supplied"
            and (variable, str(period)) in self._cgt_operation_inputs
        ]
        if supplied:
            self._cgt_warned_unused = True
            warnings.warn(
                f"Capital gains projection {projection.name!r} was not applied to "
                f"the supplied CGT inputs for {period}: {', '.join(supplied)}. "
                "Their values remain authoritative; their historical projection "
                "is unknown. Inspect capital_gains_projection_metadata['application'] "
                "for loaded and calculated coverage.",
                UnusedCapitalGainsProjectionWarning,
                stacklevel=3,
            )

    @property
    def capital_gains_projection_metadata(self) -> dict:
        """Projection and runtime provenance for output metadata/cache fingerprints.

        Callers must additionally record dataset identity and the policy scenario.
        Pre-materialised annual inputs remain authoritative over these assumptions.
        """
        parameter = self.tax_benefit_system.parameters.get_child(CGT_INDEX_PATH)
        return {
            **copy.deepcopy(parameter.metadata["projection"]),
            "policyengine_uk_version": version("policyengine-uk"),
            "policyengine_core_version": version("policyengine-core"),
            "configuration_scope": "configured_assumptions",
            "application": capital_gains_application_metadata(
                self._cgt_present_provenance()
            ),
        }

    def _dataset_cache_key(self, source: str):
        """The URL dataset cache key for a source, or None not to cache.

        A cached dataset is already projected to later years, so it is shared
        only between simulations that project it identically: none with a
        scenario applied before data load (whose modifier can change how the
        data is read, as a structural reform re-ordering an enum does), and
        only those whose uprating inputs are current law's. A simulation with
        changed inputs (a macro scenario, ``no_economic_assumptions``, or a
        reform that changes them) neither reads nor writes the cache.
        """
        if self._scenario_before_data_load:
            return None
        system = self.tax_benefit_system
        if uprating_input_fingerprint(
            system.parameters
        ) != _current_law_uprating_fingerprint(system.capital_gains_projection):
            return None
        if system.capital_gains_projection is None:
            return source
        metadata = self.capital_gains_projection_metadata
        return (
            source,
            metadata["fingerprint"],
            metadata["policyengine_uk_version"],
            metadata["policyengine_core_version"],
        )

    def reset_calculations(self):
        retained = retained_input_variables(self)
        self._external_input_change_pending = False
        for variable in self.tax_benefit_system.variables:
            if variable not in retained:
                self.delete_arrays(variable)
        drop_calculated_years(
            self, retained.intersection(self.tax_benefit_system.variables)
        )

    def get_known_variables(self):
        variables = []
        for variable in self.tax_benefit_system.variables:
            if len(self.get_holder(variable).get_known_periods()) > 0:
                variables.append(variable)
        return variables

    def apply_parameter_changes(self, changes: dict):
        """Rebuild the parameters with ``Scenario.parameter_changes``.

        Each change is written onto the statutory timeline (see
        ``policyengine_uk.utils.dated_reforms`` for how its period keys are
        read) and the parameters are processed as current law is.
        """
        self.apply_parameter_assignments(
            read_parameter_changes(
                _canonical_parameter_paths(changes),
                calendar_years=parameter_reads_calendar_years(),
            )
        )

    def apply_scenario_parameters(self, scenario: Scenario) -> None:
        """Rebuild the parameters with a scenario's parameter changes.

        Takes ``parameter_changes`` and then each of the scenario's
        ``dated_reforms`` in order, in one rebuild. Changes a dated reform
        leaves to the annualised parameters (single-day keys and paths the
        statutory tree does not define) are applied by the scenario's
        modifier instead.
        """
        self.apply_parameter_assignments(_scenario_assignments(scenario))

    def _scenario_changes_uprating_inputs(self, scenario: Scenario) -> bool:
        """Whether a scenario's parameter changes change the dataset uprating.

        Compares the uprating fingerprint of the parameters with the changes
        (rebuilt on a copy of the system, a rebuild the memo then serves to
        this one) with that of the parameters without them.
        """
        assignments = _scenario_assignments(scenario)
        if not assignments:
            return False
        system = self.tax_benefit_system
        return uprating_input_fingerprint(
            system.parameters_with(assignments)
        ) != uprating_input_fingerprint(system.parameters)

    def apply_parameter_assignments(self, assignments: list) -> None:
        """Rebuild the parameters with changes on the statutory timeline."""
        if not assignments:
            return
        self.tax_benefit_system.apply_parameter_assignments(assignments)
        if getattr(self, "populations", None) is not None:
            # Building from a situation or dataset can calculate values;
            # recompute them under the rebuilt parameters.
            self._invalidate_all_caches()

    def build_from_situation(self, situation: Dict) -> None:
        """Build simulation from a situation dictionary.

        Args:
            situation: Dictionary describing household composition and characteristics
        """
        from policyengine_core.simulations.simulation_builder import (
            SimulationBuilder,
        )  # Import here to avoid circular dependency
        from policyengine_uk.utils.oa_resolver import _is_populated_uk_simulation

        builder = SimulationBuilder()
        builder.default_period = self.default_input_period
        if _is_populated_uk_simulation(self):
            # Stage and validate the new situation before resetting this
            # simulation's metadata so a rejected situation leaves the prior
            # population and calculations completely intact.
            builder.build_from_dict(self.tax_benefit_system, situation, self)
            self.built_from_dataset = False
            if getattr(self, "baseline", None) is not None:
                self.baseline.built_from_dataset = False
            self._cgt_input_provenance = {}
            self._cgt_defaulted_periods = set()
            self._cgt_operation_inputs = set()
            self._cgt_warned_unused = False
            self._isa_income_contracts = {}
            self._savings_income_projection = None
        else:
            self._start_new_population(built_from_dataset=False)
            self.build_from_populations(self.tax_benefit_system.instantiate_entities())
            builder.build_from_dict(self.tax_benefit_system, situation, self)
        self.has_axes = builder.has_axes
        self._capture_cgt_supplied_inputs()

        self.dataset = UKSingleYearDataset.from_simulation(
            self, fiscal_year=self.default_input_period
        )

    def build_from_dataset_source(
        self, dataset_source: Union[str, os.PathLike]
    ) -> None:
        """Build simulation from a supported dataset source string."""
        dataset_source = os.fspath(dataset_source)
        if dataset_source.startswith("hf://"):
            self.build_from_url(dataset_source)
            return
        if dataset_source.startswith("gs://"):
            cache_key = self._dataset_cache_key(dataset_source)
            if cache_key is not None and cache_key in _url_dataset_cache:
                multi_year_dataset = _url_dataset_cache[cache_key]
                self.dataset = multi_year_dataset
                self.build_from_multi_year_dataset(multi_year_dataset)
                self._restore_cgt_extension_provenance(multi_year_dataset)
                return
            dataset_file = materialize_gcs_dataset_url(dataset_source)
            self.build_from_file(dataset_file, cache_key=dataset_source)
            return
        if "://" in dataset_source:
            raise ValueError(
                "Only HuggingFace, Google Cloud Storage, and local dataset "
                "sources are supported by policyengine-uk."
            )
        self.build_from_file(dataset_source)

    def build_from_file(
        self,
        dataset_file: Union[str, os.PathLike],
        *,
        cache_key: Optional[str] = None,
    ) -> None:
        """Build simulation from a local dataset file path."""
        dataset_file = os.fspath(dataset_file)

        if UKMultiYearDataset.validate_file_path(dataset_file, False):
            multi_year_dataset = UKMultiYearDataset(dataset_file)
        elif UKSingleYearDataset.validate_file_path(dataset_file, False):
            multi_year_dataset = self._extend_dataset_with_cgt_provenance(
                UKSingleYearDataset(dataset_file)
            )
        else:
            dataset = Dataset.from_file(dataset_file, self.default_input_period)
            self.build_from_dataset(dataset)
            return

        # Convert a detached source once, then cache only the canonical object.
        # Callers holding an old gross dataset retain their original values.
        multi_year_dataset = normalized_dataset(
            multi_year_dataset, parameters=self.tax_benefit_system.parameters
        )
        # Pre-encode string enum columns to int16 once before caching so
        # subsequent loads skip the expensive astype(str) + searchsorted path.
        _pre_encode_enum_columns(multi_year_dataset, self.tax_benefit_system)
        key = self._dataset_cache_key(cache_key) if cache_key is not None else None
        if key is not None:
            _url_dataset_cache[key] = multi_year_dataset

        self.dataset = multi_year_dataset
        self.build_from_multi_year_dataset(multi_year_dataset)
        self._restore_cgt_extension_provenance(multi_year_dataset)

    def build_from_url(self, url: str) -> None:
        """Build simulation from a HuggingFace dataset URL.

        Args:
            url: HuggingFace URL in format "hf://owner/repo/filename"

        Raises:
            ValueError: If URL is not a HuggingFace URL
        """
        if not url.startswith("hf://"):
            raise ValueError(f"Non-HuggingFace URLs are currently not supported.")

        # Return early from in-memory cache if available: skips HDF5 reading,
        # uprating and enum encoding (~2.2s on the first load).
        cache_key = self._dataset_cache_key(url)
        if cache_key is not None and cache_key in _url_dataset_cache:
            multi_year_dataset = _url_dataset_cache[cache_key]
            self.dataset = multi_year_dataset
            self.build_from_multi_year_dataset(multi_year_dataset)
            self._restore_cgt_extension_provenance(multi_year_dataset)
            return

        # Parse HuggingFace URL components
        owner, repo, filename = url.split("/")[-3:]
        if "@" in filename:
            version = filename.split("@")[-1]
            filename = filename.split("@")[0]
        else:
            version = None

        # Download dataset from HuggingFace
        dataset_file = download_huggingface_dataset(
            repo=f"{owner}/{repo}",
            repo_filename=filename,
            version=version,
        )

        self.build_from_file(dataset_file, cache_key=url)

    def build_from_dataframe(self, df: pd.DataFrame) -> None:
        """Build simulation from a pandas DataFrame.

        The frame has one row per person, in the format
        ``to_input_dataframe()`` exports. A benefit unit or household value
        sits on the row of each member, and the benefit unit or household
        takes that value. See ``policyengine_uk.data.input_dataframe`` for
        how the frame names each person's benefit unit and household.

        The simulation loads the frame as the multi-year dataset it
        describes, which ``dataset`` then holds.

        Args:
            df: DataFrame with columns in format "variable_name__time_period"
        """
        dataset, replayed, identifiers = dataset_from_input_dataframe(
            df, self.tax_benefit_system, self.default_input_period
        )
        self.build_from_multi_year_dataset(dataset)
        # Identifiers for the years the frame names them in that hold no
        # data, and so are not years of the dataset.
        for variable, time_period, values in identifiers:
            self.set_input(variable, time_period, values)
        # A dataset holds whole years only. Set each variable that the frame
        # also gives for other periods, such as months, from its columns in
        # the frame's order: a year's value spreads over the months not yet
        # set, so the order decides the months' values.
        for variable in dict.fromkeys(name for name, _, _ in replayed):
            self.delete_arrays(variable)
        for variable, time_period, values in replayed:
            if variable == SAVINGS_INTEREST:
                continue
            self.set_input(variable, time_period, values)

        # Replay savings in the incoming entry's representation. Core decides
        # which annual slots a month/span stores and what remains after prior
        # entries. Never subtract an exemption from the requested month or
        # mix a prior ordinary input into a gross residual calculation.
        def translate_stored_savings(to_gross):
            holder = self.get_holder(SAVINGS_INTEREST)
            translated = [
                (
                    stored,
                    np.array(holder.get_array(stored, self.branch_name))
                    + (1 if to_gross else -1) * self._isa_stored_exemption(stored),
                )
                for stored in holder.get_input_periods(self.branch_name)
            ]
            for stored, amount in translated:
                self.set_input(SAVINGS_INTEREST, stored, amount)

        gross_mode = None
        for variable, time_period, values in replayed:
            if variable != SAVINGS_INTEREST:
                continue
            year = period_(time_period).start.year
            contract = contracts_for_years(
                df.attrs.get(ISA_INCOME_CONTRACT_KEY, MISSING_CONTRACT), [year]
            )[year]
            incoming_gross = contract["representation"] == "legacy_gross"
            if gross_mode is not None and gross_mode != incoming_gross:
                translate_stored_savings(to_gross=incoming_gross)
            self.set_input(variable, time_period, values)
            gross_mode = incoming_gross
        if gross_mode:
            translate_stored_savings(to_gross=False)

    def to_input_dataframe(
        self, include_computed_variables: bool = False
    ) -> pd.DataFrame:
        """Export the simulation's inputs as a DataFrame that
        ``Simulation(dataset=...)`` loads back.

        Export supplied values, including overrides of variables with formulas,
        for the periods they were set for. Calculated caches and values stored
        by the model itself are not supplied inputs.
        The identifiers are also given for every whole year a column names,
        where a simulation built from the frame holds them, so that the
        default export loads back to a simulation that exports the same
        frame. See
        ``policyengine_uk.data.input_dataframe.with_identifiers_in_each_year``.

        Args:
            include_computed_variables: If True, export every stored value,
                calculated ones included, as policyengine-core does.
        """
        frame = (
            super().to_input_dataframe(include_computed_variables=True)
            if include_computed_variables
            else input_dataframe(self)
        )
        if not include_computed_variables:
            _uk_geo_alias_export = {
                "la_code_oa": "local_authority_code",
                "region_code_oa": "region_code",
                "constituency_code_oa": "constituency_code",
            }
            inferred_slots = getattr(self, "_inferred_geo_slots", None) or {}
            blank_oa_slots = getattr(self, "_blank_oa_with_geo_slots", None) or {}
            dataset_constraints = (
                getattr(self, "_dataset_year_geo_constraints", None) or {}
            )
            if (
                inferred_slots or blank_oa_slots or dataset_constraints
            ) and "household" in self.populations:
                oa_cols = sorted(
                    str(col)
                    for col in frame.columns
                    if str(col).startswith("oa_code__")
                )
                hh_idx_per_person = self.populations["household"].members_entity_id
                if oa_cols:
                    earliest_oa_y = oa_cols[0].split("__", 1)[1][:4]
                    for col in oa_cols:
                        y_str = col.split("__", 1)[1][:4]
                        inf_idxs = (
                            inferred_slots.get(y_str, set())
                            if len(oa_cols) >= 2 and y_str > earliest_oa_y
                            else set()
                        )
                        blank_idxs = blank_oa_slots.get(y_str, set())
                        to_blank = inf_idxs | blank_idxs
                        if not to_blank:
                            continue
                        vals = frame[col].to_numpy(dtype=object).copy()
                        changed = False
                        for p_i, hh_i in enumerate(hh_idx_per_person.tolist()):
                            if hh_i in to_blank and vals[p_i]:
                                vals[p_i] = ""
                                changed = True
                        if changed:
                            frame[col] = vals
                from policyengine_uk.utils.oa_resolver import (
                    GeographyConflictError,
                    resolve_oa_code,
                )

                for y_str, row_map in sorted(dataset_constraints.items()):
                    if not row_map:
                        continue
                    norm_row_map: dict[int, dict[str, str]] = {}
                    for hh_i, c_dict in row_map.items():
                        norm_c: dict[str, str] = {}
                        for raw_k, raw_v in c_dict.items():
                            export_k = _uk_geo_alias_export.get(raw_k, raw_k)
                            if export_k in self.tax_benefit_system.variables:
                                prev_v = norm_c.get(export_k)
                                if (
                                    prev_v
                                    and str(prev_v).strip().upper()
                                    != str(raw_v).strip().upper()
                                ):
                                    # When both a narrower historical district code
                                    # (e.g. Harrogate E07000165) and its unitary
                                    # successor (e.g. North Yorkshire E06000065)
                                    # map to the same exported column, keep the
                                    # narrower historical code.
                                    try:
                                        res_pair = resolve_oa_code(
                                            {export_k: prev_v, raw_k: raw_v}
                                        )
                                        canon_attr = str(
                                            res_pair.attributes.get(export_k, "") or ""
                                        ).strip()
                                        if (
                                            canon_attr
                                            and str(prev_v).strip().upper()
                                            != canon_attr.upper()
                                        ):
                                            norm_c[export_k] = prev_v
                                        elif (
                                            canon_attr
                                            and str(raw_v).strip().upper()
                                            != canon_attr.upper()
                                        ):
                                            norm_c[export_k] = raw_v
                                        else:
                                            norm_c[export_k] = canon_attr or prev_v
                                    except GeographyConflictError:
                                        norm_c[export_k] = prev_v
                                else:
                                    norm_c[export_k] = raw_v
                        if norm_c:
                            norm_row_map[hh_i] = norm_c
                    constraint_vars = sorted(
                        {k for c_dict in norm_row_map.values() for k in c_dict}
                    )
                    for c_var in constraint_vars:
                        col_name = f"{c_var}__{y_str}"
                        if col_name in frame.columns:
                            vals = frame[col_name].to_numpy(dtype=object).copy()
                        else:
                            var_def = self.tax_benefit_system.variables[c_var]
                            enum_cls = getattr(var_def, "possible_values", None)
                            blank_fill = (
                                "UNKNOWN"
                                if enum_cls is not None
                                and "UNKNOWN" in getattr(enum_cls, "_member_map_", {})
                                else ""
                            )
                            vals = np.full(len(frame), blank_fill, dtype=object)
                        for p_i, hh_i in enumerate(hh_idx_per_person.tolist()):
                            row_c = norm_row_map.get(hh_i)
                            if row_c and c_var in row_c:
                                raw_export_v = row_c[c_var]
                                var_def_c = self.tax_benefit_system.variables[c_var]
                                enum_cls_c = getattr(var_def_c, "possible_values", None)
                                if enum_cls_c is not None and raw_export_v:
                                    s_v = str(raw_export_v).strip()
                                    if s_v not in enum_cls_c._member_map_:
                                        u_v = (
                                            s_v.upper()
                                            .replace(" ", "_")
                                            .replace("-", "_")
                                        )
                                        if u_v in enum_cls_c._member_map_:
                                            raw_export_v = u_v
                                        else:
                                            for mem in enum_cls_c:
                                                if (
                                                    str(mem.value).strip().upper()
                                                    == s_v.upper()
                                                ):
                                                    raw_export_v = str(mem.name)
                                                    break
                                vals[p_i] = raw_export_v
                        frame[col_name] = vals
        frame = with_identifiers_in_each_year(frame, self.tax_benefit_system)
        years = {
            period_(str(column).split("__", 1)[1]).start.year
            for column in frame.columns
            if "__" in str(column)
        }
        frame.attrs[ISA_INCOME_CONTRACT_KEY] = contract_envelope(
            {year: simulation_contract(self, year) for year in years}
        )
        frame.attrs[SAVINGS_INCOME_PROJECTION_KEY] = resolve_savings_income_projection(
            getattr(self, "_savings_income_projection", None), None
        )
        return frame

    def build_from_dataset(self, dataset: Dataset) -> None:
        """Build simulation from a Dataset object.

        Args:
            dataset: PolicyEngine Dataset object containing simulation data
        """
        energy_price_basis = core_dataset_energy_price_basis(dataset)
        savings_income_projection = core_dataset_savings_income_projection(dataset)
        data: Dict[str, Dict[str, Union[float, int, str]]] = dataset.load_dataset()

        first_variable = data[list(data.keys())[0]]
        first_time_period = list(first_variable.keys())[0]

        def get_first_array(variable_name: str) -> np.ndarray:
            """Get the first time period's values for a variable."""
            time_period_values = data[variable_name]
            return time_period_values[first_time_period]

        # Populations use sorted group IDs; arrays in a Core dataset follow
        # the order of that period's supplied identifier array instead.
        group_orders = {
            entity: {
                period: np.argsort(ids) for period, ids in data[f"{entity}_id"].items()
            }
            for entity in ("benunit", "household")
        }
        # The export below keeps only the first period, and the rebuild
        # re-declares groups by their int32 identifiers: refuse data whose
        # stored columns either would change.
        check_identifiers(data)
        check_supplied_periods(
            data, self.tax_benefit_system, first_time_period, group_orders
        )

        # Build entity structure from IDs
        self.build_from_ids(
            *map(
                get_first_array,
                [
                    "person_id",
                    "person_benunit_id",
                    "person_household_id",
                    "benunit_id",
                    "household_id",
                ],
            )
        )

        self._isa_income_contracts = resolve_contracts(
            read_object_contract(dataset),
            read_h5_contract(getattr(dataset, "file_path", None)),
            [period_(first_time_period).start.year],
        )
        self._savings_income_projection = savings_income_projection

        from policyengine_core.enums import Enum as CoreEnum
        from policyengine_uk.utils.oa_resolver import (
            UK_GEOGRAPHY_CONSTRAINT_VARIABLES,
        )

        # Load all variable values (merging Microcosm UK OA code aliases with
        # their canonical columns elementwise across equivalent period keys so
        # neither overwrites the other, and allowing compatible historical +
        # successor local authority codes).
        _uk_core_geo_alias_to_var = {
            "la_code_oa": "local_authority_code",
            "la_code": "local_authority_code",
            "region_code_oa": "region_code",
            "constituency_code_oa": "constituency_code",
            "region_name": "region",
        }
        _uk_core_canonical_to_aliases: dict[str, list[str]] = {}
        for _ak, _tv in _uk_core_geo_alias_to_var.items():
            _uk_core_canonical_to_aliases.setdefault(_tv, []).append(_ak)
        # Pre-extract authoritative oa_code rows per normalized period so
        # conflicting legacy aliases beside an explicit OA do not abort loading.
        auth_oa_by_period: dict[Any, list[str]] = {}
        if "oa_code" in data and isinstance(data["oa_code"], dict):
            for tp_k, raw_oa_v in data["oa_code"].items():
                norm_p_oa = period_(tp_k)
                if (
                    raw_oa_v is not None
                    and "household" in group_orders
                    and np.ndim(raw_oa_v) > 0
                ):
                    ord_oa = group_orders["household"].get(
                        tp_k, group_orders["household"][first_time_period]
                    )
                    arr_oa = np.asarray(raw_oa_v)[ord_oa]
                else:
                    arr_oa = np.atleast_1d(np.asarray(raw_oa_v))
                auth_oa_by_period[norm_p_oa] = [
                    ""
                    if (
                        s := (
                            v.decode("utf-8")
                            if isinstance(v, bytes)
                            else ("" if pd.isna(v) else str(v))
                        ).strip()
                    ).upper()
                    in ("", "UNKNOWN")
                    else s
                    for v in arr_oa.tolist()
                ]
        _handled_alias_targets: set[str] = set()
        deferred_uk_geo_cols: dict[str, np.ndarray] = {}
        first_norm_period = period_(first_time_period)
        prev_loading = getattr(self, "_loading_dataset", False)
        self._loading_dataset = True
        try:
            for variable in data:
                target_var = _uk_core_geo_alias_to_var.get(variable, variable)
                if target_var not in self.tax_benefit_system.variables:
                    continue
                if target_var in _uk_core_canonical_to_aliases:
                    if target_var in _handled_alias_targets:
                        continue
                    _handled_alias_targets.add(target_var)
                    alias_vars = _uk_core_canonical_to_aliases[target_var]
                    canon_periods = data.get(target_var) or {}
                    target_var_def = self.tax_benefit_system.variables[target_var]
                    entity = target_var_def.entity.key
                    target_enum_cls = getattr(target_var_def, "possible_values", None)
                    from microcosm.geo import GeographyConflictError
                    from policyengine_uk.utils.oa_resolver import (
                        canonicalize_uk_enum_name,
                        enum_array_to_names,
                        resolve_oa_code,
                    )

                    def _order_values(tp_key, raw_vals):
                        if (
                            raw_vals is not None
                            and entity in group_orders
                            and np.ndim(raw_vals) > 0
                        ):
                            order = group_orders[entity].get(
                                tp_key, group_orders[entity][first_time_period]
                            )
                            return np.asarray(raw_vals)[order]
                        return raw_vals

                    def _to_str_list(arr_raw) -> list[str]:
                        a_np = np.atleast_1d(np.asarray(arr_raw))
                        if target_enum_cls is not None:
                            return [
                                ""
                                if s.upper() == "UNKNOWN"
                                else canonicalize_uk_enum_name(target_enum_cls, s)
                                for s in enum_array_to_names(
                                    a_np, target_enum_cls
                                ).tolist()
                            ]
                        out_s: list[str] = []
                        for cv in a_np.tolist():
                            cs = (
                                cv.decode("utf-8")
                                if isinstance(cv, bytes)
                                else ("" if pd.isna(cv) else str(cv))
                            ).strip()
                            out_s.append("" if cs.upper() == "UNKNOWN" else cs)
                        return out_s

                    def _merge_two_arrays(arr_a, arr_b, norm_p, alias_label):
                        if arr_a is None:
                            return np.array(_to_str_list(arr_b), dtype=object)
                        if arr_b is None:
                            return arr_a
                        a1 = _to_str_list(arr_a)
                        b1 = _to_str_list(arr_b)
                        n_rows = max(len(a1), len(b1))
                        if len(a1) == 1 and n_rows > 1:
                            a1 = a1 * n_rows
                        if len(b1) == 1 and n_rows > 1:
                            b1 = b1 * n_rows
                        oa_for_p = auth_oa_by_period.get(norm_p)
                        merged_list: list[str] = []
                        for row_idx, (cs, as_) in enumerate(zip(a1, b1)):
                            if cs and as_ and cs.upper() != as_.upper():
                                has_auth_oa = bool(
                                    oa_for_p
                                    and row_idx < len(oa_for_p)
                                    and oa_for_p[row_idx]
                                )
                                try:
                                    if target_var == "local_authority_code":
                                        res_pair = resolve_oa_code(
                                            {
                                                "local_authority_code": cs,
                                                "la_code_oa": as_,
                                            }
                                        )
                                    elif (
                                        alias_label in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                                    ):
                                        res_pair = resolve_oa_code(
                                            {target_var: cs, alias_label: as_}
                                        )
                                    else:
                                        raise GeographyConflictError("alias mismatch")
                                    canon_attr = str(
                                        res_pair.attributes.get(target_var, "") or ""
                                    ).strip()
                                    if canon_attr and cs.upper() != canon_attr.upper():
                                        merged_list.append(cs)
                                    elif (
                                        canon_attr and as_.upper() != canon_attr.upper()
                                    ):
                                        merged_list.append(as_)
                                    else:
                                        merged_list.append(canon_attr or cs)
                                except GeographyConflictError:
                                    if has_auth_oa:
                                        merged_list.append("")
                                    else:
                                        raise GeographyConflictError(
                                            f"Conflicting {target_var}={cs!r} and {alias_label}={as_!r} "
                                            f"in legacy dataset."
                                        )
                            else:
                                merged_list.append(cs or as_)
                        return np.array(merged_list, dtype=object)

                    grouped_by_period: dict[Any, Any] = {}
                    for src_label, src_periods in [
                        (target_var, canon_periods),
                        *((av, data.get(av) or {}) for av in alias_vars),
                    ]:
                        for tp_key, raw_vals in src_periods.items():
                            norm_p = period_(tp_key)
                            ordered_vals = _order_values(tp_key, raw_vals)
                            grouped_by_period[norm_p] = _merge_two_arrays(
                                grouped_by_period.get(norm_p),
                                ordered_vals,
                                norm_p,
                                src_label,
                            )
                    for norm_p, merged in grouped_by_period.items():
                        if target_enum_cls is not None:
                            oa_for_p = auth_oa_by_period.get(norm_p)
                            member_map = getattr(target_enum_cls, "_member_map_", {})
                            merged_names = []
                            for row_idx, s in enumerate(merged.tolist()):
                                if not s:
                                    merged_names.append("UNKNOWN")
                                elif s in member_map:
                                    merged_names.append(s)
                                else:
                                    canon_s = canonicalize_uk_enum_name(
                                        target_enum_cls, s
                                    )
                                    if canon_s in member_map:
                                        merged_names.append(canon_s)
                                    elif (
                                        oa_for_p
                                        and row_idx < len(oa_for_p)
                                        and oa_for_p[row_idx]
                                    ):
                                        merged_names.append("UNKNOWN")
                                    else:
                                        merged_names.append(s)
                            try:
                                encoded_merged = target_enum_cls.encode(
                                    np.array(merged_names, dtype=str)
                                )
                            except ValueError as exc:
                                raise GeographyConflictError(str(exc)) from exc
                            self.set_input(target_var, norm_p, encoded_merged)
                        else:
                            self.set_input(
                                target_var, norm_p, np.array(merged.tolist(), dtype=str)
                            )
                    continue
                var_def = self.tax_benefit_system.variables[target_var]
                for time_period in data[variable]:
                    values = data[variable][time_period]
                    entity = var_def.entity.key
                    # Leave scalars for Core to normalize and validate against
                    # the population size; only arrays have a group row order.
                    if entity in group_orders and np.ndim(values) > 0:
                        order = group_orders[entity].get(
                            time_period, group_orders[entity][first_time_period]
                        )
                        values = np.asarray(values)[order]
                    if (
                        target_var in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                        and var_def.value_type == CoreEnum
                        and var_def.possible_values is not None
                        and not hasattr(values, "possible_values")
                    ):
                        from microcosm.geo import GeographyConflictError
                        from policyengine_uk.utils.oa_resolver import (
                            canonicalize_uk_enum_name,
                        )

                        arr_canon = np.atleast_1d(np.asarray(values, dtype=object))
                        enum_names = list(var_def.possible_values._member_names_)
                        member_map_leg = getattr(
                            var_def.possible_values, "_member_map_", {}
                        )
                        has_unk_member = "UNKNOWN" in member_map_leg
                        oa_for_p_leg = auth_oa_by_period.get(period_(time_period))
                        canon_out = []
                        changed_canon = False
                        for row_idx_leg, v in enumerate(arr_canon.tolist()):
                            is_na_v = v is None or (
                                not isinstance(
                                    v, (str, bytes, int, np.integer, bool, np.bool_)
                                )
                                and bool(pd.isna(v))
                            )
                            if is_na_v:
                                if has_unk_member:
                                    canon_out.append("UNKNOWN")
                                    changed_canon = True
                                else:
                                    canon_out.append(None)
                                    if v is not None:
                                        changed_canon = True
                            elif isinstance(v, (bool, np.bool_)):
                                raise GeographyConflictError(
                                    f"Invalid {var_def.possible_values.__name__} "
                                    f"enum value: {v!r}."
                                )
                            elif isinstance(v, (int, np.integer)) or (
                                isinstance(v, (float, np.floating))
                                and np.isfinite(v)
                                and float(v).is_integer()
                            ):
                                iv = int(v)
                                if not (0 <= iv < len(enum_names)):
                                    raise GeographyConflictError(
                                        f"Invalid {var_def.possible_values.__name__} "
                                        f"enum ordinal: {iv!r} "
                                        f"(expected 0..{len(enum_names) - 1})."
                                    )
                                canon_out.append(enum_names[iv])
                                changed_canon = True
                            elif isinstance(v, (float, np.floating)):
                                raise GeographyConflictError(
                                    f"Invalid non-integer {var_def.possible_values.__name__} "
                                    f"enum ordinal: {v!r}."
                                )
                            elif isinstance(v, (str, bytes)):
                                s_raw = (
                                    v.decode("utf-8") if isinstance(v, bytes) else v
                                ).strip()
                                if not s_raw or s_raw.upper() == "UNKNOWN":
                                    canon_v = "UNKNOWN" if has_unk_member else s_raw
                                else:
                                    canon_v = canonicalize_uk_enum_name(
                                        var_def.possible_values, s_raw
                                    )
                                    if canon_v not in member_map_leg:
                                        if (
                                            oa_for_p_leg
                                            and row_idx_leg < len(oa_for_p_leg)
                                            and oa_for_p_leg[row_idx_leg]
                                        ):
                                            canon_v = (
                                                "UNKNOWN" if has_unk_member else ""
                                            )
                                        else:
                                            raise GeographyConflictError(
                                                f"Unknown {var_def.possible_values.__name__} "
                                                f"value: {s_raw!r}."
                                            )
                                if canon_v != v:
                                    changed_canon = True
                                canon_out.append(canon_v)
                            elif hasattr(v, "name"):
                                canon_out.append(str(v.name))
                                changed_canon = True
                            else:
                                canon_out.append(v)
                        if changed_canon:
                            values = (
                                canon_out[0]
                                if np.ndim(values) == 0
                                else np.array(
                                    canon_out,
                                    dtype=str
                                    if all(isinstance(x, str) for x in canon_out)
                                    else object,
                                )
                            )
                    if (
                        target_var in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                        and var_def.value_type == CoreEnum
                        and "UNKNOWN"
                        not in getattr(var_def.possible_values, "_member_map_", {})
                    ):
                        arr_v = np.atleast_1d(np.asarray(values, dtype=object))
                        if arr_v.dtype.kind not in ("i", "u") and any(
                            v is None
                            or (
                                not isinstance(
                                    v, (str, bytes, int, np.integer, bool, np.bool_)
                                )
                                and bool(pd.isna(v))
                            )
                            or (
                                (v.decode("utf-8") if isinstance(v, bytes) else str(v))
                                .strip()
                                .upper()
                                in ("", "UNKNOWN")
                            )
                            for v in arr_v.tolist()
                        ):
                            enum_names = getattr(
                                var_def.possible_values, "_member_names_", ()
                            )
                            norm_strs = []
                            for v in arr_v.tolist():
                                if v is None or (
                                    not isinstance(
                                        v, (str, bytes, int, np.integer, bool, np.bool_)
                                    )
                                    and bool(pd.isna(v))
                                ):
                                    norm_strs.append("")
                                elif isinstance(
                                    v, (int, np.integer)
                                ) and not isinstance(v, bool):
                                    iv = int(v)
                                    if 0 <= iv < len(enum_names):
                                        s_v = str(enum_names[iv]).strip()
                                        norm_strs.append(
                                            "" if s_v.upper() == "UNKNOWN" else s_v
                                        )
                                    else:
                                        raise GeographyConflictError(
                                            f"Invalid {var_def.possible_values.__name__} "
                                            f"enum ordinal: {iv!r} (expected 0..{len(enum_names) - 1})."
                                        )
                                elif hasattr(v, "name"):
                                    s_v = str(v.name).strip()
                                    norm_strs.append(
                                        "" if s_v.upper() == "UNKNOWN" else s_v
                                    )
                                else:
                                    s_v = (
                                        v.decode("utf-8")
                                        if isinstance(v, bytes)
                                        else str(v)
                                    ).strip()
                                    norm_strs.append(
                                        "" if s_v.upper() == "UNKNOWN" else s_v
                                    )
                            if period_(time_period) == first_norm_period:
                                n_hh_leg = len(self.populations["household"].ids)
                                if len(norm_strs) == 1 and n_hh_leg > 1:
                                    norm_strs = norm_strs * n_hh_leg
                                deferred_uk_geo_cols[target_var] = np.array(
                                    norm_strs, dtype=object
                                )
                            continue
                    if (
                        target_var in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                        and var_def.value_type == str
                    ):
                        arr_str = np.atleast_1d(np.asarray(values, dtype=object))
                        has_na_or_lc = any(
                            v is None
                            or (
                                not isinstance(
                                    v, (str, bytes, int, np.integer, bool, np.bool_)
                                )
                                and bool(pd.isna(v))
                            )
                            or (
                                target_var == "oa_code"
                                and isinstance(v, (str, bytes))
                                and (
                                    v.decode("utf-8") if isinstance(v, bytes) else v
                                ).strip()
                                != (v.decode("utf-8") if isinstance(v, bytes) else v)
                                .strip()
                                .upper()
                            )
                            for v in arr_str.tolist()
                        )
                        if has_na_or_lc:
                            clean_strs = []
                            for v in arr_str.tolist():
                                if v is None or (
                                    not isinstance(
                                        v, (str, bytes, int, np.integer, bool, np.bool_)
                                    )
                                    and bool(pd.isna(v))
                                ):
                                    clean_strs.append("")
                                else:
                                    s_v = (
                                        v.decode("utf-8")
                                        if isinstance(v, bytes)
                                        else str(v)
                                    ).strip()
                                    if s_v.upper() == "UNKNOWN":
                                        clean_strs.append("")
                                    elif target_var == "oa_code":
                                        clean_strs.append(s_v.upper())
                                    else:
                                        clean_strs.append(s_v)
                            values = (
                                clean_strs[0]
                                if np.ndim(values) == 0
                                else np.array(clean_strs, dtype=str)
                            )
                    try:
                        self.set_input(target_var, time_period, values)
                    except ValueError as exc:
                        if target_var in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                            from microcosm.geo import GeographyConflictError

                            raise GeographyConflictError(str(exc)) from exc
                        raise

            # Now convert to the new UKSingleYearDataset
            self.input_variables = self.get_known_variables()
            self.dataset = dataset

            dataset = UKSingleYearDataset.from_simulation(
                self,
                fiscal_year=first_time_period,
                energy_price_basis=energy_price_basis,
                savings_income_projection=savings_income_projection,
            )
            for def_col, def_arr in deferred_uk_geo_cols.items():
                dataset.household[def_col] = def_arr
            multi_year_dataset = self._extend_dataset_with_cgt_provenance(dataset)
        finally:
            self._loading_dataset = prev_loading

        self.dataset = multi_year_dataset
        self.build_from_multi_year_dataset(multi_year_dataset)
        self._restore_cgt_extension_provenance(multi_year_dataset)

    def build_from_single_year_dataset(self, dataset: UKSingleYearDataset) -> None:
        """Build simulation from a single-year UK dataset.

        Args:
            dataset: UKSingleYearDataset containing one year of data
        """
        from policyengine_uk.data.economic_assumptions import (
            normalize_nullable_uk_geo_columns,
        )

        dataset = normalize_nullable_uk_geo_columns(dataset, self.tax_benefit_system)
        dataset = self._extend_dataset_with_cgt_provenance(dataset)
        _pre_encode_enum_columns(dataset, self.tax_benefit_system)
        self.dataset = dataset
        self.build_from_multi_year_dataset(dataset)
        self._restore_cgt_extension_provenance(dataset)

    def build_from_multi_year_dataset(self, dataset: UKMultiYearDataset) -> None:
        """Build simulation from a multi-year UK dataset.

        Args:
            dataset: UKMultiYearDataset containing multiple years of data
        """
        if self.disable_economic_assumptions:
            dataset = dataset.copy()
            # The reset copies base-year values positionally. Align the copied
            # tables (including people) by ID first when row order differs by year.
            base_person_ids = dataset[dataset.years[0]].person["person_id"].to_numpy()
            base_group_ids = {
                entity: getattr(dataset[dataset.years[0]], entity)[
                    f"{entity}_id"
                ].to_numpy()[
                    np.argsort(
                        getattr(dataset[dataset.years[0]], entity)[
                            f"{entity}_id"
                        ].to_numpy()
                    )
                ]
                for entity in ("benunit", "household")
            }
            from policyengine_uk.data.isa_income import _norm_id_key

            for year in dataset.years:
                for entity in ("benunit", "household"):
                    table = getattr(dataset[year], entity)
                    id_col = f"{entity}_id"
                    g_idx = pd.Index(table[id_col])
                    g_order = (
                        g_idx.get_indexer(base_group_ids[entity])
                        if g_idx.is_unique
                        else np.full(len(base_group_ids[entity]), -1)
                    )
                    if not (g_order >= 0).all():
                        g_str_idx = pd.Index(table[id_col].astype(str))
                        if g_str_idx.is_unique:
                            g_order = g_str_idx.get_indexer(
                                pd.Index(base_group_ids[entity]).astype(str)
                            )
                    if not (g_order >= 0).all():
                        g_norm_idx = pd.Index(
                            [_norm_id_key(v) for v in table[id_col].to_numpy().tolist()]
                        )
                        if g_norm_idx.is_unique:
                            g_order = g_norm_idx.get_indexer(
                                [
                                    _norm_id_key(v)
                                    for v in base_group_ids[entity].tolist()
                                ]
                            )
                    order = (
                        g_order
                        if (g_order >= 0).all()
                        else np.argsort(table[id_col].to_numpy())
                    )
                    setattr(dataset[year], entity, table.iloc[order])
                person_table = dataset[year].person
                if "person_id" in person_table.columns and not np.array_equal(
                    person_table["person_id"].to_numpy(), base_person_ids
                ):
                    p_idx = pd.Index(person_table["person_id"])
                    p_order = (
                        p_idx.get_indexer(base_person_ids)
                        if p_idx.is_unique
                        else np.full(len(base_person_ids), -1)
                    )
                    if not (p_order >= 0).all():
                        p_str_idx = pd.Index(person_table["person_id"].astype(str))
                        if p_str_idx.is_unique:
                            p_order = p_str_idx.get_indexer(
                                pd.Index(base_person_ids).astype(str)
                            )
                    if not (p_order >= 0).all():
                        p_norm_idx = pd.Index(
                            [
                                _norm_id_key(v)
                                for v in person_table["person_id"].to_numpy().tolist()
                            ]
                        )
                        if p_norm_idx.is_unique:
                            p_order = p_norm_idx.get_indexer(
                                [_norm_id_key(v) for v in base_person_ids.tolist()]
                            )
                    if (p_order >= 0).all():
                        dataset[year].person = person_table.iloc[p_order]
            reset_growthfactor_uprating(dataset)

        # The legacy gross projection/reset must finish before conversion.
        # Work on detached tables: a cached or caller-owned source is reusable.
        from policyengine_uk.data.economic_assumptions import (
            normalize_nullable_uk_geo_columns,
        )

        dataset = normalize_nullable_uk_geo_columns(dataset, self.tax_benefit_system)
        from policyengine_uk.data.isa_income import (
            ISA_INTEREST,
            NON_CASH_ISA_INTEREST,
            TAX_FREE_INTEREST,
            _inherited_isa_for,
            _inherited_non_cash_isa_detail_for,
        )

        y0 = min(dataset.years)
        if NON_CASH_ISA_INTEREST not in dataset[y0].person.columns:
            inh_det_y0 = _inherited_non_cash_isa_detail_for(dataset[y0])
            if inh_det_y0 is not None:
                dataset = dataset.copy()
                assign_cols = {
                    NON_CASH_ISA_INTEREST: np.asarray(inh_det_y0, dtype=float)
                }
                if (
                    ISA_INTEREST not in dataset[y0].person.columns
                    and TAX_FREE_INTEREST not in dataset[y0].person.columns
                    and getattr(dataset[y0], "_inherited_isa_source", None) != "detail"
                ):
                    inh_isa_y0 = _inherited_isa_for(dataset[y0])
                    if inh_isa_y0 is not None:
                        assign_cols[ISA_INTEREST] = np.asarray(inh_isa_y0, dtype=float)
                dataset[y0].person = dataset[y0].person.assign(**assign_cols)
        dataset = normalized_dataset(
            dataset, parameters=self.tax_benefit_system.parameters
        )

        # Ensure enum columns are encoded and _enum_columns is populated so
        # that .person/.benunit/.household properties can decode back to strings.
        if not any(dataset[y]._enum_columns for y in dataset.years):
            _pre_encode_enum_columns(dataset, self.tax_benefit_system)
        # Use first year to establish entity structure
        first_year = dataset[dataset.years[0]]
        self.build_from_ids(
            first_year.person.person_id,
            first_year.person.person_benunit_id,
            first_year.person.person_household_id,
            first_year.benunit.benunit_id,
            first_year.household.household_id,
        )
        self._isa_income_contracts = {
            year: copy.deepcopy(dataset[year].isa_income_contract)
            for year in dataset.years
        }
        self._savings_income_projection = dataset.savings_income_projection

        # Load variable values for all years
        _oa_derived_overrides = {
            "region",
            "region_code",
            "local_authority",
            "local_authority_code",
            "brma",
            "country",
            "lsoa_code",
            "msoa_code",
            "ward_code",
            "constituency_code",
            "itl3_code",
            "itl2_code",
            "itl1_code",
        }
        from microcosm.geo.countries.uk import (
            UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR,
        )

        def _norm_uk_id_key(val: Any) -> Any:
            if isinstance(val, bytes):
                val = val.decode("utf-8", errors="replace")
            if isinstance(val, str):
                s = val.strip()
                if s.isdigit():
                    return int(s)
                try:
                    f = float(s)
                    if f.is_integer():
                        return int(f)
                except ValueError:
                    pass
                return s
            if isinstance(val, (int, np.integer)) and not isinstance(val, bool):
                return int(val)
            if isinstance(val, (float, np.floating)):
                return int(val) if float(val).is_integer() else float(val)
            return str(val).strip()

        first_year_person_ids = first_year.person.person_id.to_numpy()
        first_year_group_ids: dict[str, np.ndarray] = {}
        for grp_entity in ("benunit", "household"):
            grp_tbl = getattr(first_year, grp_entity)
            grp_ids = grp_tbl[f"{grp_entity}_id"].to_numpy()
            first_year_group_ids[grp_entity] = grp_ids[np.argsort(grp_ids)]
        prev_oa_by_hh: list[str] | None = None
        prev_raw_legacy_by_hh: list[dict[str, str]] | None = None
        prev_explicit_oa_mask: list[bool] | None = None
        prev_stale_legacy_vals: list[set[tuple[str, str, str]]] | None = None
        had_prior_split_brma = False
        resolve_cache: dict[tuple, str] = {}
        self._loading_dataset = True
        try:
            for year in sorted(dataset.years):
                for entity, table in zip(
                    dataset[year].table_names, dataset[year].tables
                ):
                    if entity in ("benunit", "household"):
                        # Align each year's group inputs to the first year's sorted
                        # population order (matching int/str/zero-padded IDs by value,
                        # not lexical sort).
                        target_ids = first_year_group_ids[entity]
                        id_col = f"{entity}_id"
                        grp_idx = pd.Index(table[id_col])
                        grp_order = (
                            grp_idx.get_indexer(target_ids)
                            if grp_idx.is_unique
                            else np.full(len(target_ids), -1)
                        )
                        if not (grp_order >= 0).all():
                            grp_str_idx = pd.Index(table[id_col].astype(str))
                            if grp_str_idx.is_unique:
                                grp_order = grp_str_idx.get_indexer(
                                    pd.Index(target_ids).astype(str)
                                )
                        if not (grp_order >= 0).all():
                            grp_norm_idx = pd.Index(
                                [
                                    _norm_uk_id_key(v)
                                    for v in table[id_col].to_numpy().tolist()
                                ]
                            )
                            if grp_norm_idx.is_unique:
                                grp_order = grp_norm_idx.get_indexer(
                                    [_norm_uk_id_key(v) for v in target_ids.tolist()]
                                )
                        if (grp_order >= 0).all():
                            table = table.iloc[grp_order]
                        else:
                            table = table.iloc[np.argsort(table[id_col].to_numpy())]
                    elif (
                        entity == "person"
                        and "person_id" in table.columns
                        and not np.array_equal(
                            table["person_id"].to_numpy(), first_year_person_ids
                        )
                    ):
                        person_idx = pd.Index(table["person_id"])
                        person_order = (
                            person_idx.get_indexer(first_year_person_ids)
                            if person_idx.is_unique
                            else np.full(len(first_year_person_ids), -1)
                        )
                        if not (person_order >= 0).all():
                            person_str_idx = pd.Index(table["person_id"].astype(str))
                            if person_str_idx.is_unique:
                                person_order = person_str_idx.get_indexer(
                                    pd.Index(first_year_person_ids).astype(str)
                                )
                        if not (person_order >= 0).all():
                            person_norm_idx = pd.Index(
                                [
                                    _norm_uk_id_key(v)
                                    for v in table["person_id"].to_numpy().tolist()
                                ]
                            )
                            if person_norm_idx.is_unique:
                                person_order = person_norm_idx.get_indexer(
                                    [
                                        _norm_uk_id_key(v)
                                        for v in first_year_person_ids.tolist()
                                    ]
                                )
                        if (person_order >= 0).all():
                            table = table.iloc[person_order]
                    oa_attrs = None
                    eff_oa_for_write: np.ndarray | None = None
                    if entity == "household":
                        from microcosm.geo import GeographyConflictError
                        from policyengine_uk.utils.oa_resolver import (
                            UK_GEOGRAPHY_CONSTRAINT_VARIABLES,
                            _is_blank_uk_geo_value,
                            _uk_enum_classes,
                            canonicalize_uk_constraint_pair,
                            enum_array_to_names,
                            lookup_oas,
                            resolve_oa_code,
                        )
                        from policyengine_uk.variables.household.BRMA import (
                            REGION_DEFAULT_BRMA,
                        )
                        from policyengine_uk.variables.household.demographic.geography import (
                            Region,
                        )

                        _coarse_uk_keys = frozenset(
                            {
                                "region",
                                "region_code",
                                "region_code_oa",
                                "itl1_code",
                                "country",
                            }
                        )

                        def _resolve_uk_dataset_constraints(
                            constraints: dict[str, str],
                        ) -> str:
                            cache_key = ("fresh", tuple(sorted(constraints.items())))
                            cached = resolve_cache.get(cache_key)
                            if cached is not None:
                                return cached
                            base = resolve_oa_code(constraints)
                            if set(constraints) <= _coarse_uk_keys:
                                if (
                                    set(constraints) == {"country"}
                                    and constraints["country"].strip().upper()
                                    == "ENGLAND"
                                ):
                                    target_reg = Region.LONDON.name
                                else:
                                    target_reg = str(
                                        base.attributes.get("region", "") or ""
                                    )
                                def_brma = (
                                    REGION_DEFAULT_BRMA.get(Region[target_reg])
                                    if target_reg in Region._member_map_
                                    else None
                                )
                                if def_brma is not None:
                                    oa_out = resolve_oa_code(
                                        {
                                            **constraints,
                                            "region": target_reg,
                                            "brma": def_brma.name,
                                        }
                                    ).anchor
                                else:
                                    oa_out = base.anchor
                            else:
                                oa_out = base.anchor
                            resolve_cache[cache_key] = oa_out
                            return oa_out

                        n_hh_t = len(table)
                        enum_cls_map = _uk_enum_classes()
                        cur_legacy_by_hh: list[dict[str, str]] = [
                            {} for _ in range(n_hh_t)
                        ]
                        cur_legacy_src_col: list[dict[str, str]] = [
                            {} for _ in range(n_hh_t)
                        ]
                        cur_present_src_cols: list[set[str]] = [
                            set() for _ in range(n_hh_t)
                        ]
                        cur_auth_oa_extra_vals: list[list[tuple[str, str, str]]] = [
                            [] for _ in range(n_hh_t)
                        ]
                        cur_dropped_stale_entries: list[set[tuple[str, str, str]]] = [
                            set() for _ in range(n_hh_t)
                        ]
                        cur_conflicting_stale_live_cols: list[set[str]] = [
                            set() for _ in range(n_hh_t)
                        ]
                        row_has_auth_oa_tbl = [False] * n_hh_t
                        if "oa_code" in table.columns:
                            for row_i, raw_oa_v in enumerate(
                                table["oa_code"].to_numpy().tolist()[:n_hh_t]
                            ):
                                oa_s = (
                                    raw_oa_v.decode("utf-8")
                                    if isinstance(raw_oa_v, bytes)
                                    else ("" if pd.isna(raw_oa_v) else str(raw_oa_v))
                                ).strip()
                                if oa_s and oa_s.upper() != "UNKNOWN":
                                    row_has_auth_oa_tbl[row_i] = True
                        _uk_dataset_col_aliases = {
                            "la_code": "local_authority_code",
                            "region_name": "region",
                        }
                        for col_name in table.columns:
                            live_col = _uk_dataset_col_aliases.get(col_name, col_name)
                            if (
                                live_col == "oa_code"
                                or live_col not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                            ):
                                continue
                            col_arr = table[col_name].to_numpy()
                            if live_col in enum_cls_map:
                                col_vals = enum_array_to_names(
                                    col_arr, enum_cls_map[live_col]
                                ).tolist()
                            else:
                                col_vals = [
                                    (
                                        v.decode("utf-8")
                                        if isinstance(v, bytes)
                                        else ("" if pd.isna(v) else str(v))
                                    ).strip()
                                    for v in col_arr.tolist()
                                ]
                            for row_i, v_c in enumerate(col_vals[:n_hh_t]):
                                if not _is_blank_uk_geo_value(live_col, v_c):
                                    cur_present_src_cols[row_i].add(col_name)
                                    if (
                                        live_col
                                        in cur_conflicting_stale_live_cols[row_i]
                                        and live_col not in cur_legacy_by_hh[row_i]
                                    ):
                                        prev_stale_pairs_c = (
                                            {
                                                (sk, sv)
                                                for _, sk, sv in prev_stale_legacy_vals[
                                                    row_i
                                                ]
                                            }
                                            if (
                                                prev_stale_legacy_vals is not None
                                                and len(prev_stale_legacy_vals)
                                                == n_hh_t
                                            )
                                            else set()
                                        )
                                        new_canon_c = canonicalize_uk_constraint_pair(
                                            live_col, v_c
                                        )
                                        if new_canon_c in prev_stale_pairs_c:
                                            cur_dropped_stale_entries[row_i].add(
                                                (
                                                    col_name,
                                                    new_canon_c[0],
                                                    new_canon_c[1],
                                                )
                                            )
                                            continue
                                        cur_legacy_by_hh[row_i][live_col] = v_c
                                        cur_legacy_src_col[row_i][live_col] = col_name
                                        continue
                                    if live_col in cur_legacy_by_hh[row_i]:
                                        existing_v = cur_legacy_by_hh[row_i][live_col]
                                        if canonicalize_uk_constraint_pair(
                                            live_col, existing_v
                                        ) != canonicalize_uk_constraint_pair(
                                            live_col, v_c
                                        ):
                                            if row_has_auth_oa_tbl[row_i]:
                                                cur_auth_oa_extra_vals[row_i].append(
                                                    (col_name, live_col, v_c)
                                                )
                                                continue
                                            if (
                                                prev_stale_legacy_vals is not None
                                                and len(prev_stale_legacy_vals)
                                                == n_hh_t
                                                and prev_stale_legacy_vals[row_i]
                                            ):
                                                prev_stale_pairs_i = {
                                                    (sk, sv)
                                                    for _, sk, sv in prev_stale_legacy_vals[
                                                        row_i
                                                    ]
                                                }
                                                ex_canon = (
                                                    canonicalize_uk_constraint_pair(
                                                        live_col, existing_v
                                                    )
                                                )
                                                new_canon = (
                                                    canonicalize_uk_constraint_pair(
                                                        live_col, v_c
                                                    )
                                                )
                                                ex_is_stale = (
                                                    ex_canon in prev_stale_pairs_i
                                                )
                                                new_is_stale = (
                                                    new_canon in prev_stale_pairs_i
                                                )
                                                if new_is_stale and not ex_is_stale:
                                                    cur_dropped_stale_entries[
                                                        row_i
                                                    ].add(
                                                        (
                                                            col_name,
                                                            new_canon[0],
                                                            new_canon[1],
                                                        )
                                                    )
                                                    continue
                                                if ex_is_stale and not new_is_stale:
                                                    ex_src = cur_legacy_src_col[
                                                        row_i
                                                    ].get(live_col, live_col)
                                                    cur_dropped_stale_entries[
                                                        row_i
                                                    ].add(
                                                        (
                                                            ex_src,
                                                            ex_canon[0],
                                                            ex_canon[1],
                                                        )
                                                    )
                                                    cur_legacy_by_hh[row_i][
                                                        live_col
                                                    ] = v_c
                                                    cur_legacy_src_col[row_i][
                                                        live_col
                                                    ] = col_name
                                                    continue
                                                if ex_is_stale and new_is_stale:
                                                    ex_src = cur_legacy_src_col[
                                                        row_i
                                                    ].get(live_col, live_col)
                                                    cur_dropped_stale_entries[
                                                        row_i
                                                    ].add(
                                                        (
                                                            ex_src,
                                                            ex_canon[0],
                                                            ex_canon[1],
                                                        )
                                                    )
                                                    cur_dropped_stale_entries[
                                                        row_i
                                                    ].add(
                                                        (
                                                            col_name,
                                                            new_canon[0],
                                                            new_canon[1],
                                                        )
                                                    )
                                                    cur_legacy_by_hh[row_i].pop(
                                                        live_col, None
                                                    )
                                                    cur_legacy_src_col[row_i].pop(
                                                        live_col, None
                                                    )
                                                    cur_conflicting_stale_live_cols[
                                                        row_i
                                                    ].add(live_col)
                                                    continue
                                            if live_col == "local_authority_code":
                                                try:
                                                    res_la = resolve_oa_code(
                                                        {
                                                            "local_authority_code": existing_v,
                                                            "la_code_oa": v_c,
                                                        }
                                                    )
                                                    canon_la = str(
                                                        res_la.attributes.get(
                                                            "local_authority_code", ""
                                                        )
                                                        or ""
                                                    ).strip()
                                                    if (
                                                        canon_la
                                                        and existing_v.upper()
                                                        != canon_la.upper()
                                                    ):
                                                        cur_legacy_by_hh[row_i][
                                                            live_col
                                                        ] = existing_v
                                                    elif (
                                                        canon_la
                                                        and v_c.upper()
                                                        != canon_la.upper()
                                                    ):
                                                        cur_legacy_by_hh[row_i][
                                                            live_col
                                                        ] = v_c
                                                        cur_legacy_src_col[row_i][
                                                            live_col
                                                        ] = col_name
                                                    else:
                                                        cur_legacy_by_hh[row_i][
                                                            live_col
                                                        ] = canon_la or existing_v
                                                    continue
                                                except GeographyConflictError:
                                                    pass
                                            raise GeographyConflictError(
                                                f"Conflicting {live_col} values: "
                                                f"{existing_v!r} vs {v_c!r}."
                                            )
                                    else:
                                        cur_legacy_by_hh[row_i][live_col] = v_c
                                        cur_legacy_src_col[row_i][live_col] = col_name

                        raw_oa_list: list[str] | None = None
                        raw_oa_is_unknown: list[bool] | None = None
                        if "oa_code" in table.columns:
                            raw_oa_tokens = [
                                (
                                    v.decode("utf-8")
                                    if isinstance(v, bytes)
                                    else ("" if pd.isna(v) else str(v))
                                ).strip()
                                for v in table["oa_code"].to_numpy().tolist()
                            ]
                            raw_oa_is_unknown = [
                                s.upper() == "UNKNOWN" for s in raw_oa_tokens
                            ]
                            raw_oa_list = [
                                "" if is_u else s.upper()
                                for s, is_u in zip(raw_oa_tokens, raw_oa_is_unknown)
                            ]
                            non_empty_raw = [o for o in raw_oa_list if o]
                            if non_empty_raw:
                                check_attrs = lookup_oas(
                                    np.array(non_empty_raw, dtype=str)
                                )
                                if not check_attrs.matched.all():
                                    bad_idx = int(
                                        np.flatnonzero(~check_attrs.matched)[0]
                                    )
                                    raise GeographyConflictError(
                                        f"Unknown or invalid oa_code={non_empty_raw[bad_idx]!r} in dataset."
                                    )

                        eff_oa_list: list[str] = [""] * n_hh_t
                        next_explicit_oa: list[bool] = [False] * n_hh_t
                        next_stale_legacy_vals: list[set[tuple[str, str, str]]] = [
                            set() for _ in range(n_hh_t)
                        ]
                        inferred_rows: list[int] = []
                        explicit_move_rows: list[int] = []
                        blank_oa_with_geo_rows: list[int] = []
                        carried_constraints_by_row: dict[int, dict[str, str]] = {}
                        any_explicit_geo_row = False
                        has_prev = (
                            prev_oa_by_hh is not None and len(prev_oa_by_hh) == n_hh_t
                        )

                        for row_i in range(n_hh_t):
                            raw_o = (
                                raw_oa_list[row_i] if raw_oa_list is not None else ""
                            )
                            cur_c = cur_legacy_by_hh[row_i]
                            prev_o = prev_oa_by_hh[row_i] if has_prev else ""
                            prev_exp_oa = (
                                prev_explicit_oa_mask[row_i]
                                if has_prev and prev_explicit_oa_mask is not None
                                else False
                            )
                            prev_stale_vals = (
                                prev_stale_legacy_vals[row_i]
                                if has_prev and prev_stale_legacy_vals is not None
                                else set()
                            )
                            if raw_o:
                                eff_oa_list[row_i] = raw_o
                                next_explicit_oa[row_i] = True
                                any_explicit_geo_row = True
                                compat_c: dict[str, str] = {}
                                stale_v: set[tuple[str, str, str]] = set()
                                cur_src_cols: set[str] = set(
                                    cur_present_src_cols[row_i]
                                )
                                for src_col_k, ck, cv in [
                                    (cur_legacy_src_col[row_i].get(ck, ck), ck, cv)
                                    for ck, cv in cur_c.items()
                                ] + cur_auth_oa_extra_vals[row_i]:
                                    canon_k, canon_v = canonicalize_uk_constraint_pair(
                                        ck, cv
                                    )
                                    cur_src_cols.add(src_col_k)
                                    try:
                                        resolve_oa_code({"oa_code": raw_o, ck: cv})
                                        compat_c[ck] = cv
                                    except GeographyConflictError:
                                        # Only fields that actually conflict with
                                        # the explicit OA are stale mirrored survey
                                        # metadata; compatible fields remain valid.
                                        stale_v.add((src_col_k, canon_k, canon_v))
                                for src_col, sk, sv in prev_stale_vals:
                                    if src_col in cur_src_cols:
                                        continue
                                    try:
                                        resolve_oa_code({"oa_code": raw_o, sk: sv})
                                    except GeographyConflictError:
                                        stale_v.add((src_col, sk, sv))
                                if compat_c:
                                    carried_constraints_by_row[row_i] = compat_c
                                next_stale_legacy_vals[row_i] = stale_v
                                continue
                            if not cur_c:
                                if prev_o:
                                    eff_oa_list[row_i] = prev_o
                                    next_explicit_oa[row_i] = prev_exp_oa
                                    next_stale_legacy_vals[row_i] = (
                                        set(prev_stale_vals)
                                        | cur_dropped_stale_entries[row_i]
                                    )
                                    inferred_rows.append(row_i)
                                else:
                                    eff_oa_list[row_i] = (
                                        _resolve_uk_dataset_constraints(
                                            {"region": Region.LONDON.name}
                                        )
                                    )
                                    inferred_rows.append(row_i)
                                continue
                            if prev_o:
                                prev_raw = (
                                    prev_raw_legacy_by_hh[row_i]
                                    if prev_raw_legacy_by_hh is not None
                                    and len(prev_raw_legacy_by_hh) == n_hh_t
                                    else {}
                                )
                                cur_canon_pairs = {
                                    k: canonicalize_uk_constraint_pair(k, v)
                                    for k, v in cur_c.items()
                                }
                                repeated_stale_entries: set[tuple[str, str, str]] = set(
                                    cur_dropped_stale_entries[row_i]
                                )
                                if prev_stale_vals:
                                    prev_stale_pairs = {
                                        (sk, sv) for _, sk, sv in prev_stale_vals
                                    }
                                    stripped_c = {}
                                    repeated_c = {}
                                    for k, v in cur_c.items():
                                        if cur_canon_pairs[k] in prev_stale_pairs:
                                            repeated_c[k] = v
                                        else:
                                            stripped_c[k] = v
                                    if repeated_c and stripped_c:
                                        moved_from_prev_oa = False
                                        try:
                                            resolve_oa_code(
                                                {"oa_code": prev_o, **stripped_c}
                                            )
                                        except GeographyConflictError:
                                            moved_from_prev_oa = True
                                        if moved_from_prev_oa:
                                            compat_repeated: dict[str, Any] = {}
                                            for rk, rv in repeated_c.items():
                                                try:
                                                    resolve_oa_code(
                                                        {**stripped_c, rk: rv}
                                                    )
                                                except GeographyConflictError:
                                                    continue
                                                compat_repeated[rk] = rv
                                            if compat_repeated:
                                                try:
                                                    resolve_oa_code(
                                                        {
                                                            **stripped_c,
                                                            **compat_repeated,
                                                        }
                                                    )
                                                except GeographyConflictError:
                                                    # Mutually conflicting repeated stale
                                                    # constraints stay dropped regardless
                                                    # of column order.
                                                    compat_repeated = {}
                                                for rk, rv in compat_repeated.items():
                                                    stripped_c[rk] = rv
                                                    del repeated_c[rk]
                                    for rk in repeated_c:
                                        repeated_stale_entries.add(
                                            (
                                                cur_legacy_src_col[row_i].get(rk, rk),
                                                cur_canon_pairs[rk][0],
                                                cur_canon_pairs[rk][1],
                                            )
                                        )
                                    if len(stripped_c) < len(cur_c):
                                        cur_c = stripped_c
                                        if not cur_c:
                                            eff_oa_list[row_i] = prev_o
                                            next_explicit_oa[row_i] = prev_exp_oa
                                            next_stale_legacy_vals[row_i] = (
                                                set(prev_stale_vals)
                                                | repeated_stale_entries
                                            )
                                            inferred_rows.append(row_i)
                                            continue
                                # Candidate stale entries to carry forward: keep prior
                                # stale values for omitted/stripped source columns,
                                # plus any alternate column that just supplied a repeated
                                # stale value, retiring only source columns replaced in cur_c.
                                dropped_src_cols = {
                                    src_c for src_c, _, _ in repeated_stale_entries
                                }
                                eff_src_cols = (
                                    cur_present_src_cols[row_i] - dropped_src_cols
                                ) | {cur_legacy_src_col[row_i].get(k, k) for k in cur_c}
                                surviving_stale_cands = repeated_stale_entries | {
                                    (src_col, sk, sv)
                                    for (src_col, sk, sv) in prev_stale_vals
                                    if src_col not in eff_src_cols
                                }
                                if (
                                    raw_oa_list is not None
                                    and prev_raw
                                    and all(
                                        prev_raw.get(k) == v for k, v in cur_c.items()
                                    )
                                    and raw_oa_is_unknown is not None
                                    and raw_oa_is_unknown[row_i]
                                ):
                                    # Repeated mirrored legacy columns beside UNKNOWN OA:
                                    # carry without pinning a separate year constraint.
                                    eff_oa_list[row_i] = prev_o
                                    next_explicit_oa[row_i] = prev_exp_oa
                                    next_stale_legacy_vals[row_i] = set(
                                        surviving_stale_cands
                                    )
                                    inferred_rows.append(row_i)
                                    continue
                                if raw_oa_list is not None and not (
                                    raw_oa_is_unknown is not None
                                    and raw_oa_is_unknown[row_i]
                                ):
                                    blank_oa_with_geo_rows.append(row_i)
                                compat_key = (
                                    "compat",
                                    prev_o,
                                    tuple(sorted(cur_c.items())),
                                )
                                if compat_key in resolve_cache:
                                    eff_oa_list[row_i] = resolve_cache[compat_key]
                                    next_explicit_oa[row_i] = prev_exp_oa
                                    if surviving_stale_cands:
                                        next_stale_legacy_vals[row_i] = set(
                                            surviving_stale_cands
                                        )
                                    inferred_rows.append(row_i)
                                    carried_constraints_by_row[row_i] = dict(cur_c)
                                    any_explicit_geo_row = True
                                    continue
                                try:
                                    resolve_oa_code({"oa_code": prev_o, **cur_c})
                                    resolve_cache[compat_key] = prev_o
                                    eff_oa_list[row_i] = prev_o
                                    next_explicit_oa[row_i] = prev_exp_oa
                                    if surviving_stale_cands:
                                        next_stale_legacy_vals[row_i] = set(
                                            surviving_stale_cands
                                        )
                                    inferred_rows.append(row_i)
                                    carried_constraints_by_row[row_i] = dict(cur_c)
                                    any_explicit_geo_row = True
                                    continue
                                except GeographyConflictError:
                                    new_oa = _resolve_uk_dataset_constraints(cur_c)
                                    eff_oa_list[row_i] = new_oa
                                    explicit_move_rows.append(row_i)
                                    if surviving_stale_cands:
                                        # Retain omitted or stripped stale key-value pairs
                                        # that still conflict with the newly moved OA so
                                        # year 3+ keeps stripping them.
                                        still_stale: set[tuple[str, str, str]] = set()
                                        for src_col, sk, sv in surviving_stale_cands:
                                            try:
                                                resolve_oa_code(
                                                    {"oa_code": new_oa, sk: sv}
                                                )
                                            except GeographyConflictError:
                                                still_stale.add((src_col, sk, sv))
                                        if still_stale:
                                            next_stale_legacy_vals[row_i] = still_stale
                                    if raw_oa_list is not None and not (
                                        raw_oa_is_unknown is not None
                                        and raw_oa_is_unknown[row_i]
                                    ):
                                        carried_constraints_by_row[row_i] = dict(cur_c)
                                    any_explicit_geo_row = True
                                    continue
                            if raw_oa_list is not None and not (
                                raw_oa_is_unknown is not None
                                and raw_oa_is_unknown[row_i]
                            ):
                                blank_oa_with_geo_rows.append(row_i)
                                carried_constraints_by_row[row_i] = dict(cur_c)
                            eff_oa_list[row_i] = _resolve_uk_dataset_constraints(cur_c)
                            any_explicit_geo_row = True
                            if has_prev:
                                explicit_move_rows.append(row_i)

                        if explicit_move_rows:
                            em_slots = getattr(self, "_explicit_move_slots", None)
                            if em_slots is None:
                                em_slots = {}
                                self._explicit_move_slots = em_slots
                            em_slots.setdefault(str(year), set()).update(
                                explicit_move_rows
                            )
                        if blank_oa_with_geo_rows:
                            bo_slots = getattr(self, "_blank_oa_with_geo_slots", None)
                            if bo_slots is None:
                                bo_slots = {}
                                self._blank_oa_with_geo_slots = bo_slots
                            bo_slots.setdefault(str(year), set()).update(
                                blank_oa_with_geo_rows
                            )
                        if carried_constraints_by_row:
                            dc_slots = getattr(
                                self, "_dataset_year_geo_constraints", None
                            )
                            if dc_slots is None:
                                dc_slots = {}
                                self._dataset_year_geo_constraints = dc_slots
                            dc_slots.setdefault(str(year), {}).update(
                                carried_constraints_by_row
                            )
                        if inferred_rows:
                            slots = getattr(self, "_inferred_geo_slots", None)
                            if slots is None:
                                slots = {}
                                self._inferred_geo_slots = slots
                            slots.setdefault(str(year), set()).update(inferred_rows)

                        any_eff = any(eff_oa_list)
                        changed_from_prev = not has_prev or eff_oa_list != prev_oa_by_hh
                        if any_eff and (
                            raw_oa_list is not None
                            or any_explicit_geo_row
                            or changed_from_prev
                        ):
                            eff_oa_for_write = np.array(eff_oa_list, dtype=str)
                        if any_eff:
                            oa_attrs = lookup_oas(np.array(eff_oa_list, dtype=str))
                        prev_oa_by_hh = eff_oa_list
                        prev_explicit_oa_mask = next_explicit_oa
                        prev_stale_legacy_vals = next_stale_legacy_vals
                        prev_raw_legacy_by_hh = [dict(d) for d in cur_legacy_by_hh]

                    if (
                        entity == "household"
                        and eff_oa_for_write is not None
                        and "oa_code" not in table.columns
                        and "oa_code" in self.tax_benefit_system.variables
                    ):
                        self.set_input("oa_code", year, eff_oa_for_write)
                    for variable in table.columns:
                        if variable not in self.tax_benefit_system.variables:
                            continue
                        if variable == "oa_code" and eff_oa_for_write is not None:
                            self.set_input("oa_code", year, eff_oa_for_write)
                            continue
                        if (
                            oa_attrs is not None
                            and variable in _oa_derived_overrides
                            and oa_attrs.matched.any()
                        ):
                            if variable == "brma":
                                from microcosm.geo.countries.uk import (
                                    _uk_split_brma_maps,
                                )
                                from policyengine_uk.utils.oa_resolver import (
                                    enum_array_to_names,
                                )

                                var_obj = self.tax_benefit_system.variables[variable]
                                enum_cls = var_obj.possible_values
                                legacy_names = enum_array_to_names(
                                    table[variable].to_numpy(), enum_cls
                                )
                                oa_to_extra, _ = _uk_split_brma_maps(None)
                                split_ok = np.array(
                                    [
                                        bool(
                                            m
                                            and b
                                            in oa_to_extra.get(
                                                str(o).strip().upper(), ()
                                            )
                                        )
                                        for m, o, b in zip(
                                            oa_attrs.matched.tolist(),
                                            prev_oa_by_hh or [""] * len(legacy_names),
                                            legacy_names.tolist(),
                                        )
                                    ],
                                    dtype=bool,
                                )
                                if oa_attrs.matched.all():
                                    if split_ok.any():
                                        had_prior_split_brma = True
                                        patched = np.where(
                                            split_ok, legacy_names, oa_attrs.brma
                                        )
                                        self.set_input(
                                            variable, year, enum_cls.encode(patched)
                                        )
                                    elif had_prior_split_brma:
                                        self.set_input(
                                            variable,
                                            year,
                                            enum_cls.encode(oa_attrs.brma),
                                        )
                                    continue
                                if split_ok.any():
                                    had_prior_split_brma = True
                                patched = np.where(
                                    oa_attrs.matched & ~split_ok,
                                    oa_attrs.brma,
                                    legacy_names,
                                )
                                self.set_input(variable, year, enum_cls.encode(patched))
                                continue
                            if oa_attrs.matched.all():
                                # Canonical OA anchor governs every row; skip derived columns.
                                continue
                            # Rare partial-UNKNOWN batch where some rows have no geography at all.
                            var_obj = self.tax_benefit_system.variables[variable]
                            oa_col = getattr(oa_attrs, variable)
                            enum_cls = getattr(var_obj, "possible_values", None)
                            if enum_cls is not None:
                                from policyengine_uk.utils.oa_resolver import (
                                    enum_array_to_names,
                                )

                                legacy_names = enum_array_to_names(
                                    table[variable].to_numpy(), enum_cls
                                )
                                patched = np.where(
                                    oa_attrs.matched, oa_col, legacy_names
                                )
                                self.set_input(variable, year, enum_cls.encode(patched))
                            else:
                                legacy_str = np.array(
                                    [
                                        v.decode("utf-8")
                                        if isinstance(v, bytes)
                                        else str(v)
                                        for v in table[variable].to_numpy().tolist()
                                    ],
                                    dtype=str,
                                )
                                patched = np.where(oa_attrs.matched, oa_col, legacy_str)
                                self.set_input(variable, year, patched)
                            continue
                        self.set_input(variable, year, table[variable])
        finally:
            self._loading_dataset = False

        # Retain the dataset actually loaded, including the copied base amounts
        # and price declaration when economic assumptions were disabled.
        self.dataset = dataset
        if self.disable_economic_assumptions:
            # The loader changed these future amounts even for an external
            # multi-year dataset; they are no longer unchanged supplied inputs.
            for variable in CGT_DATASET_INPUTS:
                for year in dataset.years[1:]:
                    if variable in dataset[year].person.columns:
                        self._cgt_input_provenance.setdefault(variable, {})[
                            str(year)
                        ] = {
                            "status": "unknown",
                            "method": "model_calculation",
                            "source_period": None,
                            "projection_fingerprint": None,
                        }

    def _start_new_population(self, built_from_dataset: bool) -> None:
        """Record the new population's source, and drop what the simulation
        cached for the previous one, so rebuilding in place (e.g. a clone)
        never reads arrays sized for the old population."""
        self.built_from_dataset = built_from_dataset
        if getattr(self, "_fast_cache", None) is not None:
            self._fast_cache = {}
        if getattr(self, "_user_input_keys", None) is not None:
            # A clone shares this set with its original, so replace it.
            self._user_input_keys = set()
        # Origins and warning observations belong to the replaced population.
        # Use new containers so rebuilding a clone cannot alter its original.
        self._cgt_input_provenance = {}
        self._cgt_defaulted_periods = set()
        self._cgt_operation_inputs = set()
        self._cgt_warned_unused = False
        self._isa_income_contracts = {}
        self._savings_income_projection = None
        self._inferred_geo_slots = {}
        self._inferred_brma_slots = {}
        self._geo_barrier_slots = {}
        self._explicit_move_slots = {}
        self._blank_oa_with_geo_slots = {}
        self._dataset_year_geo_constraints = {}

    def build_from_ids(
        self,
        person_id: np.ndarray,
        person_benunit_id: np.ndarray,
        person_household_id: np.ndarray,
        benunit_id: np.ndarray,
        household_id: np.ndarray,
    ) -> None:
        """Build simulation entities from ID arrays.

        Args:
            person_id: Array of person IDs
            person_benunit_id: Array mapping persons to benefit units
            person_household_id: Array mapping persons to households
            benunit_id: Array of benefit unit IDs
            household_id: Array of household IDs

        Warns:
            EntityIdWarning: If an ID is not a whole number, or is outside the
                range of the variable that stores it, so that the stored ID
                differs from the one given.
        """
        # Every data source (DataFrame, dataset, file, URL) builds through here.
        self._start_new_population(built_from_dataset=True)
        from policyengine_core.simulations.simulation_builder import (
            SimulationBuilder,
        )  # Import here to avoid circular dependency

        # The callers store these columns as the variables' values after
        # building the entities, and exports and rebuilds read them from there.
        # The populations below take the arrays as given.
        for variable_name, ids in zip(
            ENTITY_ID_VARIABLES,
            (
                person_id,
                person_benunit_id,
                person_household_id,
                benunit_id,
                household_id,
            ),
        ):
            check_entity_ids(self.tax_benefit_system.variables[variable_name], ids)

        builder = SimulationBuilder()
        builder.populations = self.tax_benefit_system.instantiate_entities()

        # Declare entities
        builder.declare_person_entity("person", person_id)
        builder.declare_entity("benunit", np.unique(benunit_id))
        builder.declare_entity("household", np.unique(household_id))

        # Link persons to benefit units and households
        builder.join_with_persons(
            builder.populations["benunit"],
            person_benunit_id,
            np.array(["member"] * len(person_benunit_id)),
        )
        builder.join_with_persons(
            builder.populations["household"],
            person_household_id,
            np.array(["member"] * len(person_household_id)),
        )

        self.build_from_populations(builder.populations)

    def subsample(
        self,
        n: Optional[int] = None,
        frac: Optional[float] = None,
        seed=None,
        time_period=None,
        quantize_weights: bool = True,
    ) -> "Simulation":
        """Cut the simulation down to a weighted random sample of households.

        Draws ``n`` households with replacement and keeps each household
        drawn at least once, with its benefit units and people. So the sample
        holds at most ``n`` households. Only households with a positive
        weight in ``time_period`` can be drawn: with ``quantize_weights``
        (the default), each with probability proportional to that weight;
        without it, each with equal probability. A period before the first
        one the simulation was given household weights for has none, so the
        first given weights are used instead.

        Every value the simulation was given (from its dataset or through
        ``set_input``) is kept for the sampled records, for every period, and
        so is every value the model stored as its own (``set_model_value``),
        which stays the model's. So does the record of where each capital
        gains input came from, and what the dataset declared about how its
        amounts grow (its ISA income contracts and savings income series). Calculated values are dropped and recalculated
        on the sample, and the tracer starts again.

        Each supplied weight is replaced so that its total is unchanged in
        every period: a household's new weight is proportional to the number
        of times it was drawn, and also to its old weight without
        ``quantize_weights``. A zero weight stays zero. With
        ``quantize_weights``, a household's new weight in ``time_period``,
        averaged over draws, is its old one; in another period that holds
        only if the household's share of the total weight is the same there.

        ``baseline`` is replaced with a copy subsampled to the same
        households, which keeps its own policy and inputs. The baseline the
        simulation held before is left as it was, since another simulation
        (a clone of this one) can hold it too. ``dataset`` is replaced with
        the rows of the dataset the simulation was built from for the
        sampled records, with its weights rescaled in the same way. Like the
        dataset before, it holds whole years only, and not values set with
        ``set_input`` after the simulation was built.

        Args:
            n: The number of households to draw.
            frac: The number to draw as a share of all households, used when
                ``n`` is not given.
            seed: A number or text that fixes the draw. The same seed always
                draws the same households; without one, a fixed seed is used.
            time_period: Draw households by their weight in this period.
                Defaults to the default calculation period.
            quantize_weights: If false, draw households with a positive
                weight with equal probability, and make a household's new
                weight proportional to its old weight times the number of
                times it was drawn.

        Returns:
            This simulation, subsampled.
        """
        return subsample_simulation(
            self,
            n=n,
            frac=frac,
            seed=seed,
            time_period=time_period,
            quantize_weights=quantize_weights,
        )

    def move_values(self, variable_donor: str, variable_target: str) -> None:
        """Move values from one variable to another across all branches.

        Used for behavioral response modeling where original values need
        to be preserved.

        Args:
            variable_donor: Variable to move values from
            variable_target: Variable to move values to
        """
        for simulation in list(self.branches.values()) + [self]:
            holder = simulation.get_holder(variable_donor)
            for known_period in holder.get_known_periods():
                array = holder.get_array(known_period)
                simulation.set_input(variable_target, known_period, array)
                if (
                    variable_donor in CGT_DATASET_INPUTS
                    and variable_target in CGT_INPUTS
                ):
                    origin = simulation._cgt_input_provenance.get(
                        variable_donor, {}
                    ).pop(str(known_period), self._cgt_supplied_record())
                    simulation._cgt_input_provenance.setdefault(variable_target, {})[
                        str(known_period)
                    ] = copy.deepcopy(origin)
                holder.delete_arrays(known_period)

    def calculate_all(self, year: int) -> None:
        person, benunit, household = (
            pd.DataFrame(),
            pd.DataFrame(),
            pd.DataFrame(),
        )
        period = str(year)
        for variable in self.tax_benefit_system.variables.values():
            entity = variable.entity.key
            result = self.calculate(variable.name, period).values
            if entity == "person":
                person[variable.name] = result
            elif entity == "benunit":
                benunit[variable.name] = result
            elif entity == "household":
                household[variable.name] = result

        person = MicroDataFrame(person, weights="person_weight")
        benunit = MicroDataFrame(benunit, weights="benunit_weight")
        household = MicroDataFrame(household, weights="household_weight")

        return UKSingleYearDataset(
            person=person,
            benunit=benunit,
            household=household,
            fiscal_year=year,
            savings_income_projection=getattr(self, "_savings_income_projection", None),
        )

    def _calculate(self, variable_name: str, period: Period = None):
        # Core requires an indexed input to have no formula. Keep the legacy
        # CPI declaration, but carry split dataset BSP nominally after the
        # materialized horizon, including through Core's monthly conversion.
        if (
            variable_name == "bsp_reported"
            and period is not None
            and period.unit == "year"
            and period.size == 1
            and built_from_data(self)
        ):
            variable = self.tax_benefit_system.get_variable(variable_name)
            holder = self.get_holder(variable_name)
            inputs = holder.get_input_periods(self.branch_name)
            if (
                not variable.formulas
                and not variable.is_neutralized
                and variable.uprating
                == "gov.economic_assumptions.indices.obr.consumer_price_index"
                and period not in inputs
            ):
                source = max(
                    (
                        known
                        for known in inputs
                        if known.unit == "year" and known.start < period.start
                    ),
                    key=lambda known: (known.start, known.stop),
                    default=None,
                )
                if source is not None:
                    split = all(
                        source
                        in self.get_holder(name).get_input_periods(self.branch_name)
                        for name in BEREAVEMENT_SPLIT_INPUTS
                    )
                    # Track both dependencies even when either input is absent.
                    # Calculated defaults do not declare a completed split.
                    for name in BEREAVEMENT_SPLIT_INPUTS:
                        self.calculate(name, source)
                    if split:
                        return self.calculate(variable_name, source)
        return super()._calculate(variable_name, period)

    def calculate(
        self,
        variable_name: str = None,
        period: str = None,
        map_to: str = None,
        decode_enums: bool = False,
    ):
        if self._cgt_calculation_depth == 0 and self._external_input_change_pending:
            self._external_input_change_pending = False
            drop_calculated_values(self)
        if variable_name is None:
            return self.calculate_all()
        tracer: SimpleTracer = self.tracer
        if len(tracer.stack) == 0:
            # Only decode enums to string values when we're not within
            # the simulation tree.
            decode_enums = True

        if period is None:
            period = self.default_calculation_period

        period = period_(period)

        projection = self.tax_benefit_system.capital_gains_projection
        if projection is not None and variable_name in CGT_INPUTS:
            holder = self.get_holder(variable_name)
            annual_period = period.this_year
            if holder.get_array(annual_period, self.branch_name) is None:
                earlier_inputs = [
                    p
                    for p in holder.get_input_periods(self.branch_name)
                    if p.unit == "year"
                    and p.start < annual_period.start
                    and holder.get_array(p, self.branch_name) is not None
                ]
                if earlier_inputs:
                    source_year = max(p.start.year for p in earlier_inputs)
                    projection.validate_span(source_year, annual_period.start.year)

        if variable_name in SUPPLIED_INPUT_VARIABLES:
            # Rebuilding the populations leaves the input records of the
            # replaced holders behind (policyengine-core#605). Forget a record
            # whose stored value is gone before the engine can refill the
            # period with a carried-over value that the record would pass off
            # as supplied.
            drop_missing_supplied_inputs(self, variable_name)

        draw_source = _UNCHECKED
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            # A stored draw: decide which supplied input core reads, after the
            # cleanups above and before core, and never answer from the fast
            # cache, which can outlive the value the check examined.
            draw_source = input_source(
                self.get_variable_population(variable_name), variable_name, period
            )
            fast_cache = getattr(self, "_fast_cache", None)
            if fast_cache:
                fast_cache.pop((variable_name, period), None)

        outer_calculation = self._cgt_calculation_depth == 0
        if outer_calculation:
            self._cgt_operation_inputs = set()
        record = None
        neutralized = False
        if variable_name in CGT_INPUTS:
            neutralized = self._cgt_is_neutralized(variable_name, period)
            record = self._cgt_calculation_record(variable_name, period, neutralized)
        self._cgt_calculation_depth += 1
        try:
            with calculation():
                if draw_source is _UNCHECKED or draw_source is None:
                    result = super().calculate(
                        variable_name, period, map_to=map_to, decode_enums=decode_enums
                    )
                else:
                    result = self._calculate_source_backed_draw(
                        variable_name, period, draw_source, map_to
                    )
            if record is not None:
                if neutralized:
                    self._cgt_defaulted_periods.add((variable_name, str(period)))
                else:
                    self._cgt_input_provenance.setdefault(variable_name, {})[
                        str(period)
                    ] = record
                self._cgt_operation_inputs.add((variable_name, str(period)))
        finally:
            self._cgt_calculation_depth -= 1
        if outer_calculation and self._cgt_operation_inputs:
            for input_period in sorted({p for _, p in self._cgt_operation_inputs}):
                self._warn_unused_cgt_projection(period_(input_period))
        return result

    def _calculate_source_backed_draw(self, variable_name, period, source, map_to):
        """Core's answer for a stored draw with a supplied source, checked
        against that source before it is mapped or returned."""
        raw = super().calculate(variable_name, period, map_to=None, decode_enums=False)
        check_draw_answer(self, variable_name, period, source, raw)
        if map_to is not None:
            entity = self.tax_benefit_system.get_variable(variable_name).entity.key
            return self.map_result(raw, entity, map_to)
        return raw

    def calculate_add(self, variable_name: str, period: Period = None, *args, **kwargs):
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            check_option_request(self, variable_name, "calculate_add")
        with calculation():
            return super().calculate_add(variable_name, period, *args, **kwargs)

    def calculate_divide(
        self, variable_name: str, period: Period = None, *args, **kwargs
    ):
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            check_option_request(self, variable_name, "calculate_divide")
        with calculation():
            return super().calculate_divide(variable_name, period, *args, **kwargs)

    def calculate_output(self, variable_name: str, period: Period = None):
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            check_option_request(self, variable_name, "calculate_output")
        with calculation():
            return super().calculate_output(variable_name, period)

    def apply_dynamics(self, year: int):
        """Apply dynamics to the simulation for a specific year.

        Args:
            year: Year to apply dynamics for
        """
        # Apply OBR labour supply dynamics if enabled
        from policyengine_uk.dynamics.labour_supply import (
            apply_labour_supply_responses,
        )

        return apply_labour_supply_responses(self, year=str(year))

    def get_variable_dependencies(self, variable_name: str, depth: int = 1):
        if self._variable_dependencies is None:
            self._variable_dependencies = {}
            self._example_simulation = Simulation(
                situation={
                    "age": 30,
                },
                trace=True,
            )
            self._example_simulation.calculate("hbai_household_net_income")
            for variable in self._example_simulation.tax_benefit_system.variables:
                try:
                    dependencies = get_variable_dependencies(
                        variable, self._example_simulation
                    )
                    self._variable_dependencies[variable] = dependencies
                except Exception as e:
                    self._variable_dependencies[variable] = []

        if variable_name not in self._variable_dependencies:
            raise ValueError(
                f"Variable '{variable_name}' not found in simulation dependencies."
            )
        dependencies = self._variable_dependencies[variable_name]

        if depth <= 1:
            return dependencies

        all_dependencies = set(dependencies)
        for dep in dependencies:
            try:
                sub_dependencies = self.get_variable_dependencies(dep, depth - 1)
                all_dependencies.update(sub_dependencies)
            except ValueError:
                continue
        return list(all_dependencies)

    def compare(
        self,
        other: "Simulation",
        variables: list[str] = None,
        period: str = None,
        change_only: bool = False,
    ):
        """Compare two simulations for a specific variable list.

        Args:
            other: Another Simulation instance to compare against
            variables: List of variable names to compare. If None, compares all variables.

        Returns:
            DataFrame with comparison results
        """

        if variables is None:
            variables = self.input_variables + [
                "hbai_household_net_income",
            ]

        df_self = self.calculate_dataframe(variables, period=period)
        df_other = other.calculate_dataframe(variables, period=period)

        df_combined = pd.concat([df_self, df_other], axis=1, keys=["self", "other"])
        # Reset columns, then order by variable name first then self/other
        df_combined.columns = [f"{var}_{entity}" for entity, var in df_combined.columns]
        # Add change where applicable (numeric only)
        for variable in variables:
            self_col = f"{variable}_self"
            other_col = f"{variable}_other"
            try:
                df_combined[f"{variable}_change"] = (
                    df_combined[other_col] - df_combined[self_col]
                )
            except:
                # For other data types, use XOR
                df_combined[f"{variable}_change"] = (
                    df_combined[other_col] != df_combined[self_col]
                )
        columns = []

        for variable in variables:
            columns.extend(
                [
                    f"{variable}_self",
                    f"{variable}_other",
                    f"{variable}_change",
                ]
            )

        if change_only:
            variables_to_include = []
            for variable in variables:
                if df_combined[f"{variable}_change"].mean() > 0:
                    variables_to_include.extend(
                        [
                            f"{variable}_self",
                            f"{variable}_other",
                            f"{variable}_change",
                        ]
                    )
            columns = variables_to_include
        return df_combined[columns]
