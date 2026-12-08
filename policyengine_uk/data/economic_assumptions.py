from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.capital_gains_projection import (
    CGT_DATASET_INPUTS,
    CGT_INDEX_PATH,
)
from policyengine_uk.data.savings_income_projection import (
    DEFAULT_SAVINGS_INCOME_PROJECTION,
    OBR_SAVINGS_INCOME_2022_2025,
    SAVINGS_INCOME_SERIES_YEARS,
    uniform_savings_income_projection,
    validate_savings_income_projection,
)
from policyengine_uk.data.isa_income import (
    ISA_INTEREST,
    NON_CASH_ISA_INTEREST,
    SAVINGS_INTEREST,
    TAX_FREE_INTEREST,
    _align_person_values,
    _inherited_isa_for,
    _inherited_non_cash_isa_detail_for,
    _norm_id_key,
    _scale_non_cash_isa_detail,
    effective_tax_free,
    gross_interest,
    interest_values,
    legacy_projection_source,
    ordinary_interest,
)

import hashlib
from types import MappingProxyType
from typing import Any

import yaml
from policyengine_core.parameters import ParameterNode
from policyengine_core.simulations.simulation import _uprating_index_value
from pathlib import Path
import numpy as np
import pandas as pd
import logging

from policyengine_uk.utils.stochastic import splitmix64_uniform
from policyengine_uk.utils.stored_draws import (
    STUDENT_LOAN_TAKE_UP,
    check_boolean_input,
)

# Approximate take-up rate for assigning loans to tertiary-educated NONE people.
# This represents P(has loan AND earning above threshold | tertiary educated).
# Derived from SLC forecasts (~4M Plan 2 above threshold) vs UK graduate
# population (~8-10M in relevant age bands), giving roughly 40-50%.
# We use a conservative 0.4 as many graduates have paid off loans or earn
# below threshold.
_GRADUATE_LOAN_TAKE_UP = 0.4

_ENGLAND_REGIONS = {
    "NORTH_EAST",
    "NORTH_WEST",
    "YORKSHIRE",
    "EAST_MIDLANDS",
    "WEST_MIDLANDS",
    "EAST_OF_ENGLAND",
    "LONDON",
    "SOUTH_EAST",
    "SOUTH_WEST",
}

_PLAN1_WRITEOFF_YEARS = 29
# Plan 1 loans first paid before 1 September 2006 (the 2005 and earlier
# intakes) are written off at 65 instead (GOV.UK, "When your student loan
# gets written off or cancelled").
_PLAN1_LAST_AGE_65_WRITEOFF_UNI_START = 2005
_PLAN1_WRITEOFF_AGE = 65

# The first university intakes of income-contingent (Plan 1), Plan 2 and
# Plan 5 loans. The oldest holder of a plan in the year the data describe
# started university in its first intake, at 18.
_PLAN1_FIRST_UNI_START = 1998
_PLAN2_FIRST_UNI_START = 2012
_PLAN5_FIRST_UNI_START = 2023

# Salt for the student loan take-up draws, keyed on person_id. Other salts of
# splitmix64_uniform are used by variable formulas.
_STUDENT_LOAN_DRAW_SALT = 3

# The council tax growth series (a child of
# gov.economic_assumptions.yoy_growth.obr.council_tax) for each Region label.
# Northern Ireland has no council tax (the Local Government Finance Act 1992
# does not extend there; it levies domestic rates, carried in domestic_rates),
# OBR forecasts council tax for England, Scotland and Wales only, and the FRS
# gives Northern Ireland households none. So it has no series, and any council
# tax a dataset does give them is held flat. An unknown region takes England's
# series, the nearest to a Great Britain one: England raises 89% of the council
# tax OBR forecasts for 2025-26.
_COUNCIL_TAX_GROWTH_SERIES = {
    **dict.fromkeys(_ENGLAND_REGIONS, "england"),
    "WALES": "wales",
    "SCOTLAND": "scotland",
    "NORTHERN_IRELAND": None,
    "UNKNOWN": "england",
}

# The growth series (under gov.economic_assumptions.yoy_growth) of each Region
# label's water and sewerage charges (#2501). Ofwat's series is the average
# household bill in England and Wales. Scottish Water's charges follow limits
# set by the Water Industry Commission for Scotland. Northern Ireland has no
# domestic water charges, so any a dataset gives its households are held flat.
# Past PROJECTION_END_YEAR, policyengine-core grows the column by the index
# its variable declares (Ofwat's) in every country.
# An unknown region takes the England and Wales series, which covers most
# households in Great Britain.
WATER_BILLS_GROWTH = "gov.economic_assumptions.yoy_growth"
_WATER_GROWTH_SERIES = {
    **dict.fromkeys(_ENGLAND_REGIONS, "ofwat.water_bills"),
    "WALES": "ofwat.water_bills",
    "SCOTLAND": "scottish_water.water_bills",
    "NORTHERN_IRELAND": None,
    "UNKNOWN": "ofwat.water_bills",
}
# Inputs uprated by country in this module rather than through
# uprating_indices.yaml, so the index their variable declares must not grow
# them a second time after LEGACY_PROJECTION_END_YEAR.
COUNTRY_UPRATED_INPUTS = frozenset({"water_and_sewerage_charges"})

# Savings income (savings interest, ISA interest and other investment income)
# grows in dataset projection by the path the dataset declares it was
# calibrated to (savings_income_projection.py). Under the
# obr_savings_income_2022_2025 rule that is the OBR's savings income forecast
# per person from 2022-23 to 2025-26, and GDP per head in other years, like
# dividends and the other capital incomes. The OBR's series rises 35.0% in
# 2024-25 and 0.6% in 2025-26, where GDP per head rises 4.0% and 4.6%. It
# starts in 2022-23, so earlier years keep GDP per head rather than the
# parameter's backdated first value. A dataset that declares no rule grows
# savings income by GDP per head in every year, as before.
SAVINGS_INCOME_GROWTH = (
    "gov.economic_assumptions.yoy_growth.obr.per_capita.savings_income"
)
GDP_PER_HEAD_GROWTH = "gov.economic_assumptions.yoy_growth.obr.per_capita.gdp"
SAVINGS_INCOME_GROWTH_FIRST_YEAR, SAVINGS_INCOME_GROWTH_LAST_YEAR = (
    SAVINGS_INCOME_SERIES_YEARS[OBR_SAVINGS_INCOME_2022_2025]
)


def growth_rate(
    parameters: ParameterNode,
    index_name: str,
    year,
    savings_income_projection: str = DEFAULT_SAVINGS_INCOME_PROJECTION,
) -> float:
    """Growth into ``year`` by the uprating_indices.yaml series ``index_name``.

    The savings income series applies only in the years the dataset's
    ``savings_income_projection`` rule gives it; GDP per head serves the
    other years, and every year under the default rule.
    """
    if index_name == SAVINGS_INCOME_GROWTH:
        years = SAVINGS_INCOME_SERIES_YEARS[
            validate_savings_income_projection(savings_income_projection)
        ]
        if years is None or not years[0] <= int(str(year)[:4]) <= years[1]:
            index_name = GDP_PER_HEAD_GROWTH
    return parameters.get_child(index_name)(year)


# The last year a single-year dataset is projected to: 2032, fiscal year
# 2032-33. An OBR forecast runs five years past the fiscal year it is made in,
# so one made in 2026-27 ends in 2031-32 (year 2031). yoy_growth.yaml holds the
# October 2026 forecast, which ends in 2031-32. Move this on as forecasts move.
#
# Every year up to here is a dataset year, grown from the year before by
# apply_single_year_uprating. A growth series with no value for a year grows
# at its latest rate, so a series that the October 2026 forecast ends in 2031
# holds its 2031-32 rate in 2032-33, and one that ends in 2030 (mortgage
# interest) holds its 2030-31 rate in 2031-32 and 2032-33.
#
# Past this year policyengine-core serves each stored input from the last
# projected year. An input whose variable has a formula is calculated by it
# instead (pension_credit_reported_capital reads benunit_reported_capital,
# which the Enhanced FRS does not store, so it falls to -1); one whose
# variable has an `uprating` attribute is scaled by that index; any other,
# rent and council tax among them, is held at its last projected value.
# Simulation grows the household totals in STORED_HOUSEHOLD_TOTALS itself.
# A finite CGT scenario can shorten the whole dataset horizon; it never
# extends beyond the evidence declared by that scenario.
PROJECTION_END_YEAR = 2032

# Household totals that sum person inputs (`adds`) but that a dataset can
# store itself (#2740), each with the parts it stands for. For a year with no
# stored total, Core runs the sum, which falls to zero in data that store
# only the total, and Core does not let a variable declare both `adds` and
# `uprating`. So in a simulation built from data, Simulation grows the latest
# earlier stored total by the index its parts declare, as Core grows the
# parts, while the total still means what the data stored: a sum of exactly
# these parts, each a plain input. Core sums the parts where a reform changes
# that sum or a part, where the data hold no total for that year or an
# earlier one, or where they hold the parts for a later year than the total.
STORED_HOUSEHOLD_TOTALS = MappingProxyType(
    {
        "cash_isa": frozenset({"cash_isa_balance"}),
        "stocks_and_shares_isa": frozenset({"stocks_and_shares_isa_balance"}),
        "household_lifetime_isa_balance": frozenset({"lifetime_isa_balance"}),
    }
)

# Before this horizon was extended, Core uprated unmapped inputs from 2030.
# Preserve that behavior in the newly materialized years without changing
# projections for earlier years. Correcting historical mapping omissions is
# a separate change. Energy has its own declaration-aware projection below,
# so it must not also grow through the generic variable-index fallback.
LEGACY_PROJECTION_END_YEAR = 2030
DECLARED_ENERGY_INPUTS = frozenset(
    {
        "domestic_energy_consumption",
        "electricity_consumption",
        "gas_consumption",
    }
)
DATASET_UPRATING_EXCLUSIONS = DECLARED_ENERGY_INPUTS
# Both separated benefits must be explicit before BSP can be held nominally flat.
BEREAVEMENT_SPLIT_INPUTS = frozenset(
    {"war_widows_pension_reported", "widowed_parents_allowance_reported"}
)
# Inputs that describe only the year they are stored for, so are not carried
# into projected years. Unused annual allowance comes from the three tax years
# before this one (Finance Act 2004 s. 228A), a window that moves each year; a
# projected year uses the variable's own estimate instead (#2523).
YEAR_SPECIFIC_INPUTS = frozenset({"unused_pension_annual_allowance"})


def stored_total_uprating(tax_benefit_system, name: str) -> str | None:
    """The index that grows a stored household total: its parts' ``uprating``.

    Growing the total like its parts keeps a stored total equal to the sum it
    replaces. ``None`` holds the total flat, as Core holds parts with no
    ``uprating``. Parts that declare different indices raise ``ValueError``.
    """
    indices = {
        tax_benefit_system.variables[part].uprating
        for part in tax_benefit_system.variables[name].adds
    }
    if len(indices) != 1:
        raise ValueError(
            f"The parts of {name} declare different uprating indices: "
            f"{sorted(map(str, indices))}."
        )
    return indices.pop()


def _unmapped_uprating_indices(uprating):
    from policyengine_uk.system import system

    mapped = {variable for variables in uprating.values() for variable in variables}
    return {
        name: variable.uprating
        for name, variable in system.variables.items()
        if variable.uprating is not None
        and name not in mapped
        and name not in DATASET_UPRATING_EXCLUSIONS
        and name not in COUNTRY_UPRATED_INPUTS
    }


COUNCIL_TAX_GROWTH = "gov.economic_assumptions.yoy_growth.obr.council_tax"
SCOTTISH_COUNCIL_TAX_GROWTH_LIMIT = "gov.contrib.scotland.council_tax_growth_limit"
SOCIAL_RENT_GROWTH = "gov.economic_assumptions.yoy_growth.obr.social_rent"
PRIVATE_RENT_GROWTH = "gov.economic_assumptions.yoy_growth.ons.private_rental_prices"
RESIDENTIAL_PROPERTY_INDEX = "gov.economic_assumptions.indices.obr.house_prices"
ENERGY_PRICES = "gov.economic_assumptions.energy_prices"
# The annual energy price index that projects each declared input.
ENERGY_PRICE_SERIES = {
    "electricity_consumption": "electricity",
    "gas_consumption": "gas",
    "domestic_energy_consumption": "electricity_gas_and_solid_fuels",
}
RESIDENTIAL_PROPERTY_INPUTS = (
    "main_residence_value",
    "other_residential_property_value",
)


def _uprating_index_map() -> dict:
    with open(Path(__file__).parent / "uprating_indices.yaml", "r") as f:
        return yaml.safe_load(f)


def uprating_input_paths() -> list:
    """Every parameter path the dataset uprating reads.

    ``apply_single_year_uprating`` and the functions it calls read these, and
    no other parameters: the growth rates in ``uprating_indices.yaml``, the
    council tax and rent series, the Scottish council tax growth limit, the
    cumulative residential property index,
    the annual energy price indices, the indices of the input variables that
    file leaves out (after ``LEGACY_PROJECTION_END_YEAR``) and the capital
    gains projection's metadata (``CGT_INDEX_PATH``). A path may name a node
    (the regional private rent series), which covers its parameters.
    """
    uprating = _uprating_index_map()
    series = {value for value in _COUNCIL_TAX_GROWTH_SERIES.values() if value}
    water_series = {value for value in _WATER_GROWTH_SERIES.values() if value}
    return sorted(
        set(uprating)
        | {f"{COUNCIL_TAX_GROWTH}.{name}" for name in series}
        | {f"{WATER_BILLS_GROWTH}.{name}" for name in water_series}
        | {
            SCOTTISH_COUNCIL_TAX_GROWTH_LIMIT,
            SOCIAL_RENT_GROWTH,
            PRIVATE_RENT_GROWTH,
            CGT_INDEX_PATH,
            RESIDENTIAL_PROPERTY_INDEX,
            f"{ENERGY_PRICES}.calendar_year",
            f"{ENERGY_PRICES}.fiscal_year",
        }
        | set(_unmapped_uprating_indices(uprating).values())
    )


def uprating_input_fingerprint(parameters: ParameterNode) -> str:
    """A digest of the parameter values the dataset uprating reads.

    Two parameter trees with the same fingerprint uprate a dataset
    identically, so an uprated dataset can be shared between them. It covers
    each read parameter's full timeline and the capital gains projection's
    metadata.
    """
    from policyengine_core.parameters import Parameter

    parts = []
    for path in uprating_input_paths():
        try:
            node = parameters.get_child(path)
        except ValueError:
            parts.append((path, None))
            continue
        leaves = (
            [node]
            if isinstance(node, Parameter)
            else [p for p in node.get_descendants() if isinstance(p, Parameter)]
        )
        for leaf in sorted(leaves, key=lambda leaf: leaf.name):
            parts.append(
                (
                    leaf.name,
                    tuple(
                        (entry.instant_str, repr(entry.value))
                        for entry in leaf.values_list
                    ),
                )
            )
        if path == CGT_INDEX_PATH:
            parts.append((path, repr((node.metadata or {}).get("projection"))))
    return hashlib.sha256(repr(parts).encode()).hexdigest()


def extend_single_year_dataset(
    dataset: UKSingleYearDataset,
    tax_benefit_system_parameters: ParameterNode,
    end_year: int | None = None,
) -> UKMultiYearDataset:
    """Project a supplied year to the shared default within any finite CGT span."""
    # A normalized legacy export still projects the original gross amount.
    dataset = legacy_projection_source(dataset)
    future_template = dataset.copy()
    for attr in (
        "_inherited_isa",
        "_inherited_isa_person_ids",
        "_inherited_isa_source",
        "_inherited_non_cash_isa_detail",
        "_inherited_non_cash_isa_detail_person_ids",
    ):
        if hasattr(future_template, attr):
            delattr(future_template, attr)
    start_ds = dataset
    from policyengine_uk.data.isa_income import (
        ISA_INTEREST,
        TAX_FREE_INTEREST,
        _inherited_isa_for,
    )

    assign_cols: dict[str, np.ndarray] = {}
    if NON_CASH_ISA_INTEREST not in start_ds.person.columns:
        inh_detail = _inherited_non_cash_isa_detail_for(start_ds)
        if inh_detail is not None:
            assign_cols[NON_CASH_ISA_INTEREST] = np.asarray(inh_detail, dtype=float)
    if (
        ISA_INTEREST not in start_ds.person.columns
        and TAX_FREE_INTEREST not in start_ds.person.columns
        and NON_CASH_ISA_INTEREST not in start_ds.person.columns
        and getattr(start_ds, "_inherited_isa_source", None) != "detail"
    ):
        inh_isa_tot = _inherited_isa_for(start_ds)
        if inh_isa_tot is not None:
            assign_cols[ISA_INTEREST] = np.asarray(inh_isa_tot, dtype=float)
    if assign_cols:
        start_ds = start_ds.copy()
        start_ds.person = start_ds.person.assign(**assign_cols)
    # Extend years and uprate
    start_year = int(start_ds.time_period)
    if end_year is None:
        projection = tax_benefit_system_parameters.get_child(CGT_INDEX_PATH).metadata[
            "projection"
        ]
        end_year = max(
            start_year,
            min(PROJECTION_END_YEAR, projection.get("end_year", PROJECTION_END_YEAR)),
        )
    datasets = [start_ds]
    for year in range(start_year + 1, end_year + 1):
        next_year = future_template.copy()
        next_year.time_period = str(year)
        datasets.append(next_year)
    multi_year_dataset = UKMultiYearDataset(datasets=datasets)
    return apply_uprating(
        multi_year_dataset,
        tax_benefit_system_parameters=tax_benefit_system_parameters,
        copy=False,
    )


def _materialize_in_place_enum_tables(
    dataset: UKSingleYearDataset | UKMultiYearDataset,
) -> None:
    """Decode any pre-encoded int16 enum columns back onto underlying tables before in-place mutation.

    ``UKSingleYearDataset.{person,benunit,household}`` return detached decoded copies while
    ``_enum_columns`` references columns in those tables, so in-place uprating assignments
    like ``getattr(current_year, table_name)[variable] = ...`` would silently write to a
    throwaway copy unless materialized first.
    """
    singles = (
        list(dataset.datasets.values())
        if isinstance(dataset, UKMultiYearDataset)
        else [dataset]
    )
    for ds in singles:
        enum_cols = getattr(ds, "_enum_columns", None)
        if not enum_cols:
            continue
        for table_name in ("person", "benunit", "household"):
            raw_df = getattr(ds, f"_{table_name}", None)
            if raw_df is None:
                continue
            table_enum_cols = [c for c in raw_df.columns if c in enum_cols]
            if table_enum_cols:
                setattr(ds, table_name, ds._decode_enum_df(raw_df))
                for c in table_enum_cols:
                    enum_cols.pop(c, None)


def normalize_nullable_uk_geo_columns(
    dataset: UKSingleYearDataset | UKMultiYearDataset,
    tax_benefit_system: Any = None,
    *,
    in_place: bool = False,
) -> UKSingleYearDataset | UKMultiYearDataset:
    """Replace missing/NA values in UK geography constraint columns before dataset validation."""
    from policyengine_uk.utils.oa_resolver import (
        UK_GEOGRAPHY_CONSTRAINT_VARIABLES,
        _uk_enum_classes,
        enum_array_to_names,
    )

    enum_cls_map = _uk_enum_classes()

    _uk_nullable_aliases = {
        "region_name": "region",
        "la_code": "local_authority_code",
    }

    def _clean_single(ds: UKSingleYearDataset) -> UKSingleYearDataset:
        hh = ds.household
        candidate_cols = [
            c
            for c in hh.columns
            if c in UK_GEOGRAPHY_CONSTRAINT_VARIABLES or c in _uk_nullable_aliases
        ]
        if not candidate_cols:
            return ds
        dirty_cols: list[str] = []
        for col in candidate_cols:
            series = hh[col]
            if pd.isna(series).any():
                dirty_cols.append(col)
                continue
            live_col = _uk_nullable_aliases.get(col, col)
            enum_cls = enum_cls_map.get(live_col)
            if enum_cls is not None:
                if pd.api.types.is_float_dtype(series.dtype):
                    dirty_cols.append(col)
                    continue
                if pd.api.types.is_object_dtype(
                    series.dtype
                ) or pd.api.types.is_string_dtype(series.dtype):
                    members = getattr(enum_cls, "_member_map_", {})
                    raw_items = series.to_numpy(dtype=object, na_value=None).tolist()
                    if any(
                        isinstance(v, (float, np.floating))
                        or (
                            isinstance(v, (str, bytes))
                            and str(v).strip() not in members
                        )
                        for v in raw_items
                    ):
                        dirty_cols.append(col)
        if not dirty_cols:
            return ds
        ds_copy = ds if in_place else ds.copy()
        if in_place:
            _materialize_in_place_enum_tables(ds_copy)
        hh_target = ds_copy._household
        for col in dirty_cols:
            live_col = _uk_nullable_aliases.get(col, col)
            enum_cls = enum_cls_map.get(live_col)
            if enum_cls is not None:
                hh_target[col] = enum_array_to_names(hh[col], enum_cls).astype(object)
            else:
                raw_vals = hh[col].to_numpy(dtype=object, na_value=None)
                cleaned: list[str] = []
                for v in raw_vals.tolist():
                    if v is None or (
                        not isinstance(v, (str, bytes)) and bool(pd.isna(v))
                    ):
                        cleaned.append("")
                    else:
                        cleaned.append(
                            (
                                v.decode("utf-8") if isinstance(v, bytes) else str(v)
                            ).strip()
                        )
                hh_target[col] = np.array(cleaned, dtype=object)
            if hasattr(ds_copy, "_enum_columns"):
                ds_copy._enum_columns.pop(col, None)
        return ds_copy

    if isinstance(dataset, UKMultiYearDataset):
        updated: dict[int, UKSingleYearDataset] = {}
        changed = False
        for yr, single in dataset.datasets.items():
            cleaned_s = _clean_single(single)
            updated[yr] = cleaned_s
            if cleaned_s is not single:
                changed = True
        if in_place:
            return dataset
        return (
            UKMultiYearDataset(datasets=list(updated.values())) if changed else dataset
        )
    return _clean_single(dataset)


def apply_uprating(
    dataset: UKMultiYearDataset,
    tax_benefit_system_parameters: ParameterNode = None,
    copy: bool = True,
):
    from policyengine_uk.system import system

    if not isinstance(dataset, UKMultiYearDataset):
        raise TypeError("dataset must be of type UKMultiYearDataset.")

    if copy:
        dataset = dataset.copy()

    from typing import Any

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

    _materialize_in_place_enum_tables(dataset)
    dataset = normalize_nullable_uk_geo_columns(dataset, in_place=True)

    first_year = min(dataset.datasets.keys())
    enum_cls_map = _uk_enum_classes()
    carried_oa_by_id: dict[Any, str] = {}
    carried_oa_pos: np.ndarray | None = None
    carried_region_by_id: dict[Any, str] = {}
    carried_region_pos: np.ndarray | None = None
    prev_raw_legacy_by_id: dict[Any, dict[str, Any]] = {}
    prev_raw_legacy_pos: list[dict[str, Any]] | None = None
    stale_legacy_vals_by_id: dict[Any, set[tuple[str, str, str]]] = {}
    stale_legacy_vals_pos: list[set[tuple[str, str, str]]] | None = None

    def _stale_vals_for_oa(
        oa_s: str,
        leg: dict[str, Any],
        prev_stale: set[tuple[str, str, str]] | None = None,
        extra_entries: list[tuple[str, str, str]] | None = None,
        src_cols_map: dict[str, str] | None = None,
    ) -> set[tuple[str, str, str]]:
        stale: set[tuple[str, str, str]] = set()
        if not oa_s:
            return stale
        cur_src_cols: set[str] = set()
        entries = [
            ((src_cols_map or {}).get(ck, ck), ck, cv) for ck, cv in leg.items()
        ] + list(extra_entries or ())
        for src_col_k, ck, cv in entries:
            canon_k, canon_v = canonicalize_uk_constraint_pair(ck, cv)
            cur_src_cols.add(src_col_k)
            try:
                resolve_oa_code({"oa_code": oa_s, ck: cv})
            except GeographyConflictError:
                stale.add((src_col_k, canon_k, canon_v))
        if prev_stale:
            for src_col, sk, sv in prev_stale:
                if src_col in cur_src_cols:
                    continue
                try:
                    resolve_oa_code({"oa_code": oa_s, sk: sv})
                except GeographyConflictError:
                    stale.add((src_col, sk, sv))
        return stale

    def _filter_stale_pairs_for_oa(
        oa_s: str,
        pairs: set[tuple[str, str, str]],
    ) -> set[tuple[str, str, str]]:
        if not oa_s or not pairs:
            return set()
        out_p: set[tuple[str, str, str]] = set()
        for src_col, sk, sv in pairs:
            try:
                resolve_oa_code({"oa_code": oa_s, sk: sv})
            except GeographyConflictError:
                out_p.add((src_col, sk, sv))
        return out_p

    def _strip_repeated_stale(
        all_entries: list[tuple[str, str, str]],
        stale_vals: set[tuple[str, str, str]],
    ) -> tuple[dict[str, Any], set[str], set[tuple[str, str, str]]]:
        if not all_entries:
            return {}, set(), set()
        stale_pairs = {(sk, sv) for _, sk, sv in stale_vals}
        non_stale_entries: list[tuple[str, str, str]] = []
        repeated: set[tuple[str, str, str]] = set()
        for src_col, live_col, v_c in all_entries:
            canon_pair = canonicalize_uk_constraint_pair(live_col, v_c)
            if canon_pair in stale_pairs:
                repeated.add((src_col, canon_pair[0], canon_pair[1]))
            else:
                non_stale_entries.append((src_col, live_col, v_c))
        stripped: dict[str, Any] = {}
        eff_src_cols: set[str] = set()
        for src_col, live_col, v_c in non_stale_entries:
            eff_src_cols.add(src_col)
            if live_col in stripped:
                existing_v = stripped[live_col]
                if canonicalize_uk_constraint_pair(
                    live_col, existing_v
                ) != canonicalize_uk_constraint_pair(live_col, v_c):
                    if live_col == "local_authority_code":
                        try:
                            res_la = resolve_oa_code(
                                {
                                    "local_authority_code": existing_v,
                                    "la_code_oa": v_c,
                                }
                            )
                            canon_la = str(
                                res_la.attributes.get("local_authority_code", "") or ""
                            ).strip()
                            if canon_la and existing_v.upper() != canon_la.upper():
                                stripped[live_col] = existing_v
                            elif canon_la and v_c.upper() != canon_la.upper():
                                stripped[live_col] = v_c
                            else:
                                stripped[live_col] = canon_la or existing_v
                            continue
                        except GeographyConflictError:
                            pass
                    raise GeographyConflictError(
                        f"Conflicting {live_col} values: {existing_v!r} vs {v_c!r}."
                    )
            else:
                stripped[live_col] = v_c
        return stripped, eff_src_cols, repeated

    def _reinstate_compat_repeated_stale(
        eff_leg: dict[str, Any],
        eff_src_cols: set[str],
        rep_stale: set[tuple[str, str, str]],
    ) -> tuple[dict[str, Any], set[str], set[tuple[str, str, str]]]:
        if not eff_leg or not rep_stale:
            return eff_leg, eff_src_cols, rep_stale
        by_key: dict[str, list[tuple[str, str]]] = {}
        for src_col, sk, sv in rep_stale:
            if sk in eff_leg:
                continue
            by_key.setdefault(sk, []).append((src_col, sv))
        compat_rep: dict[str, str] = {}
        compat_srcs: dict[str, set[str]] = {}
        for sk, entries in by_key.items():
            uniq_vals = {sv for _, sv in entries}
            if len(uniq_vals) != 1:
                continue
            sv = next(iter(uniq_vals))
            try:
                resolve_oa_code({**eff_leg, sk: sv})
            except GeographyConflictError:
                continue
            compat_rep[sk] = sv
            compat_srcs[sk] = {src_col for src_col, _ in entries}
        if not compat_rep:
            return eff_leg, eff_src_cols, rep_stale
        try:
            resolve_oa_code({**eff_leg, **compat_rep})
        except GeographyConflictError:
            return eff_leg, eff_src_cols, rep_stale
        new_leg = {**eff_leg, **compat_rep}
        new_src_cols = set(eff_src_cols)
        for srcs in compat_srcs.values():
            new_src_cols.update(srcs)
        new_rep = {
            (src_col, sk, sv) for (src_col, sk, sv) in rep_stale if sk not in compat_rep
        }
        return new_leg, new_src_cols, new_rep

    def _region_from_legacy_row(leg: dict[str, Any]) -> str:
        if not leg:
            return ""
        if "region" in leg and leg["region"]:
            return str(leg["region"]).strip().upper()
        try:
            res = resolve_oa_code(leg)
            reg = str(res.attributes.get("region", "") or "").strip().upper()
            if reg and reg != "UNKNOWN":
                return reg
        except GeographyConflictError:
            pass
        return ""

    def _extract_legacy_rows(
        hh_tbl: pd.DataFrame,
    ) -> tuple[
        list[dict[str, Any]],
        list[dict[str, str]],
        list[list[tuple[str, str, str]]],
        list[list[tuple[str, str, str]]],
    ]:
        n_rows = len(hh_tbl)
        rows: list[dict[str, Any]] = [{} for _ in range(n_rows)]
        src_maps: list[dict[str, str]] = [{} for _ in range(n_rows)]
        extras: list[list[tuple[str, str, str]]] = [[] for _ in range(n_rows)]
        all_entries: list[list[tuple[str, str, str]]] = [[] for _ in range(n_rows)]
        _uk_uprate_aliases = {
            "la_code": "local_authority_code",
            "region_name": "region",
        }
        for col_name in hh_tbl.columns:
            live_col = _uk_uprate_aliases.get(col_name, col_name)
            if (
                live_col == "oa_code"
                or live_col not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
            ):
                continue
            col_arr = hh_tbl[col_name].to_numpy()
            if live_col in enum_cls_map:
                col_vals = enum_array_to_names(col_arr, enum_cls_map[live_col]).tolist()
            else:
                col_vals = [
                    (
                        v.decode("utf-8")
                        if isinstance(v, bytes)
                        else ("" if pd.isna(v) else str(v))
                    ).strip()
                    for v in col_arr.tolist()
                ]
            for r_i, v_c in enumerate(col_vals[:n_rows]):
                if not _is_blank_uk_geo_value(live_col, v_c):
                    all_entries[r_i].append((col_name, live_col, v_c))
                    if live_col not in rows[r_i]:
                        rows[r_i][live_col] = v_c
                        src_maps[r_i][live_col] = col_name
                    else:
                        extras[r_i].append((col_name, live_col, v_c))
        return rows, src_maps, extras, all_entries

    def _conflicts_with_oa(
        prev_oa_s: str,
        cur_leg: dict[str, Any],
        prev_raw_leg: dict[str, Any],
        *,
        has_oa_col: bool,
    ) -> bool:
        if not prev_oa_s or not cur_leg:
            return False
        if (
            has_oa_col
            and prev_raw_leg
            and all(prev_raw_leg.get(k) == v for k, v in cur_leg.items())
        ):
            return False
        try:
            resolve_oa_code({"oa_code": prev_oa_s, **cur_leg})
            return False
        except GeographyConflictError:
            return True

    oa_resolve_cache: dict[tuple[tuple[str, Any], ...], str] = {}

    def _resolve_oa_for_legacy(row_leg: dict[str, Any]) -> str:
        if not row_leg:
            return ""
        key = tuple(sorted((k, str(v)) for k, v in row_leg.items()))
        if key in oa_resolve_cache:
            return oa_resolve_cache[key]
        try:
            oa_val = resolve_oa_code(row_leg).anchor
        except GeographyConflictError:
            # Preserve legacy uprating ValueError / ParameterNotFoundError for
            # unrecognised region-only labels, while propagating genuine conflicts
            # from multi-field or non-region geography constraints.
            if set(row_leg) == {"region"}:
                oa_val = ""
            else:
                raise
        oa_resolve_cache[key] = oa_val
        return oa_val

    carried_isa_values = None
    carried_isa_person_ids = None
    carried_isa_source = None
    carried_isa_year = None
    prev_year_carried_isa_values = None
    prev_year_carried_isa_person_ids = None
    prev_year_carried_isa_source = None
    prev_year_carried_isa_year = None

    for year in sorted(dataset.datasets.keys()):
        hh_table = dataset.datasets[year].household
        (
            cur_legacy_rows,
            cur_legacy_src_maps,
            cur_legacy_extras,
            cur_legacy_all_entries,
        ) = _extract_legacy_rows(hh_table)
        has_oa_col = "oa_code" in hh_table.columns
        has_region_col = "region" in hh_table.columns
        explicit_empty_region_rows = [False] * len(hh_table)
        if has_region_col:
            for r_i, rv in enumerate(hh_table["region"].to_numpy().tolist()):
                if isinstance(rv, bytes):
                    if rv.decode("utf-8").strip() == "":
                        explicit_empty_region_rows[r_i] = True
                elif isinstance(rv, str) and rv.strip() == "":
                    explicit_empty_region_rows[r_i] = True
        raw_oa_list: list[str] | None = None
        if has_oa_col:
            raw_oa_list = [
                ""
                if pd.isna(v)
                else (
                    ""
                    if (
                        s := (
                            v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        ).strip()
                    ).upper()
                    == "UNKNOWN"
                    else s
                )
                for v in hh_table["oa_code"].to_numpy().tolist()
            ]
            non_empty_raw = [o for o in raw_oa_list if o]
            if non_empty_raw:
                check_attrs = lookup_oas(np.array(non_empty_raw, dtype=str))
                if not check_attrs.matched.all():
                    bad_idx = int(np.flatnonzero(~check_attrs.matched)[0])
                    raise GeographyConflictError(
                        f"Unknown or invalid oa_code={non_empty_raw[bad_idx]!r} in dataset."
                    )
        n_hh_y = len(hh_table)
        resolved_oa_list: list[str] = [""] * n_hh_y
        if "household_id" in hh_table.columns:
            from policyengine_uk.data.isa_income import _match_id_positions

            hh_ids = hh_table["household_id"].to_numpy().tolist()
            prev_keys_pool = list(
                dict.fromkeys(
                    list(carried_oa_by_id.keys())
                    + list(prev_raw_legacy_by_id.keys())
                    + list(stale_legacy_vals_by_id.keys())
                )
            )
            prev_key_pos = (
                _match_id_positions(prev_keys_pool, hh_ids)
                if prev_keys_pool
                else np.full(len(hh_ids), -1, dtype=int)
            )
            matched_prev_keys = {
                prev_keys_pool[int(p)] for p in prev_key_pos.tolist() if p >= 0
            }
            next_carried_oa_by_id = {
                k: v for k, v in carried_oa_by_id.items() if k not in matched_prev_keys
            }
            next_prev_raw_legacy_by_id = {
                k: v
                for k, v in prev_raw_legacy_by_id.items()
                if k not in matched_prev_keys
            }
            next_stale_legacy_vals_by_id = {
                k: v
                for k, v in stale_legacy_vals_by_id.items()
                if k not in matched_prev_keys
            }
            for r_i, hh_id in enumerate(hh_ids):
                prev_key = (
                    prev_keys_pool[int(prev_key_pos[r_i])]
                    if prev_key_pos[r_i] >= 0
                    else hh_id
                )
                oa_s = raw_oa_list[r_i] if raw_oa_list is not None else ""
                if oa_s:
                    next_carried_oa_by_id[hh_id] = oa_s
                    resolved_oa_list[r_i] = oa_s
                    next_stale_legacy_vals_by_id[hh_id] = _stale_vals_for_oa(
                        oa_s,
                        cur_legacy_rows[r_i],
                        stale_legacy_vals_by_id.get(prev_key, set()),
                        extra_entries=cur_legacy_extras[r_i],
                        src_cols_map=cur_legacy_src_maps[r_i],
                    )
                else:
                    prev_oa_s = carried_oa_by_id.get(prev_key, "")
                    prev_raw_leg = prev_raw_legacy_by_id.get(prev_key, {})
                    prev_stale = stale_legacy_vals_by_id.get(prev_key, set())
                    eff_leg, eff_src_cols, rep_stale = _strip_repeated_stale(
                        cur_legacy_all_entries[r_i],
                        prev_stale,
                    )
                    surviving_stale_cands = rep_stale | {
                        (src_col, sk, sv)
                        for (src_col, sk, sv) in prev_stale
                        if src_col not in eff_src_cols
                    }
                    if prev_oa_s and not _conflicts_with_oa(
                        prev_oa_s,
                        eff_leg,
                        prev_raw_leg,
                        has_oa_col=has_oa_col,
                    ):
                        next_carried_oa_by_id[hh_id] = prev_oa_s
                        resolved_oa_list[r_i] = prev_oa_s
                        next_stale_legacy_vals_by_id[hh_id] = set(surviving_stale_cands)
                    else:
                        if prev_oa_s and eff_leg and rep_stale:
                            eff_leg, eff_src_cols, rep_stale = (
                                _reinstate_compat_repeated_stale(
                                    eff_leg, eff_src_cols, rep_stale
                                )
                            )
                            surviving_stale_cands = rep_stale | {
                                (src_col, sk, sv)
                                for (src_col, sk, sv) in prev_stale
                                if src_col not in eff_src_cols
                            }
                        default_row_geo = (
                            {}
                            if explicit_empty_region_rows[r_i]
                            else {"region": "LONDON"}
                        )
                        fresh_oa = _resolve_oa_for_legacy(eff_leg or default_row_geo)
                        if fresh_oa:
                            next_carried_oa_by_id[hh_id] = fresh_oa
                            resolved_oa_list[r_i] = fresh_oa
                            next_stale_legacy_vals_by_id[hh_id] = (
                                _filter_stale_pairs_for_oa(
                                    fresh_oa, surviving_stale_cands
                                )
                            )
                        else:
                            next_carried_oa_by_id.pop(hh_id, None)
                            next_stale_legacy_vals_by_id[hh_id] = set()
                next_prev_raw_legacy_by_id[hh_id] = dict(cur_legacy_rows[r_i])
            carried_oa_by_id = next_carried_oa_by_id
            prev_raw_legacy_by_id = next_prev_raw_legacy_by_id
            stale_legacy_vals_by_id = next_stale_legacy_vals_by_id
            carried_oa = (
                np.array(resolved_oa_list, dtype=object)
                if any(resolved_oa_list)
                else None
            )
        else:
            has_pos_prev = carried_oa_pos is not None and len(carried_oa_pos) == n_hh_y
            next_stale_pos: list[set[tuple[str, str, str]]] = [
                set() for _ in range(n_hh_y)
            ]
            for r_i in range(n_hh_y):
                oa_s = raw_oa_list[r_i] if raw_oa_list is not None else ""
                prev_stale_pos_i = (
                    stale_legacy_vals_pos[r_i]
                    if stale_legacy_vals_pos is not None
                    and r_i < len(stale_legacy_vals_pos)
                    else set()
                )
                if oa_s:
                    resolved_oa_list[r_i] = oa_s
                    next_stale_pos[r_i] = _stale_vals_for_oa(
                        oa_s,
                        cur_legacy_rows[r_i],
                        prev_stale_pos_i,
                        extra_entries=cur_legacy_extras[r_i],
                        src_cols_map=cur_legacy_src_maps[r_i],
                    )
                else:
                    prev_oa_s = str(carried_oa_pos[r_i]) if has_pos_prev else ""
                    prev_raw_leg = (
                        prev_raw_legacy_pos[r_i]
                        if prev_raw_legacy_pos is not None
                        and r_i < len(prev_raw_legacy_pos)
                        else {}
                    )
                    eff_leg, eff_src_cols, rep_stale_pos = _strip_repeated_stale(
                        cur_legacy_all_entries[r_i],
                        prev_stale_pos_i,
                    )
                    surviving_stale_cands = rep_stale_pos | {
                        (src_col, sk, sv)
                        for (src_col, sk, sv) in prev_stale_pos_i
                        if src_col not in eff_src_cols
                    }
                    if prev_oa_s and not _conflicts_with_oa(
                        prev_oa_s,
                        eff_leg,
                        prev_raw_leg,
                        has_oa_col=has_oa_col,
                    ):
                        resolved_oa_list[r_i] = prev_oa_s
                        next_stale_pos[r_i] = set(surviving_stale_cands)
                    else:
                        if prev_oa_s and eff_leg and rep_stale_pos:
                            eff_leg, eff_src_cols, rep_stale_pos = (
                                _reinstate_compat_repeated_stale(
                                    eff_leg, eff_src_cols, rep_stale_pos
                                )
                            )
                            surviving_stale_cands = rep_stale_pos | {
                                (src_col, sk, sv)
                                for (src_col, sk, sv) in prev_stale_pos_i
                                if src_col not in eff_src_cols
                            }
                        default_row_geo = (
                            {}
                            if explicit_empty_region_rows[r_i]
                            else {"region": "LONDON"}
                        )
                        fresh_oa = _resolve_oa_for_legacy(eff_leg or default_row_geo)
                        resolved_oa_list[r_i] = fresh_oa
                        if fresh_oa and surviving_stale_cands:
                            next_stale_pos[r_i] = _filter_stale_pairs_for_oa(
                                fresh_oa, surviving_stale_cands
                            )
            carried_oa_pos = np.array(resolved_oa_list, dtype=object)
            stale_legacy_vals_pos = next_stale_pos
            prev_raw_legacy_pos = [dict(d) for d in cur_legacy_rows]
            carried_oa = carried_oa_pos if any(resolved_oa_list) else None

        # Track carried household region alongside OA across multi-year datasets
        # so unanchored moves (e.g. 2025 London OA -> 2026 region="SCOTLAND" ->
        # 2027 omitted geography) retain Scotland during 2027 uprating.
        n_hh_cur = len(hh_table)
        oa_reg_vals: list[str] = [""] * n_hh_cur
        if carried_oa is not None and len(carried_oa) == n_hh_cur:
            oa_attrs = lookup_oas(carried_oa)
            for r_i, (m, reg_v) in enumerate(
                zip(oa_attrs.matched.tolist(), oa_attrs.region.tolist())
            ):
                if m and reg_v:
                    oa_reg_vals[r_i] = str(reg_v)
        carried_region: np.ndarray | None = None

        def _resolve_uprating_region(prev_reg: str, row_leg: dict[str, Any]) -> str:
            if not row_leg:
                return prev_reg
            if prev_reg and set(row_leg) <= {"country"}:
                try:
                    resolve_oa_code({"region": prev_reg, **row_leg})
                    return prev_reg
                except GeographyConflictError:
                    pass
            return _region_from_legacy_row(row_leg) or prev_reg

        if "household_id" in hh_table.columns:
            from policyengine_uk.data.isa_income import _match_id_positions

            hh_ids_reg = hh_table["household_id"].to_numpy().tolist()
            prev_reg_keys = list(carried_region_by_id.keys())
            prev_reg_pos = (
                _match_id_positions(prev_reg_keys, hh_ids_reg)
                if prev_reg_keys
                else np.full(len(hh_ids_reg), -1, dtype=int)
            )
            matched_reg_keys = {
                prev_reg_keys[int(p)] for p in prev_reg_pos.tolist() if p >= 0
            }
            next_carried_region_by_id = {
                k: v
                for k, v in carried_region_by_id.items()
                if k not in matched_reg_keys
            }
            resolved_reg_list: list[str] = []
            for r_i, hh_id in enumerate(hh_ids_reg):
                prev_reg_key = (
                    prev_reg_keys[int(prev_reg_pos[r_i])]
                    if prev_reg_pos[r_i] >= 0
                    else hh_id
                )
                prev_reg_i = carried_region_by_id.get(prev_reg_key, "")
                reg_now = oa_reg_vals[r_i] or _resolve_uprating_region(
                    prev_reg_i, cur_legacy_rows[r_i]
                )
                if reg_now:
                    next_carried_region_by_id[hh_id] = reg_now
                    resolved_reg_list.append(reg_now)
                else:
                    if prev_reg_i:
                        next_carried_region_by_id[hh_id] = prev_reg_i
                    resolved_reg_list.append(prev_reg_i)
            carried_region_by_id = next_carried_region_by_id
            carried_region = np.array(resolved_reg_list, dtype=object)
        else:
            next_reg_pos: list[str] = []
            for r_i in range(n_hh_cur):
                prev_reg_i = (
                    str(carried_region_pos[r_i])
                    if carried_region_pos is not None and r_i < len(carried_region_pos)
                    else ""
                )
                reg_now = oa_reg_vals[r_i] or _resolve_uprating_region(
                    prev_reg_i, cur_legacy_rows[r_i]
                )
                next_reg_pos.append(reg_now)
            carried_region_pos = np.array(next_reg_pos, dtype=object)
            carried_region = carried_region_pos

        current_year = dataset.datasets[year]
        if year == first_year:
            if ISA_INTEREST in current_year.person:
                carried_isa_values = interest_values(current_year.person, ISA_INTEREST)
                carried_isa_person_ids = (
                    current_year.person["person_id"].to_numpy()
                    if "person_id" in current_year.person.columns
                    else None
                )
                carried_isa_source = "isa"
                carried_isa_year = year
            elif NON_CASH_ISA_INTEREST in current_year.person:
                carried_isa_values = interest_values(
                    current_year.person, NON_CASH_ISA_INTEREST
                )
                carried_isa_person_ids = (
                    current_year.person["person_id"].to_numpy()
                    if "person_id" in current_year.person.columns
                    else None
                )
                carried_isa_source = "detail"
                carried_isa_year = year
            continue  # Don't uprate the first year
        prev_year = dataset.datasets[year - 1]
        aligned_cur_prev_isa = _align_person_values(
            current_year.person, carried_isa_values, carried_isa_person_ids
        )
        if aligned_cur_prev_isa is not None and carried_isa_source == "detail":
            aligned_cur_prev_isa = _scale_non_cash_isa_detail(
                aligned_cur_prev_isa,
                carried_isa_year,
                year,
                parameters=tax_benefit_system_parameters,
            )
        aligned_prev_prev_isa = _align_person_values(
            prev_year.person,
            prev_year_carried_isa_values,
            prev_year_carried_isa_person_ids,
        )
        if (
            aligned_prev_prev_isa is not None
            and prev_year_carried_isa_source == "detail"
        ):
            aligned_prev_prev_isa = _scale_non_cash_isa_detail(
                aligned_prev_prev_isa,
                prev_year_carried_isa_year,
                year - 1,
                parameters=tax_benefit_system_parameters,
            )
        apply_single_year_uprating(
            current_year,
            prev_year,
            tax_benefit_system_parameters,
            base_year=first_year,
            carried_oa=carried_oa,
            carried_region=carried_region,
            previous_isa=aligned_cur_prev_isa,
            prev_year_previous_isa=aligned_prev_prev_isa,
        )
        prev_year_carried_isa_values = carried_isa_values
        prev_year_carried_isa_person_ids = carried_isa_person_ids
        prev_year_carried_isa_source = carried_isa_source
        prev_year_carried_isa_year = carried_isa_year
        if ISA_INTEREST in current_year.person:
            carried_isa_values = interest_values(current_year.person, ISA_INTEREST)
            carried_isa_person_ids = (
                current_year.person["person_id"].to_numpy()
                if "person_id" in current_year.person.columns
                else None
            )
            carried_isa_source = "isa"
            carried_isa_year = year
        elif NON_CASH_ISA_INTEREST in current_year.person:
            carried_isa_values = interest_values(
                current_year.person, NON_CASH_ISA_INTEREST
            )
            carried_isa_person_ids = (
                current_year.person["person_id"].to_numpy()
                if "person_id" in current_year.person.columns
                else None
            )
            carried_isa_source = "detail"
            carried_isa_year = year
        # Core projects from the supplied observation in one multiplication.
        # Chaining annual stock projections can lose an exact band boundary
        # through intermediate float32 rounding, even with the same index.
        uprate_residential_property(
            current_year, dataset.datasets[first_year], tax_benefit_system_parameters
        )
        uprate_energy(
            current_year, dataset.datasets[first_year], tax_benefit_system_parameters
        )

    return dataset


def apply_single_year_uprating(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
    base_year: int | None = None,
    carried_oa: np.ndarray | None = None,
    carried_region: np.ndarray | None = None,
    previous_isa: np.ndarray | None = None,
    prev_year_previous_isa: np.ndarray | None = None,
):
    # Apply uprating to a single year dataset. base_year is the year the
    # projected data describe (apply_uprating passes the dataset's first
    # year); without it, the previous year is taken as that year.
    _materialize_in_place_enum_tables(current_year)
    current_year = normalize_nullable_uk_geo_columns(current_year, in_place=True)
    previous_year = normalize_nullable_uk_geo_columns(previous_year)

    projection = parameters.get_child(CGT_INDEX_PATH).metadata["projection"]
    if "base_year" in projection and any(
        variable in previous_year.person.columns for variable in CGT_DATASET_INPUTS
    ):
        source_year = int(previous_year.time_period)
        target_year = int(current_year.time_period)
        if (
            not projection["base_year"]
            <= source_year
            < target_year
            <= projection["end_year"]
        ):
            raise ValueError(
                f"Capital gains projection {projection['name']!r} supports "
                f"{projection['base_year']}–{projection['end_year']}, "
                f"not {source_year}–{target_year}."
            )

    # Year-specific inputs are dropped from every projected year.
    for table_name in current_year.table_names:
        table = getattr(current_year, table_name)
        stored = [name for name in YEAR_SPECIFIC_INPUTS if name in table.columns]
        if stored:
            table.drop(columns=stored, inplace=True)

    # First, apply standard variable-YoY growth based uprating.

    savings_rule = uniform_savings_income_projection(
        [
            previous_year.savings_income_projection,
            current_year.savings_income_projection,
        ]
    )
    uprating = _uprating_index_map()
    for index_name, variables in uprating.items():
        index_rel_change = growth_rate(
            parameters, index_name, current_year.time_period, savings_rule
        )
        for variable in variables:
            for table_name, df in zip(current_year.table_names, current_year.tables):
                prev_df = getattr(previous_year, table_name)
                if variable in df.columns and variable in prev_df.columns:
                    prev_year_value = _align_previous_series(
                        df, prev_df, variable, id_col=f"{table_name}_id"
                    )
                    split_bsp = (
                        variable == "bsp_reported"
                        and BEREAVEMENT_SPLIT_INPUTS.issubset(
                            previous_year.person.columns
                        )
                    )
                    current_year_value = (
                        prev_year_value
                        if split_bsp
                        else prev_year_value * (1 + index_rel_change)
                    )
                    getattr(current_year, table_name)[variable] = current_year_value

    if (
        current_year.isa_income_contract["projection"] == "legacy_gross"
        and SAVINGS_INTEREST in current_year.person
    ):
        growth = growth_rate(
            parameters, SAVINGS_INCOME_GROWTH, current_year.time_period, savings_rule
        )
        eff_previous_isa = previous_isa
        if eff_previous_isa is None:
            eff_previous_isa = _inherited_isa_for(current_year)
        if eff_previous_isa is None:
            prev_isa_src = (
                interest_values(previous_year.person, ISA_INTEREST)
                if ISA_INTEREST in previous_year.person
                else (
                    _scale_non_cash_isa_detail(
                        interest_values(previous_year.person, NON_CASH_ISA_INTEREST),
                        int(previous_year.time_period),
                        int(current_year.time_period),
                        parameters=parameters,
                    )
                    if NON_CASH_ISA_INTEREST in previous_year.person
                    else _inherited_isa_for(previous_year)
                )
            )
            if prev_isa_src is not None:
                prev_ids = (
                    previous_year.person["person_id"].to_numpy()
                    if "person_id" in previous_year.person.columns
                    else None
                )
                eff_previous_isa = _align_person_values(
                    current_year.person, prev_isa_src, prev_ids
                )
        prev_gross = _align_series_by_id(
            current_year.person,
            previous_year.person,
            gross_interest(previous_year, previous_isa=prev_year_previous_isa),
            id_col="person_id",
        )
        values = prev_gross * (1 + growth)
        if current_year.isa_income_contract["representation"] == "additive":
            values = values - effective_tax_free(
                current_year.person, previous_isa=eff_previous_isa
            )
        current_year.person[SAVINGS_INTEREST] = values

    # New additive ISA receipts use the same dataset rule as ordinary
    # interest. Legacy receipts retain their former unindexed treatment.
    if (
        current_year.isa_income_contract["projection"] == "additive"
        and ISA_INTEREST in current_year.person
    ):
        growth = growth_rate(
            parameters, SAVINGS_INCOME_GROWTH, current_year.time_period, savings_rule
        )
        current_year.person[ISA_INTEREST] = _align_previous_series(
            current_year.person,
            previous_year.person,
            ISA_INTEREST,
            id_col="person_id",
        ) * (1 + growth)

    # Next, apply custom uprating.

    current_year = uprate_energy(current_year, previous_year, parameters)

    # apply_uprating replaces these chained stocks from the original observation.
    current_year = uprate_residential_property(current_year, previous_year, parameters)

    # Council Tax is uprated by OBR forecasts/outturns by country.

    current_year = uprate_council_tax(
        current_year,
        previous_year,
        parameters,
        carried_oa=carried_oa,
        carried_region=carried_region,
    )

    # Water and sewerage charges are uprated by country.

    current_year = uprate_water_and_sewerage_charges(
        current_year,
        previous_year,
        parameters,
        carried_oa=carried_oa,
        carried_region=carried_region,
    )

    # Rent is uprated by OBR forecasts/outturns by region.

    current_year = uprate_rent(
        current_year,
        previous_year,
        parameters,
        carried_oa=carried_oa,
        carried_region=carried_region,
    )

    current_year = uprate_student_loan_plans(
        current_year,
        previous_year,
        parameters,
        base_year=base_year,
        carried_oa=carried_oa,
        carried_region=carried_region,
    )

    # Stored arrays take precedence over Core's variable-level uprating.
    # Reproduce the index growth Core used after the old dataset horizon for
    # inputs missing from the projection map (for example salary sacrifice).
    if int(current_year.time_period) > LEGACY_PROJECTION_END_YEAR:
        for variable, index_name in _unmapped_uprating_indices(uprating).items():
            # Handled above for new additive data; deliberately unchanged for
            # legacy gross data, whose exemption never had this new index.
            if variable == ISA_INTEREST:
                continue
            for table_name in current_year.table_names:
                table = getattr(current_year, table_name)
                if variable in table.columns:
                    index = parameters.get_child(index_name)
                    previous_index = _uprating_index_value(
                        index, f"{previous_year.time_period}-01-01"
                    )
                    current_index = _uprating_index_value(
                        index, f"{current_year.time_period}-01-01"
                    )
                    # Use Core's treatment of missing, zero and explicitly
                    # terminated indices as well as its cumulative ratio.
                    ratio = (
                        current_index / previous_index
                        if previous_index not in (None, 0) and current_index is not None
                        else 1
                    )
                    table[variable] = (
                        _align_previous_series(
                            table,
                            getattr(previous_year, table_name),
                            variable,
                            id_col=f"{table_name}_id",
                        )
                        * ratio
                    )

    current_year.validate()

    return current_year


def uprate_energy(
    current_year: UKSingleYearDataset,
    observed_year: UKSingleYearDataset,
    parameters: ParameterNode,
) -> UKSingleYearDataset:
    """Project declared energy spending with the energy price indices.

    Each input moves by its fuel's index (``ENERGY_PRICE_SERIES``) from the
    period its prices describe (the calendar or fiscal year index, by the
    declared basis) to the projected fiscal year. The indices hold VAT at the
    rate the inputs assume, so the spending carries no VAT change, and the
    VAT formulas apply the rate in force. An undeclared basis holds the
    amounts flat.
    """
    basis = observed_year.energy_price_basis
    variables = [
        name
        for name in DECLARED_ENERGY_INPUTS
        if name in observed_year.household.columns
        and name in current_year.household.columns
    ]
    if basis is None or not variables:
        for variable in variables:
            current_year.household[variable] = _align_previous_series(
                current_year.household,
                observed_year.household,
                variable,
                id_col="household_id",
            ).to_numpy()
        current_year.energy_price_basis = basis
        return current_year
    source_instant = f"{basis['period_value']:04d}-01-01"
    target_instant = f"{int(current_year.time_period):04d}-01-01"
    # Check every ratio before changing any amount.
    ratios = {
        variable: _energy_price_ratio(
            parameters,
            f"{ENERGY_PRICES}.{basis['period_type']}.{ENERGY_PRICE_SERIES[variable]}",
            source_instant,
            f"{ENERGY_PRICES}.fiscal_year.{ENERGY_PRICE_SERIES[variable]}",
            target_instant,
        )
        for variable in variables
    }
    for variable, ratio in ratios.items():
        current_year.household[variable] = (
            _align_previous_series(
                current_year.household,
                observed_year.household,
                variable,
                id_col="household_id",
            ).to_numpy()
            * ratio
        )
    current_year.energy_price_basis = {
        "period_type": "fiscal_year",
        "period_value": int(current_year.time_period),
    }
    return current_year


def _energy_price_ratio(
    parameters: ParameterNode,
    source_path: str,
    source_instant: str,
    target_path: str,
    target_instant: str,
) -> float:
    """Target index level over source level.

    Each instant must be on or after its index's first stated value; after the
    last, the last value holds, as in Core's variable uprating.
    """
    levels = []
    for path, instant in ((source_path, source_instant), (target_path, target_instant)):
        index = parameters.get_child(path)
        stated = [
            entry.instant_str
            for entry in getattr(index, "values_list", [])
            if entry.value is not None
        ]
        if not stated:
            raise ValueError(
                f"Energy price index {path!r} has no values; the projection "
                f"needs {instant}."
            )
        if instant < min(stated):
            raise ValueError(
                f"Energy price index {path!r} starts at {min(stated)}; the "
                f"projection needs {instant}."
            )
        levels.append(_uprating_index_value(index, instant))
    source, target = levels
    if not source > 0:
        raise ValueError(
            f"Energy price index {source_path!r} is {source} at {source_instant}."
        )
    return target / source


def uprate_residential_property(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
):
    """Keep residential stocks on Core and HVCTS's cumulative HPI basis.

    Cumulative index levels are rounded when generated. Use one ratio from
    the supplied observation, at the variable's Core storage precision, so
    forward projection and inverse band conversion share the same basis.
    """
    from policyengine_uk.system import system

    assets = [
        name
        for name in RESIDENTIAL_PROPERTY_INPUTS
        if name in current_year.household.columns
    ]
    if not assets:
        return current_year
    index = parameters.get_child(RESIDENTIAL_PROPERTY_INDEX)
    previous_index = _uprating_index_value(index, f"{previous_year.time_period}-01-01")
    current_index = _uprating_index_value(index, f"{current_year.time_period}-01-01")
    # Preserve Core's handling of missing, zero and terminated indices.
    ratio = (
        current_index / previous_index
        if previous_index not in (None, 0) and current_index is not None
        else 1
    )
    for asset in assets:
        observed = _align_previous_series(
            current_year.household,
            previous_year.household,
            asset,
            id_col="household_id",
        ).to_numpy(dtype=system.variables[asset].dtype)
        current_year.household[asset] = observed * ratio
    return current_year


def household_weight_growth_path(uprating: dict | None = None) -> str:
    """The growth series that projects household weights.

    The one ``uprating_indices.yaml`` lists ``household_weight`` under.
    """
    uprating = _uprating_index_map() if uprating is None else uprating
    paths = [path for path, names in uprating.items() if "household_weight" in names]
    if len(paths) != 1:
        raise ValueError(
            "uprating_indices.yaml must list household_weight under exactly one "
            f"growth series, not {paths}"
        )
    return paths[0]


def _household_region_series(
    household: pd.DataFrame,
    *,
    default_region: str = "LONDON",
    previous_household: pd.DataFrame | None = None,
    carried_oa: np.ndarray | None = None,
    carried_region: np.ndarray | None = None,
) -> pd.Series:
    """Resolve household region from ``oa_code`` (with prior-year carry), falling back to ``region``."""
    n_hh = len(household)
    has_region_col = "region" in household or "region_name" in household
    if has_region_col:
        from policyengine_uk.utils.oa_resolver import enum_array_to_names
        from policyengine_uk.variables.household.demographic.geography import Region

        if "region" in household:
            fallback_regions = enum_array_to_names(household["region"], Region).astype(
                object
            )
            if "region_name" in household:
                alias_regions = enum_array_to_names(
                    household["region_name"], Region
                ).astype(object)
                fallback_regions = np.array(
                    [
                        cur
                        if (cur and cur.strip() and cur.strip().upper() != "UNKNOWN")
                        else ali
                        for cur, ali in zip(
                            fallback_regions.tolist(), alias_regions.tolist()
                        )
                    ],
                    dtype=object,
                )
        else:
            fallback_regions = enum_array_to_names(
                household["region_name"], Region
            ).astype(object)
    else:
        fallback_regions = np.full(n_hh, "", dtype=object)
    if carried_region is not None and len(carried_region) == n_hh:
        fallback_regions = np.array(
            [
                cur
                if (cur and cur.strip() and cur.strip().upper() != "UNKNOWN")
                else (
                    str(cr).strip()
                    if cr and str(cr).strip() and str(cr).strip().upper() != "UNKNOWN"
                    else ("" if (has_region_col and cur == "") else default_region)
                )
                for cur, cr in zip(fallback_regions.tolist(), carried_region.tolist())
            ],
            dtype=object,
        )
    else:
        fallback_regions = np.array(
            [
                cur
                if (cur and cur.strip() and cur.strip().upper() != "UNKNOWN")
                else ("" if (has_region_col and cur == "") else default_region)
                for cur in fallback_regions.tolist()
            ],
            dtype=object,
        )

    def _extract_uk_geo_constraints(
        hh_tbl: pd.DataFrame,
    ) -> tuple[
        list[dict[str, object]],
        list[set[tuple[str, str]]],
        list[list[tuple[str, str, str]]],
    ]:
        from policyengine_uk.utils.oa_resolver import (
            UK_GEOGRAPHY_CONSTRAINT_VARIABLES,
            _is_blank_uk_geo_value,
            _uk_enum_classes,
            canonicalize_uk_constraint_pair,
            enum_array_to_names,
        )

        n_rows_t = len(hh_tbl)
        rows_out: list[dict[str, object]] = [{} for _ in range(n_rows_t)]
        all_pairs_out: list[set[tuple[str, str]]] = [set() for _ in range(n_rows_t)]
        all_entries_out: list[list[tuple[str, str, str]]] = [
            [] for _ in range(n_rows_t)
        ]
        enum_map_t = _uk_enum_classes()
        _legacy_alias_map_t = {
            "la_code": "local_authority_code",
            "region_name": "region",
        }
        for col_name in hh_tbl.columns:
            live_col = _legacy_alias_map_t.get(col_name, col_name)
            if (
                live_col == "oa_code"
                or live_col not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
            ):
                continue
            col_arr = hh_tbl[col_name].to_numpy()
            if live_col in enum_map_t:
                col_vals = enum_array_to_names(col_arr, enum_map_t[live_col]).tolist()
            else:
                col_vals = [
                    (
                        v.decode("utf-8")
                        if isinstance(v, bytes)
                        else ("" if pd.isna(v) else str(v))
                    ).strip()
                    for v in col_arr.tolist()
                ]
            for r_i, v_c in enumerate(col_vals[:n_rows_t]):
                if not _is_blank_uk_geo_value(live_col, v_c):
                    all_pairs_out[r_i].add(
                        canonicalize_uk_constraint_pair(live_col, v_c)
                    )
                    all_entries_out[r_i].append((col_name, live_col, v_c))
                    if live_col not in rows_out[r_i]:
                        rows_out[r_i][live_col] = v_c
        return rows_out, all_pairs_out, all_entries_out

    def _filter_prev_oa_for_moves(
        prev_arr: np.ndarray, *, cur_oa: np.ndarray | None = None
    ) -> np.ndarray:
        from microcosm.geo import GeographyConflictError
        from policyengine_uk.utils.oa_resolver import (
            canonicalize_uk_constraint_pair,
            resolve_oa_code,
        )

        cur_geo_rows, _, cur_all_entries = _extract_uk_geo_constraints(household)
        prev_geo_rows: list[dict[str, object]] = [{} for _ in range(n_hh)]
        prev_geo_pairs_rows: list[set[tuple[str, str]]] = [set() for _ in range(n_hh)]
        if previous_household is not None:
            raw_prev_geo, raw_prev_pairs, _ = _extract_uk_geo_constraints(
                previous_household
            )
            if (
                "household_id" in household.columns
                and "household_id" in previous_household.columns
            ):
                prev_ids_l = previous_household["household_id"].to_numpy().tolist()
                prev_geo_map = dict(zip(prev_ids_l, raw_prev_geo))
                prev_pairs_map = dict(zip(prev_ids_l, raw_prev_pairs))
                cur_ids_l = household["household_id"].to_numpy().tolist()
                prev_geo_rows = [prev_geo_map.get(hh_id, {}) for hh_id in cur_ids_l]
                prev_geo_pairs_rows = [
                    prev_pairs_map.get(hh_id, set()) for hh_id in cur_ids_l
                ]
            elif len(previous_household) == n_hh:
                prev_geo_rows = raw_prev_geo
                prev_geo_pairs_rows = raw_prev_pairs
        if not any(cur_geo_rows) and not any(prev_geo_rows):
            return prev_arr
        out_arr = np.array(
            [
                ""
                if pd.isna(v)
                else (
                    ""
                    if (
                        s := (
                            v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        ).strip()
                    ).upper()
                    == "UNKNOWN"
                    else s
                )
                for v in np.asarray(prev_arr, dtype=object).tolist()
            ],
            dtype=object,
        )
        for r_i in range(n_hh):
            if cur_oa is not None and r_i < len(cur_oa) and cur_oa[r_i]:
                continue
            prev_o_s = str(out_arr[r_i])
            prev_g = prev_geo_rows[r_i]
            if not prev_o_s and prev_g:
                try:
                    prev_o_s = resolve_oa_code(prev_g).anchor
                    out_arr[r_i] = prev_o_s
                except GeographyConflictError:
                    prev_o_s = ""
            row_entries = cur_all_entries[r_i]
            if not row_entries:
                continue
            prev_canon_pairs = prev_geo_pairs_rows[r_i] | {
                canonicalize_uk_constraint_pair(pk, pv) for pk, pv in prev_g.items()
            }
            eff_g: dict[str, object] = {}
            repeated_stale_g: dict[str, set[str]] = {}
            for _src_col, ck, cv in row_entries:
                if prev_o_s and (
                    canonicalize_uk_constraint_pair(ck, cv) in prev_canon_pairs
                ):
                    try:
                        resolve_oa_code({"oa_code": prev_o_s, ck: cv})
                    except GeographyConflictError:
                        c_k, c_v = canonicalize_uk_constraint_pair(ck, cv)
                        repeated_stale_g.setdefault(c_k, set()).add(c_v)
                        continue
                if ck in eff_g:
                    ex_v = eff_g[ck]
                    if canonicalize_uk_constraint_pair(
                        ck, ex_v
                    ) != canonicalize_uk_constraint_pair(ck, cv):
                        if ck == "local_authority_code":
                            try:
                                res_la = resolve_oa_code(
                                    {
                                        "local_authority_code": ex_v,
                                        "la_code_oa": cv,
                                    }
                                )
                                canon_la = str(
                                    res_la.attributes.get("local_authority_code", "")
                                    or ""
                                ).strip()
                                if canon_la and str(ex_v).upper() != canon_la.upper():
                                    eff_g[ck] = ex_v
                                elif canon_la and cv.upper() != canon_la.upper():
                                    eff_g[ck] = cv
                                else:
                                    eff_g[ck] = canon_la or ex_v
                                continue
                            except GeographyConflictError:
                                pass
                        raise GeographyConflictError(
                            f"Conflicting {ck} values: {ex_v!r} vs {cv!r}."
                        )
                else:
                    eff_g[ck] = cv
            if not eff_g:
                continue
            if not prev_o_s:
                if set(eff_g) != {"region"}:
                    out_arr[r_i] = resolve_oa_code(eff_g).anchor
                continue
            try:
                resolve_oa_code({"oa_code": prev_o_s, **eff_g})
            except GeographyConflictError:
                if repeated_stale_g:
                    compat_rep_s: dict[str, str] = {}
                    for rk, rvals in repeated_stale_g.items():
                        if rk in eff_g or len(rvals) != 1:
                            continue
                        rv = next(iter(rvals))
                        try:
                            resolve_oa_code({**eff_g, rk: rv})
                        except GeographyConflictError:
                            continue
                        compat_rep_s[rk] = rv
                    if compat_rep_s:
                        try:
                            resolve_oa_code({**eff_g, **compat_rep_s})
                            eff_g = {**eff_g, **compat_rep_s}
                        except GeographyConflictError:
                            pass
                if set(eff_g) == {"region"}:
                    try:
                        out_arr[r_i] = resolve_oa_code(eff_g).anchor
                    except GeographyConflictError:
                        out_arr[r_i] = ""
                else:
                    out_arr[r_i] = resolve_oa_code(eff_g).anchor
        return out_arr

    eff_oa: np.ndarray | None = None
    if carried_oa is not None and len(carried_oa) == n_hh:
        eff_oa = carried_oa
    elif "oa_code" in household:
        cur_oa = np.array(
            [
                ""
                if pd.isna(v)
                else (
                    ""
                    if (
                        s := (
                            v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        ).strip()
                    ).upper()
                    == "UNKNOWN"
                    else s.upper()
                )
                for v in household["oa_code"].to_numpy().tolist()
            ],
            dtype=object,
        )
        non_empty_cur_oa = [o for o in cur_oa.tolist() if o]
        if non_empty_cur_oa:
            from microcosm.geo import GeographyConflictError
            from policyengine_uk.utils.oa_resolver import lookup_oas

            check_cur_oa = lookup_oas(np.array(non_empty_cur_oa, dtype=str))
            if not check_cur_oa.matched.all():
                bad_oa = non_empty_cur_oa[int(np.flatnonzero(~check_cur_oa.matched)[0])]
                raise GeographyConflictError(
                    f"Unknown or invalid oa_code={bad_oa!r} in dataset."
                )
        if previous_household is not None and "oa_code" in previous_household:
            prev_raw_list = [
                ""
                if pd.isna(v)
                else (
                    ""
                    if (
                        s := (
                            v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        ).strip()
                    ).upper()
                    == "UNKNOWN"
                    else s
                )
                for v in previous_household["oa_code"].to_numpy().tolist()
            ]
            if (
                "household_id" in household.columns
                and "household_id" in previous_household.columns
            ):
                prev_map = dict(
                    zip(
                        previous_household["household_id"].to_numpy().tolist(),
                        prev_raw_list,
                    )
                )
                prev_oa = _filter_prev_oa_for_moves(
                    np.array(
                        [
                            prev_map.get(hh_id, "")
                            for hh_id in household["household_id"].to_numpy().tolist()
                        ],
                        dtype=object,
                    ),
                    cur_oa=cur_oa,
                )
                eff_oa = np.where(cur_oa != "", cur_oa, prev_oa)
            elif len(previous_household) == n_hh:
                prev_oa = _filter_prev_oa_for_moves(
                    np.array(prev_raw_list, dtype=object),
                    cur_oa=cur_oa,
                )
                eff_oa = np.where(cur_oa != "", cur_oa, prev_oa)
            else:
                eff_oa = np.where(
                    cur_oa != "",
                    cur_oa,
                    _filter_prev_oa_for_moves(
                        np.full(n_hh, "", dtype=object), cur_oa=cur_oa
                    ),
                )
        else:
            eff_oa = np.where(
                cur_oa != "",
                cur_oa,
                _filter_prev_oa_for_moves(
                    np.full(n_hh, "", dtype=object), cur_oa=cur_oa
                ),
            )
    elif previous_household is not None and "oa_code" in previous_household:
        prev_raw_list = [
            ""
            if pd.isna(v)
            else (
                ""
                if (
                    s := (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                ).upper()
                == "UNKNOWN"
                else s
            )
            for v in previous_household["oa_code"].to_numpy().tolist()
        ]
        if (
            "household_id" in household.columns
            and "household_id" in previous_household.columns
        ):
            prev_map = dict(
                zip(
                    previous_household["household_id"].to_numpy().tolist(),
                    prev_raw_list,
                )
            )
            eff_oa = _filter_prev_oa_for_moves(
                np.array(
                    [
                        prev_map.get(hh_id, "")
                        for hh_id in household["household_id"].to_numpy().tolist()
                    ],
                    dtype=object,
                )
            )
        elif len(previous_household) == n_hh:
            eff_oa = _filter_prev_oa_for_moves(np.array(prev_raw_list, dtype=object))
    else:
        resolved_from_geo = _filter_prev_oa_for_moves(np.full(n_hh, "", dtype=object))
        if np.any(resolved_from_geo != ""):
            eff_oa = resolved_from_geo

    if eff_oa is not None:
        from microcosm.geo import GeographyConflictError
        from policyengine_uk.utils.oa_resolver import lookup_oas

        eff_oa_norm = np.array(
            [str(o).strip().upper() if o else "" for o in eff_oa.tolist()],
            dtype=object,
        )
        non_empty_eff_oa = [o for o in eff_oa_norm.tolist() if o]
        if non_empty_eff_oa:
            check_eff_oa = lookup_oas(np.array(non_empty_eff_oa, dtype=str))
            if not check_eff_oa.matched.all():
                bad_oa = non_empty_eff_oa[int(np.flatnonzero(~check_eff_oa.matched)[0])]
                raise GeographyConflictError(
                    f"Unknown or invalid oa_code={bad_oa!r} in dataset."
                )
        attrs = lookup_oas(eff_oa_norm)
        region_values = np.where(
            attrs.matched,
            np.asarray(attrs.region, dtype=object),
            np.asarray(fallback_regions, dtype=object),
        )
    else:
        region_values = fallback_regions
    return pd.Series(region_values)


def _align_series_by_id(
    current_df: pd.DataFrame,
    previous_df: pd.DataFrame,
    prev_series: pd.Series,
    id_col: str = "household_id",
) -> pd.Series:
    """Align a Series indexed to ``previous_df`` onto ``current_df`` rows by ``id_col`` when unique."""
    if id_col in current_df.columns and id_col in previous_df.columns:
        from policyengine_uk.data.isa_income import _match_id_positions

        pos = _match_id_positions(
            previous_df[id_col].to_numpy(), current_df[id_col].to_numpy()
        )
        if (pos >= 0).all():
            return pd.Series(np.asarray(prev_series)[pos], index=current_df.index)
    return prev_series


def _align_previous_series(
    current_df: pd.DataFrame,
    previous_df: pd.DataFrame,
    column: str,
    id_col: str = "household_id",
) -> pd.Series:
    """Align ``previous_df[column]`` to ``current_df`` rows by ``id_col`` when unique."""
    return _align_series_by_id(current_df, previous_df, previous_df[column], id_col)


def uprate_council_tax(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
    *,
    carried_oa: np.ndarray | None = None,
    carried_region: np.ndarray | None = None,
):
    # Uprate council tax for a single year dataset.
    #
    # Each country's series is the growth in its council tax receipts: the
    # Band D level times the tax base, the number of Band D equivalent
    # dwellings. Household weights grow too, by their own series, so each bill
    # grows by receipts growth net of the weights' growth. A country's
    # weighted total then grows by its receipts growth. Growing the bills by
    # receipts growth counted the growth in households twice (#2067).

    council_tax = parameters.gov.economic_assumptions.yoy_growth.obr.council_tax
    region = _household_region_series(
        current_year.household,
        default_region="LONDON",
        previous_household=previous_year.household,
        carried_oa=carried_oa,
        carried_region=carried_region,
    )
    unrecognised = set(region) - set(_COUNCIL_TAX_GROWTH_SERIES)
    if unrecognised:
        raise ValueError(
            "Cannot uprate council tax for unrecognised regions: "
            f"{sorted(unrecognised)}"
        )
    weight_growth = parameters.get_child(household_weight_growth_path())(
        current_year.time_period
    )
    factor_by_region = {
        name: 1.0
        if series is None
        else (1 + council_tax.get_child(series)(current_year.time_period))
        / (1 + weight_growth)
        for name, series in _COUNCIL_TAX_GROWTH_SERIES.items()
    }
    limit = parameters.get_child(SCOTTISH_COUNCIL_TAX_GROWTH_LIMIT)(
        f"{current_year.time_period}-04-01"
    )
    if limit.in_effect:
        cap = limit.maximum_bill_growth
        factor_by_region["SCOTLAND"] = (
            1.0 if cap == 0 else min(factor_by_region["SCOTLAND"], 1 + cap)
        )
    factors = region.map(factor_by_region).to_numpy()
    prev_council_tax = _align_previous_series(
        current_year.household, previous_year.household, "council_tax", "household_id"
    )

    current_year.household["council_tax"] = prev_council_tax * factors
    if (
        "council_tax_benefit_reported" in previous_year.person.columns
        and "council_tax_benefit_reported" in current_year.person.columns
    ):
        # Keep reported reductions at the same share of their household bill.
        from policyengine_uk.data.isa_income import _match_id_positions

        p_hh_pos = _match_id_positions(
            current_year.household["household_id"].to_numpy(),
            current_year.person["person_household_id"].to_numpy(),
            many_to_one=True,
        )
        factors_arr = np.asarray(factors, dtype=float)
        if len(factors_arr) > 0:
            person_factors = np.where(
                p_hh_pos >= 0,
                factors_arr[np.clip(p_hh_pos, 0, len(factors_arr) - 1)],
                np.nan,
            )
        else:
            person_factors = np.full(len(p_hh_pos), np.nan, dtype=float)
        prev_ctb = _align_previous_series(
            current_year.person,
            previous_year.person,
            "council_tax_benefit_reported",
            "person_id",
        )
        person = current_year.person.copy()
        person["council_tax_benefit_reported"] = prev_ctb.to_numpy() * person_factors
        current_year.person = person
    return current_year


def uprate_water_and_sewerage_charges(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
    *,
    carried_oa: np.ndarray | None = None,
    carried_region: np.ndarray | None = None,
):
    # Uprate water and sewerage charges for a single year dataset, by country.

    if "water_and_sewerage_charges" not in previous_year.household.columns:
        return current_year
    region = _household_region_series(
        current_year.household,
        default_region="LONDON",
        previous_household=previous_year.household,
        carried_oa=carried_oa,
        carried_region=carried_region,
    )
    unrecognised = set(region) - set(_WATER_GROWTH_SERIES)
    if unrecognised:
        raise ValueError(
            "Cannot uprate water and sewerage charges for unrecognised regions: "
            f"{sorted(unrecognised)}"
        )
    growth_by_region = {}
    for name, series in _WATER_GROWTH_SERIES.items():
        rate = (
            None
            if series is None
            else parameters.get_child(f"{WATER_BILLS_GROWTH}.{series}")(
                current_year.time_period
            )
        )
        growth_by_region[name] = 0.0 if rate is None else rate
    growth_rates = region.map(growth_by_region).to_numpy()

    prev_water = _align_previous_series(
        current_year.household,
        previous_year.household,
        "water_and_sewerage_charges",
        "household_id",
    )
    current_year.household["water_and_sewerage_charges"] = prev_water * (
        1 + growth_rates
    )
    return current_year


def uprate_rent(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
    *,
    carried_oa: np.ndarray | None = None,
    carried_region: np.ndarray | None = None,
):
    # Uprate rent for a single year dataset.
    is_private_rented = current_year.household["tenure_type"] == "RENT_PRIVATELY"
    region = _household_region_series(
        current_year.household,
        default_region="UNKNOWN",
        previous_household=previous_year.household,
        carried_oa=carried_oa,
        carried_region=carried_region,
    )
    prev_rent = _align_previous_series(
        current_year.household, previous_year.household, "rent", "household_id"
    )
    growth = parameters.gov.economic_assumptions.yoy_growth
    year = int(current_year.time_period)
    social_rent_growth = growth.obr.social_rent(year)

    if year < 2022:
        logging.warning(
            "Rent uprating is not supported for years before 2022. Not applying uprating."
        )
        pass
    else:
        # Region.UNKNOWN has no regional index of its own, so those households
        # take the UK-wide one.
        region_index = np.array(region.values.astype(str))
        region_index = np.where(
            region_index == "UNKNOWN", "UNITED_KINGDOM", region_index
        )
        private_rent_growth = growth.ons.private_rental_prices(year)[region_index]
        current_year.household["rent"] = np.where(
            is_private_rented,
            prev_rent * (1 + private_rent_growth),
            prev_rent * (1 + social_rent_growth),
        )

    return current_year


def stored_student_loan_take_up(person: pd.DataFrame) -> np.ndarray | None:
    """The dataset's stored ``would_claim_student_loan`` for each row of
    ``person``, or None where the dataset does not supply the column.

    Raises if a value is missing or is not a boolean or the integer 0 or 1:
    cast to a boolean, a missing value would read as True.
    """
    if STUDENT_LOAN_TAKE_UP not in person.columns:
        return None
    values = person[STUDENT_LOAN_TAKE_UP]
    check_boolean_input(STUDENT_LOAN_TAKE_UP, values)
    return np.asarray(values, dtype=bool)


def uprate_student_loan_plans(
    current_year: UKSingleYearDataset,
    previous_year: UKSingleYearDataset,
    parameters: ParameterNode,
    base_year: int | None = None,
    *,
    carried_oa: np.ndarray | None = None,
    carried_region: np.ndarray | None = None,
) -> UKSingleYearDataset:
    """Retain observed student loan plans and add new entrants.

    Existing holders keep their recorded plan and the repayment amount passed
    to this helper. Course, funding and first-repayment dates are unavailable,
    so age and current residence cannot establish a different plan or a
    cancellation date. The enclosing uprating separately grows stored
    repayments with average earnings, which this helper does not change.

    Retaining recorded plans also leaves future cohort transitions from
    Plan 1 to Plan 2 in England and Wales at the 2012 intake, and from Plan 2
    to Plan 5 in England at the 2023 intake, unimplemented. Vahid Ahmadi's
    25 October 2026 review audit used enhanced_frs_2024_25 at revision
    2526edbb and the age-18 intake proxy. Among 7.14m recorded Plan 2 holders,
    it counted 0.53m in England whose proxy intake reached 2023 in 2026,
    1.57m in 2028 and 2.99m in 2031. Among 1.52m recorded Plan 1 holders,
    it counted none in England and Wales whose proxy intake reached 2012
    in 2025, 0.30m in 2028 and 0.68m in 2031. These approximate counts
    describe that reviewer's dataset audit; this change does not reproduce
    the audit or establish national population accuracy or revenue effects.
    See the audit and accepted follow-up scope:
    https://github.com/PolicyEngine/policyengine-uk/pull/2650#issuecomment-6396818516
    https://github.com/PolicyEngine/policyengine-uk/pull/2650#issuecomment-6397144626
    Date-aware cohort and cancellation work remains open under issue 2636.

    Projected datasets copy the base year with ages fixed. Each year's plans
    therefore start from that copy, not accumulated prior-year plan state.
    base_year is the year the data describe; without it, the previous year is
    taken as that year. This fallback can retain older plans too long and
    changes the future plan mix; it does not model exact cancellation dates.

    New entrants use the existing intake-at-18 approximation, year - age + 18,
    to extend the base year's age bands and add England's Plan 5 intakes.
    We use highest_education == TERTIARY as the signal for who is a graduate,
    then apply a flat take-up probability. Each person's take-up draw is keyed
    on person_id, so the same people take up a loan in every year and in any
    row order.

    New holders follow the funding nation's undergraduate repayment plan.
    Funding agency is unavailable in the dataset, so current household
    region proxies for it: England, Wales, SAAS for Scotland, and Student
    Finance NI for Northern Ireland. This cannot identify cross-border
    movers. An unknown region leaves the plan unchanged. See
    https://www.gov.uk/repaying-your-student-loan/which-repayment-plan-you-are-on.
    """
    # Skip if required columns don't exist yet (e.g., during
    # initial dataset creation before imputation runs)
    required = ("student_loan_plan", "highest_education", "person_id")
    if any(col not in current_year.person.columns for col in required):
        return current_year

    year = int(current_year.time_period)
    if base_year is None:
        base_year = int(previous_year.time_period)

    person = current_year.person.copy()
    hh_df = current_year.household
    hh_region = _household_region_series(
        hh_df,
        default_region="UNKNOWN",
        previous_household=previous_year.household,
        carried_oa=carried_oa,
        carried_region=carried_region,
    ).to_numpy()
    # Join region onto person via person_household_id with ID-format-tolerant matching.
    from policyengine_uk.data.isa_income import _match_id_positions

    p_hh_pos = _match_id_positions(
        hh_df["household_id"].to_numpy(),
        person["person_household_id"].to_numpy(),
        many_to_one=True,
    )
    if len(hh_region) > 0:
        region = np.where(
            p_hh_pos >= 0,
            hh_region[np.clip(p_hh_pos, 0, len(hh_region) - 1)],
            "UNKNOWN",
        ).astype(str)
    else:
        region = np.full(len(person), "UNKNOWN", dtype=str)

    age = person["age"].values.astype(int)
    base_plan = person["student_loan_plan"].values.copy().astype(str)
    highest_ed = person["highest_education"].values.astype(str)

    uni_start_year = year - age + 18
    is_england = np.isin(region, list(_ENGLAND_REGIONS))
    is_wales = region == "WALES"
    is_scotland = region == "SCOTLAND"
    is_northern_ireland = region == "NORTHERN_IRELAND"
    is_tertiary = highest_ed == "TERTIARY"

    # England introduced Plan 5 in 2023; Wales kept Plan 2. SAAS and
    # Student Finance NI use Plans 4 and 1 respectively for all intakes.
    # Current residence is the funding-nation proxy described above.
    new_borrower_plan = np.select(
        [
            is_scotland,
            is_northern_ireland,
            is_england & (uni_start_year >= _PLAN5_FIRST_UNI_START),
            (is_england | is_wales) & (uni_start_year >= _PLAN2_FIRST_UNI_START),
            is_england | is_wales,
        ],
        ["PLAN_4", "PLAN_1", "PLAN_5", "PLAN_2", "PLAN_1"],
        default="NONE",
    )

    # Initialize output arrays
    new_plan = base_plan.copy()
    repayments = person["student_loan_repayments"].values.copy()

    # Whether each person takes up a loan as a new borrower: the dataset's
    # stored decision where it supplies one, else one draw per person, the
    # same in every year, below the take-up rate.
    would_claim = stored_student_loan_take_up(person)
    if would_claim is None:
        draws = splitmix64_uniform(
            person["person_id"].values, salt=_STUDENT_LOAN_DRAW_SALT
        )
        would_claim = draws < _GRADUATE_LOAN_TAKE_UP

    # Helper to assign plans to eligible people
    def assign_new_borrowers(mask):
        """Assign the funding-nation plan to new borrowers who take it up."""
        sampled = mask & would_claim & (new_borrower_plan != "NONE")
        new_plan[sampled] = new_borrower_plan[sampled]
        repayments[sampled] = 0.0

    # === Step 1: Retain observed loan holders ===
    # Missing course and repayment dates do not establish a new plan or a
    # cancellation. The initialized arrays retain each recorded non-NONE
    # plan and repayment; the intake and region proxies apply only below.

    # === Step 2: Add holders in the extended pre-2012 age bands ===
    # Income-contingent (Plan 1) loans began with the 1998 intake, aged 44 in
    # 2024. With ages fixed, later years' 1998-and-later intakes reach older
    # ages: in 2029, ages 45 to 49 (the 1998 to 2002 intakes).
    # Target: NONE people who are tertiary-educated, older than the base
    # year's oldest Plan 1 holder, from the 1998 to 2011 intakes, whose loan
    # is not written off: at 65 for the 2005 and earlier intakes, otherwise
    # about 29 years after the course started.
    max_plan1_age_base = base_year - _PLAN1_FIRST_UNI_START + 18
    plan1_written_off = np.where(
        uni_start_year <= _PLAN1_LAST_AGE_65_WRITEOFF_UNI_START,
        age >= _PLAN1_WRITEOFF_AGE,
        uni_start_year + _PLAN1_WRITEOFF_YEARS <= year,
    )
    plan1_new_cohort = (
        (new_plan == "NONE")
        & is_tertiary
        & (age > max_plan1_age_base)
        & (uni_start_year >= _PLAN1_FIRST_UNI_START)
        & (uni_start_year < _PLAN2_FIRST_UNI_START)
        & ~plan1_written_off
    )
    assign_new_borrowers(plan1_new_cohort)

    # === Step 3: Add holders in the extended 2012-2022 age bands ===
    # In the base year Plan 2 holders are at most the age of the 2012 intake
    # (30 in 2024). With ages fixed, by 2029 Plan 2 reaches age 35.
    # Target: NONE people who are tertiary-educated, older than the base
    # year's oldest Plan 2 holder, whose uni_start_year is 2012-2022.
    max_plan2_age_base = base_year - _PLAN2_FIRST_UNI_START + 18
    plan2_new_cohort = (
        (new_plan == "NONE")
        & is_tertiary
        & (age > max_plan2_age_base)
        & (uni_start_year >= _PLAN2_FIRST_UNI_START)
        & (uni_start_year < _PLAN5_FIRST_UNI_START)
    )
    assign_new_borrowers(plan2_new_cohort)

    # === Step 4: Add Plan 5 holders (new plan from 2023) ===
    # Plan 5 is England's, and did not exist in the base year. The other
    # nations' 2023-and-later intakes are on plans (2, 4 and 1) the base year
    # already holds at those ages, so no holders are added there.
    # Eligible: tertiary-educated NONE people in England who would have
    # started uni 2023+.
    # Age constraint: must be 21+ (finished 3-year degree) to be repaying.
    plan5_eligible = (
        (new_plan == "NONE")
        & is_tertiary
        & is_england
        & (uni_start_year >= _PLAN5_FIRST_UNI_START)
        & (age >= 21)
    )
    assign_new_borrowers(plan5_eligible)

    # Write back to the person table (without the merged region column).
    person_out = current_year.person.copy()
    person_out["student_loan_plan"] = new_plan
    person_out["student_loan_repayments"] = repayments
    current_year.person = person_out

    return current_year


def reset_uprating(
    dataset: UKMultiYearDataset,
):
    # Remove all uprating from the dataset.

    first_year = min(dataset.datasets.keys())
    for year in dataset.datasets:
        if year != first_year:
            dataset.datasets[year] = dataset.datasets[first_year].copy()
            dataset.datasets[year].time_period = str(year)

    return dataset


def reset_growthfactor_uprating(
    dataset: UKMultiYearDataset,
):
    uprating = _uprating_index_map()

    growthfactor_uprated_variables = {
        variable for variables in uprating.values() for variable in variables
    }
    growthfactor_uprated_variables.update(
        {"council_tax", "council_tax_benefit_reported", "rent", ISA_INTEREST}
    )
    growthfactor_uprated_variables.update(COUNTRY_UPRATED_INPUTS)
    growthfactor_uprated_variables.update(_unmapped_uprating_indices(uprating))
    growthfactor_uprated_variables.difference_update(DATASET_UPRATING_EXCLUSIONS)

    first_year = min(dataset.datasets.keys())
    base_year_dataset = dataset.datasets[first_year]
    base_energy = DECLARED_ENERGY_INPUTS.intersection(
        base_year_dataset.household.columns
    )

    carried_reset_isa = None
    carried_reset_isa_ids = None
    if ISA_INTEREST in base_year_dataset.person:
        carried_reset_isa = interest_values(base_year_dataset.person, ISA_INTEREST)
        carried_reset_isa_ids = (
            base_year_dataset.person["person_id"].to_numpy()
            if "person_id" in base_year_dataset.person.columns
            else None
        )
    elif NON_CASH_ISA_INTEREST in base_year_dataset.person:
        carried_reset_isa = interest_values(
            base_year_dataset.person, NON_CASH_ISA_INTEREST
        )
        carried_reset_isa_ids = (
            base_year_dataset.person["person_id"].to_numpy()
            if "person_id" in base_year_dataset.person.columns
            else None
        )

    for year in sorted(dataset.datasets):
        if year == first_year:
            continue
        current_year_dataset = dataset.datasets[year]
        aligned_reset_isa = _align_person_values(
            current_year_dataset.person, carried_reset_isa, carried_reset_isa_ids
        )
        current_energy = DECLARED_ENERGY_INPUTS.intersection(
            current_year_dataset.household.columns
        )
        shared_energy = current_energy.intersection(base_energy)
        replace_energy_group = bool(current_energy) and current_energy <= base_energy
        reset_energy = replace_energy_group or (
            current_year_dataset.energy_price_basis
            == base_year_dataset.energy_price_basis
        )
        preserve_bsp = BEREAVEMENT_SPLIT_INPUTS.issubset(
            base_year_dataset.person.columns
        ) or BEREAVEMENT_SPLIT_INPUTS.issubset(current_year_dataset.person.columns)

        # One declaration describes every stored energy amount. Keep the
        # later group intact if a partial reset would mix different bases.
        pre_reset_savings_gross = None
        if (
            SAVINGS_INTEREST in current_year_dataset.person.columns
            and SAVINGS_INTEREST not in base_year_dataset.person.columns
            and current_year_dataset.isa_income_contract["projection"] == "legacy_gross"
            and current_year_dataset.isa_income_contract["representation"] == "additive"
            and (
                getattr(current_year_dataset, "_inherited_isa", None) is not None
                or any(
                    col in current_year_dataset.person.columns
                    for col in (
                        ISA_INTEREST,
                        NON_CASH_ISA_INTEREST,
                        TAX_FREE_INTEREST,
                    )
                )
            )
        ):
            pre_reset_savings_gross = gross_interest(current_year_dataset)
        ordered_reset_variables = sorted(
            growthfactor_uprated_variables,
            key=lambda v: (v == SAVINGS_INTEREST, v),
        )
        for table_name in current_year_dataset.table_names:
            base_table = getattr(base_year_dataset, table_name)
            current_table = getattr(current_year_dataset, table_name)
            for variable in ordered_reset_variables:
                # Split BSP amounts do not reflect economic growth. In a
                # schema transition, the base amount can include other benefits.
                if variable == "bsp_reported" and preserve_bsp:
                    continue
                if variable in current_table.columns and variable in base_table.columns:
                    if (
                        variable == ISA_INTEREST
                        and current_year_dataset.isa_income_contract["projection"]
                        == "legacy_gross"
                    ):
                        continue
                    if variable == SAVINGS_INTEREST:
                        if (
                            current_year_dataset.isa_income_contract["projection"]
                            == "legacy_gross"
                        ):
                            values = _align_series_by_id(
                                current_table,
                                base_table,
                                gross_interest(base_year_dataset),
                                id_col="person_id",
                            )
                            if (
                                current_year_dataset.isa_income_contract[
                                    "representation"
                                ]
                                == "additive"
                            ):
                                values = values - effective_tax_free(
                                    current_table, previous_isa=aligned_reset_isa
                                )
                        else:
                            values = _align_series_by_id(
                                current_table,
                                base_table,
                                ordinary_interest(base_year_dataset),
                                id_col="person_id",
                            )
                        current_table[variable] = values
                    else:
                        current_table[variable] = _align_previous_series(
                            current_table,
                            base_table,
                            variable,
                            id_col=f"{table_name}_id",
                        ).values
                elif (
                    variable == SAVINGS_INTEREST and pre_reset_savings_gross is not None
                ):
                    # Re-normalize from the pre-reset recovered legacy gross
                    # amount using the frozen (un-uprated) reset exemption
                    # rather than the baseline-scaled or pre-reset exemption
                    # that was subtracted during an earlier Simulation load.
                    current_table[variable] = (
                        pre_reset_savings_gross
                        - effective_tax_free(
                            current_table, previous_isa=aligned_reset_isa
                        )
                    )
                    if aligned_reset_isa is not None and not any(
                        col in current_table.columns
                        for col in (
                            ISA_INTEREST,
                            NON_CASH_ISA_INTEREST,
                            TAX_FREE_INTEREST,
                        )
                    ):
                        current_year_dataset._inherited_isa = np.asarray(
                            aligned_reset_isa, dtype=float
                        ).copy()
        if reset_energy:
            for variable in shared_energy:
                current_year_dataset.household[variable] = _align_previous_series(
                    current_year_dataset.household,
                    base_year_dataset.household,
                    variable,
                    id_col="household_id",
                ).values
        if replace_energy_group:
            current_year_dataset.energy_price_basis = (
                base_year_dataset.energy_price_basis
            )
        if ISA_INTEREST in current_year_dataset.person:
            carried_reset_isa = interest_values(
                current_year_dataset.person, ISA_INTEREST
            )
            carried_reset_isa_ids = (
                current_year_dataset.person["person_id"].to_numpy()
                if "person_id" in current_year_dataset.person.columns
                else None
            )
        elif NON_CASH_ISA_INTEREST in current_year_dataset.person:
            carried_reset_isa = interest_values(
                current_year_dataset.person, NON_CASH_ISA_INTEREST
            )
            carried_reset_isa_ids = (
                current_year_dataset.person["person_id"].to_numpy()
                if "person_id" in current_year_dataset.person.columns
                else None
            )

    return dataset
