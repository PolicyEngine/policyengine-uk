"""Versioned savings-interest input semantics at UK dataset boundaries.

Legacy data holds ISA interest inside gross savings interest. Calculator
inputs and normalized datasets hold ordinary interest plus a separate tax-free
aggregate. Projection origin is independent of that representation.
"""

import copy
import json
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
from policyengine_core.periods import period as period_
from policyengine_core.simulations.simulation import (
    _latest_input_key,
    _uprating_index_value,
)


ISA_INCOME_CONTRACT_KEY = "policyengine_uk.isa_income_contract"
SAVINGS_INTEREST = "savings_interest_income"
ISA_INTEREST = "individual_savings_account_interest_income"
NON_CASH_ISA_INTEREST = "non_cash_isa_cash_interest"
TAX_FREE_INTEREST = "tax_free_savings_income"
LEGACY_CONTRACT = {
    "version": 1,
    "representation": "legacy_gross",
    "projection": "legacy_gross",
}
ADDITIVE_CONTRACT = {
    "version": 1,
    "representation": "additive",
    "projection": "additive",
}
MISSING_CONTRACT = object()


def latest_input(simulation, name, period, *, earlier=False):
    """Core's branch-readable input selection, excluding calculated caches."""
    period = period_(period)
    holder = simulation.get_holder(name)
    definition_period = simulation.tax_benefit_system.variables[name].definition_period
    candidates = [
        source
        for source in holder.get_input_periods(simulation.branch_name)
        if (source.start < period.start if earlier else source.start <= period.start)
        and holder.get_array(source, simulation.branch_name) is not None
    ]
    return max(
        candidates,
        key=lambda source: _latest_input_key(source, definition_period),
        default=None,
    )


def has_isa_interest_detail_input(simulation, period):
    """Work on generic Core simulations as well as UK dataset simulations."""
    return latest_input(simulation, "non_cash_isa_cash_interest", period) is not None


def isa_interest_income_default(simulation, period):
    """Formula-only ISA detail/input fallback, valid on generic Core too.

    Core gives a supplied total for this period priority before calling the
    formula. A newer detail can supply a new observation, but a same-period
    or older of-which amount cannot replace a supplied total. Earlier totals
    carry under the legacy contract or grow by the actual ONS index under
    the additive contract. Calculated caches are never sources.
    """
    period = period_(period)
    source = latest_input(simulation, ISA_INTEREST, period)
    detail = latest_input(simulation, "non_cash_isa_cash_interest", period)
    definition_period = simulation.tax_benefit_system.variables[
        ISA_INTEREST
    ].definition_period
    if detail is not None and (
        source is None
        or _latest_input_key(detail, definition_period)
        > _latest_input_key(source, definition_period)
    ):
        return simulation.calculate("non_cash_isa_cash_interest", period)
    if source is None:
        ds = getattr(simulation, "dataset", None)
        if ds is not None and hasattr(ds, "datasets"):
            target_year = period.start.year
            matching_years = [
                y
                for y in sorted(ds.datasets.keys())
                if int(y) <= target_year
                and getattr(ds.datasets[y], "_inherited_isa", None) is not None
            ]
            if matching_years:
                src_year = max(matching_years)
                src_ds = ds.datasets[src_year]
                inh = getattr(src_ds, "_inherited_isa", None)
                inh_ids = getattr(src_ds, "_inherited_isa_person_ids", None)
                values = None
                if inh is not None:
                    inh_arr = np.asarray(inh, dtype=float)
                    if inh_ids is not None:
                        pops = getattr(simulation, "populations", None) or {}
                        sim_pids = (
                            np.asarray(pops["person"].ids)
                            if "person" in pops
                            and len(pops["person"].ids) == simulation.person.count
                            else (
                                np.asarray(simulation.calculate("person_id", period))
                                if "person_id"
                                in simulation.tax_benefit_system.variables
                                else None
                            )
                        )
                        if sim_pids is not None and len(sim_pids) > 0:
                            pos = _match_id_positions(inh_ids, sim_pids)
                            if (pos >= 0).all():
                                values = inh_arr[pos]
                    if values is None and len(inh_arr) == simulation.person.count:
                        values = inh_arr
                if values is not None:
                    if simulation_contract(simulation, target_year)[
                        "projection"
                    ] == "legacy_gross" or int(src_year) == int(target_year):
                        return values
                    return _scale_non_cash_isa_detail(
                        values,
                        src_year,
                        target_year,
                        parameters=simulation.tax_benefit_system.parameters,
                    )
        return None
    values = simulation.get_holder(ISA_INTEREST).get_array(
        source, simulation.branch_name
    )
    if (
        simulation_contract(simulation, period.start.year)["projection"]
        == "legacy_gross"
    ):
        return values
    index = simulation.tax_benefit_system.parameters.get_child(
        "gov.economic_assumptions.indices.ons.household_interest_income"
    )
    source_index = _uprating_index_value(index, source.start)
    target_index = _uprating_index_value(index, period.start)
    factor = (
        target_index / source_index
        if source_index not in (None, 0) and target_index is not None
        else 1
    )
    return values * factor


def _error(message):
    return ValueError("ISA income contract: " + message)


def validate_contract(contract):
    if not isinstance(contract, dict) or set(contract) != {
        "version",
        "representation",
        "projection",
    }:
        raise _error("expected version, representation and projection.")
    if type(contract["version"]) is not int or contract["version"] != 1:
        raise _error("unsupported version.")
    if not all(
        isinstance(contract[key], str) for key in ("representation", "projection")
    ):
        raise _error("representation and projection must be strings.")
    pair = (contract["representation"], contract["projection"])
    if pair not in {
        ("legacy_gross", "legacy_gross"),
        ("additive", "legacy_gross"),
        ("additive", "additive"),
    }:
        raise _error("unknown or contradictory representation/projection.")
    return copy.deepcopy(contract)


def contracts_for_years(marker, years):
    """Validate a uniform contract or an envelope covering the required years."""
    years = [str(int(year)) for year in years]
    if marker is MISSING_CONTRACT:
        marker = LEGACY_CONTRACT
    if isinstance(marker, dict) and set(marker) == {"version", "years"}:
        if type(marker["version"]) is not int or marker["version"] != 1:
            raise _error("unsupported envelope version.")
        entries = marker["years"]
        if not isinstance(entries, dict):
            raise _error("years must be a mapping.")
        validated = {}
        for year, contract in entries.items():
            if (
                not isinstance(year, str)
                or not year.isdigit()
                or str(int(year)) != year
            ):
                raise _error("year keys must be fiscal-year strings.")
            validated[year] = validate_contract(contract)
        if set(years) - set(validated):
            raise _error("the envelope omits a dataset year.")
        return {int(year): copy.deepcopy(validated[year]) for year in years}
    contract = validate_contract(marker)
    return {int(year): copy.deepcopy(contract) for year in years}


def contract_envelope(contracts):
    return {
        "version": 1,
        "years": {
            str(int(year)): validate_contract(contract)
            for year, contract in sorted(contracts.items())
        },
    }


def read_h5_contract(path):
    """Read metadata without exposing it as a Core dataset variable."""
    if path is None or not Path(path).is_file() or Path(path).suffix != ".h5":
        return MISSING_CONTRACT
    with h5py.File(path, "r") as file:
        if ISA_INCOME_CONTRACT_KEY not in file.attrs:
            return MISSING_CONTRACT
        encoded = file.attrs[ISA_INCOME_CONTRACT_KEY]
    try:
        if isinstance(encoded, bytes):
            encoded = encoded.decode("utf-8")
        return json.loads(encoded)
    except (TypeError, ValueError, UnicodeError) as error:
        raise _error("malformed H5 metadata.") from error


def read_object_contract(dataset):
    """Read declared metadata without Core's dynamic dataset-variable lookup."""
    try:
        return object.__getattribute__(dataset, "isa_income_contract")
    except AttributeError:
        return MISSING_CONTRACT


def resolve_contracts(explicit, stored, years):
    """An absent declaration is a default, not a contradictory explicit one."""
    explicit_map = (
        None if explicit is MISSING_CONTRACT else contracts_for_years(explicit, years)
    )
    stored_map = (
        None if stored is MISSING_CONTRACT else contracts_for_years(stored, years)
    )
    if (
        explicit_map is not None
        and stored_map is not None
        and explicit_map != stored_map
    ):
        raise _error("explicit object and file metadata disagree.")
    return explicit_map or stored_map or contracts_for_years(MISSING_CONTRACT, years)


def interest_values(table, name):
    if name not in table:
        return np.zeros(len(table), dtype=float)
    try:
        values = pd.to_numeric(table[name], errors="raise").to_numpy(dtype=float)
    except (TypeError, ValueError) as error:
        raise _error(f"{name} must be numeric.") from error
    if not np.isfinite(values).all():
        raise _error(f"{name} must be finite.")
    return values


def _str_id_key(val) -> str:
    if isinstance(val, (bytes, np.bytes_)):
        return val.decode("utf-8", errors="replace")
    return str(val)


def _norm_id_key(val):
    if isinstance(val, (bytes, np.bytes_)):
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


def _align_person_values(target_table, source_values, source_person_ids):
    if (
        source_values is None
        or source_person_ids is None
        or "person_id" not in target_table.columns
    ):
        return source_values
    pos = _match_id_positions(source_person_ids, target_table["person_id"].to_numpy())
    if (pos >= 0).all():
        return np.asarray(source_values)[pos]
    return source_values


def _match_id_positions(
    source_ids, target_ids, *, many_to_one: bool = False
) -> np.ndarray:
    """Match target IDs against source IDs: exact first, then unmatched str, then unmatched norm.

    When ``many_to_one=True`` (e.g. matching person foreign keys to group IDs),
    multiple target entries may map to the same source row as long as the
    matched source key is unique among all source rows.
    """
    src_list = (
        list(source_ids)
        if isinstance(source_ids, (list, tuple))
        else np.asarray(source_ids).tolist()
    )
    tgt_list = (
        list(target_ids)
        if isinstance(target_ids, (list, tuple))
        else np.asarray(target_ids).tolist()
    )
    src_idx = pd.Index(src_list)
    positions = (
        src_idx.get_indexer(tgt_list).copy()
        if src_idx.is_unique
        else np.full(len(tgt_list), -1, dtype=int)
    )
    if not (positions < 0).any():
        return positions
    used_src = set(positions[positions >= 0].tolist())
    rem_src = (
        list(range(len(src_list)))
        if many_to_one
        else [i for i in range(len(src_list)) if i not in used_src]
    )
    rem_tgt = [j for j, p in enumerate(positions.tolist()) if p < 0]
    if rem_src and rem_tgt:
        src_str_by_key: dict[str, list[int]] = {}
        for i in rem_src:
            src_str_by_key.setdefault(_str_id_key(src_list[i]), []).append(i)
        tgt_raw_by_str: dict[str, set] = {}
        if not many_to_one:
            for j in rem_tgt:
                v = tgt_list[j]
                tgt_raw_by_str.setdefault(_str_id_key(v), set()).add(v)
        for j in rem_tgt:
            s_val = _str_id_key(tgt_list[j])
            cands = src_str_by_key.get(s_val)
            if not cands:
                continue
            if many_to_one:
                if len(cands) == 1:
                    positions[j] = cands[0]
                else:
                    unclaimed = [i for i in cands if i not in used_src]
                    if len(unclaimed) == 1:
                        positions[j] = unclaimed[0]
            elif len(cands) == 1 and len(tgt_raw_by_str.get(s_val, ())) == 1:
                positions[j] = cands[0]
    if not (positions < 0).any():
        return positions
    used_src = set(positions[positions >= 0].tolist())
    rem_src = (
        list(range(len(src_list)))
        if many_to_one
        else [i for i in range(len(src_list)) if i not in used_src]
    )
    rem_tgt = [j for j, p in enumerate(positions.tolist()) if p < 0]
    if rem_src and rem_tgt:
        src_norm_by_key: dict = {}
        for i in rem_src:
            src_norm_by_key.setdefault(_norm_id_key(src_list[i]), []).append(i)
        tgt_raw_by_norm: dict = {}
        if not many_to_one:
            for j in rem_tgt:
                v = tgt_list[j]
                tgt_raw_by_norm.setdefault(_norm_id_key(v), set()).add(v)
        for j in rem_tgt:
            n_val = _norm_id_key(tgt_list[j])
            cands = src_norm_by_key.get(n_val)
            if not cands:
                continue
            if many_to_one:
                if len(cands) == 1:
                    positions[j] = cands[0]
                else:
                    unclaimed = [i for i in cands if i not in used_src]
                    if len(unclaimed) == 1:
                        positions[j] = unclaimed[0]
            elif len(cands) == 1 and len(tgt_raw_by_norm.get(n_val, ())) == 1:
                positions[j] = cands[0]
    return positions


def effective_tax_free(table, previous_isa=None):
    # Validate supplied inputs, even when the aggregate overrides I.
    isa = interest_values(table, ISA_INTEREST)
    detail = (
        interest_values(table, NON_CASH_ISA_INTEREST)
        if NON_CASH_ISA_INTEREST in table
        else None
    )
    if TAX_FREE_INTEREST in table:
        return interest_values(table, TAX_FREE_INTEREST)
    if ISA_INTEREST in table:
        return isa
    if detail is not None:
        return detail
    return isa if previous_isa is None else previous_isa


def _scale_non_cash_isa_detail(values, source_year, target_year, parameters=None):
    if values is None or source_year is None or int(source_year) == int(target_year):
        return values
    if parameters is None:
        from policyengine_uk.system import system

        parameters = system.parameters
    index = parameters.get_child(
        "gov.economic_assumptions.indices.ons.household_interest_income"
    )
    source_index = _uprating_index_value(index, period_(int(source_year)).start)
    target_index = _uprating_index_value(index, period_(int(target_year)).start)
    factor = (
        target_index / source_index
        if source_index not in (None, 0) and target_index is not None
        else 1.0
    )
    return np.asarray(values, dtype=float) * factor


def _inherited_isa_for(dataset):
    inherited = getattr(dataset, "_inherited_isa", None)
    if inherited is None:
        return None
    return _align_person_values(
        dataset.person,
        inherited,
        getattr(dataset, "_inherited_isa_person_ids", None),
    )


def _inherited_non_cash_isa_detail_for(dataset):
    detail = getattr(dataset, "_inherited_non_cash_isa_detail", None)
    if detail is not None:
        return _align_person_values(
            dataset.person,
            detail,
            getattr(dataset, "_inherited_non_cash_isa_detail_person_ids", None),
        )
    if getattr(dataset, "_inherited_isa_source", None) == "detail":
        return _inherited_isa_for(dataset)
    return None


def ordinary_interest(dataset, previous_isa=None):
    contract = validate_contract(dataset.isa_income_contract)
    gross_or_ordinary = interest_values(dataset.person, SAVINGS_INTEREST)
    eff_prev = _inherited_isa_for(dataset) if previous_isa is None else previous_isa
    exempt = effective_tax_free(dataset.person, previous_isa=eff_prev)
    if (
        SAVINGS_INTEREST not in dataset.person
        and contract["projection"] == "legacy_gross"
    ):
        return -exempt
    return (
        gross_or_ordinary - exempt
        if contract["representation"] == "legacy_gross"
        else gross_or_ordinary
    )


def gross_interest(dataset, previous_isa=None):
    contract = validate_contract(dataset.isa_income_contract)
    values = interest_values(dataset.person, SAVINGS_INTEREST)
    eff_prev = _inherited_isa_for(dataset) if previous_isa is None else previous_isa
    exempt = effective_tax_free(dataset.person, previous_isa=eff_prev)
    if (
        SAVINGS_INTEREST not in dataset.person
        and contract["projection"] == "legacy_gross"
    ):
        return np.zeros(len(dataset.person), dtype=float)
    return values if contract["representation"] == "legacy_gross" else values + exempt


def normalized_single_year(
    dataset,
    previous_isa=None,
    previous_isa_source=None,
    previous_detail=None,
):
    """Detach before conversion; signed ordinary amounts preserve overrides."""
    out = dataset.copy()
    table = out.person
    eff_prev = _inherited_isa_for(out) if previous_isa is None else previous_isa
    eff_src = (
        getattr(out, "_inherited_isa_source", None)
        if previous_isa_source is None
        else previous_isa_source
    )
    eff_detail = (
        _inherited_non_cash_isa_detail_for(out)
        if previous_detail is None
        else previous_detail
    )
    exempt = effective_tax_free(table, eff_prev)
    if SAVINGS_INTEREST in table:
        values = interest_values(table, SAVINGS_INTEREST)
        if out.isa_income_contract["representation"] == "legacy_gross":
            values = values - exempt
        out.person = table.assign(**{SAVINGS_INTEREST: values})
    if (
        eff_prev is not None
        and ISA_INTEREST not in table
        and NON_CASH_ISA_INTEREST not in table
        and TAX_FREE_INTEREST not in table
    ):
        out._inherited_isa = np.asarray(eff_prev, dtype=float).copy()
        out._inherited_isa_person_ids = (
            table["person_id"].to_numpy().copy()
            if "person_id" in table.columns
            else None
        )
        if eff_src is not None:
            out._inherited_isa_source = eff_src
    if eff_detail is not None and NON_CASH_ISA_INTEREST not in table:
        out._inherited_non_cash_isa_detail = np.asarray(eff_detail, dtype=float).copy()
        out._inherited_non_cash_isa_detail_person_ids = (
            table["person_id"].to_numpy().copy()
            if "person_id" in table.columns
            else None
        )
    out.isa_income_contract = {
        **validate_contract(out.isa_income_contract),
        "representation": "additive",
    }
    return out


def normalized_dataset(dataset, parameters=None):
    from policyengine_uk.data.dataset_schema import UKMultiYearDataset

    # A cache stores the canonical object once. Revalidate declarations and
    # participating amounts, and retain that object when no multi-year ISA
    # inheritance propagation is needed.
    if all(
        validate_contract(dataset[year].isa_income_contract)["representation"]
        == "additive"
        for year in dataset.years
    ):
        seen_isa = False
        seen_detail = False
        needs_inheritance = False
        for year in sorted(dataset.years):
            p_cols = dataset[year].person.columns
            has_isa = ISA_INTEREST in p_cols
            has_tfsi = TAX_FREE_INTEREST in p_cols
            has_detail = NON_CASH_ISA_INTEREST in p_cols
            if (
                seen_isa
                and not has_isa
                and not has_tfsi
                and not has_detail
                and _inherited_isa_for(dataset[year]) is None
            ):
                needs_inheritance = True
            if (
                seen_detail
                and not has_detail
                and _inherited_non_cash_isa_detail_for(dataset[year]) is None
            ):
                needs_inheritance = True
            if has_isa or has_detail or _inherited_isa_for(dataset[year]) is not None:
                seen_isa = True
            if (
                has_detail
                or _inherited_non_cash_isa_detail_for(dataset[year]) is not None
            ):
                seen_detail = True
        if not needs_inheritance:
            for year in dataset.years:
                effective_tax_free(dataset[year].person)
                interest_values(dataset[year].person, SAVINGS_INTEREST)
            return dataset

    singles = []
    previous_isa = None
    previous_person_ids = None
    previous_isa_source = None
    previous_isa_year = None
    previous_detail = None
    previous_detail_person_ids = None
    previous_detail_year = None
    for year in sorted(dataset.years):
        single = dataset[year]
        single_contract = validate_contract(single.isa_income_contract)
        aligned_prev_isa = _align_person_values(
            single.person, previous_isa, previous_person_ids
        )
        if aligned_prev_isa is not None and (
            previous_isa_source == "detail"
            or single_contract["projection"] == "additive"
        ):
            aligned_prev_isa = _scale_non_cash_isa_detail(
                aligned_prev_isa,
                previous_isa_year,
                year,
                parameters=parameters,
            )
        aligned_prev_detail = _align_person_values(
            single.person, previous_detail, previous_detail_person_ids
        )
        if aligned_prev_detail is not None:
            aligned_prev_detail = _scale_non_cash_isa_detail(
                aligned_prev_detail,
                previous_detail_year,
                year,
                parameters=parameters,
            )
        singles.append(
            normalized_single_year(
                single,
                aligned_prev_isa,
                previous_isa_source=previous_isa_source,
                previous_detail=aligned_prev_detail,
            )
        )
        if NON_CASH_ISA_INTEREST in single.person:
            previous_detail = interest_values(single.person, NON_CASH_ISA_INTEREST)
            previous_detail_person_ids = (
                single.person["person_id"].to_numpy()
                if "person_id" in single.person.columns
                else None
            )
            previous_detail_year = year
        elif (
            previous_detail is None
            and _inherited_non_cash_isa_detail_for(single) is not None
        ):
            previous_detail = _inherited_non_cash_isa_detail_for(single)
            previous_detail_person_ids = (
                single.person["person_id"].to_numpy()
                if "person_id" in single.person.columns
                else None
            )
            previous_detail_year = year
        if ISA_INTEREST in single.person:
            previous_isa = interest_values(single.person, ISA_INTEREST)
            previous_person_ids = (
                single.person["person_id"].to_numpy()
                if "person_id" in single.person.columns
                else None
            )
            previous_isa_source = "isa"
            previous_isa_year = year
        elif NON_CASH_ISA_INTEREST in single.person:
            previous_isa = interest_values(single.person, NON_CASH_ISA_INTEREST)
            previous_person_ids = (
                single.person["person_id"].to_numpy()
                if "person_id" in single.person.columns
                else None
            )
            previous_isa_source = "detail"
            previous_isa_year = year
        elif previous_isa is None and _inherited_isa_for(single) is not None:
            previous_isa = _inherited_isa_for(single)
            previous_person_ids = (
                single.person["person_id"].to_numpy()
                if "person_id" in single.person.columns
                else None
            )
            previous_isa_source = (
                getattr(single, "_inherited_isa_source", None) or "isa"
            )
            previous_isa_year = year
    out = UKMultiYearDataset(datasets=singles)
    if hasattr(dataset, "_cgt_extension_provenance"):
        out._cgt_extension_provenance = copy.deepcopy(dataset._cgt_extension_provenance)
    return out


def legacy_projection_source(dataset):
    """Undo only representation conversion before the old gross projection."""
    contract = validate_contract(dataset.isa_income_contract)
    if contract != {**LEGACY_CONTRACT, "representation": "additive"}:
        return dataset
    out = dataset.copy()
    if SAVINGS_INTEREST in out.person:
        out.person = out.person.assign(**{SAVINGS_INTEREST: gross_interest(out)})
    out.isa_income_contract = copy.deepcopy(LEGACY_CONTRACT)
    return out


def simulation_contract(simulation, year):
    contracts = getattr(simulation, "_isa_income_contracts", {})
    year = int(str(year)[:4])
    if year in contracts:
        return validate_contract(contracts[year])
    earlier = [stored for stored in contracts if stored <= year]
    return validate_contract(contracts[max(earlier)] if earlier else ADDITIVE_CONTRACT)
