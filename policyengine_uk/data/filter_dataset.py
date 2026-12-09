import typing

import numpy as np
import pandas as pd

from policyengine_uk.utils.uk_totals import add_uk_totals, uk_total_columns

if typing.TYPE_CHECKING:
    from policyengine_uk import Microsimulation
    from policyengine_uk.data import UKSingleYearDataset


def filter_dataset(
    sim: "Microsimulation", household_id: int, year: int = 2026
) -> "UKSingleYearDataset":
    from policyengine_uk import Microsimulation
    from policyengine_uk.data import UKSingleYearDataset

    """
    Extract a single household from a simulation dataset.

    This function creates a new dataset containing only the specified household
    and the associated benefit units and people within that household.

    Values imputed across the whole population (months_since_last_birthday and
    attends_private_school) are taken from sim for the given year and carried
    in as inputs for that year. A multi-year dataset holding only this year
    recomputes them for later years, where one household alone need not get
    the values it had in sim. Private school attendance ranks incomes, so the
    first extract from a simulation computes its taxes and benefits.

    The extract also carries the UK totals its shares of national totals are
    taken by (policyengine_uk.utils.uk_totals), worked out over the whole
    dataset unless it carries them already, so it keeps the shares it had in
    sim rather than taking every UK total.

    Parameters
    ----------
    sim : Microsimulation
        The microsimulation object containing the dataset.
    household_id : int
        The ID of the household to extract.
    year : int, default 2026
        The dataset year to filter.

    Returns
    -------
    UKSingleYearDataset
        A new dataset containing only data for the specified household.
    """
    dataset: UKSingleYearDataset = sim.dataset[year]
    new_dataset = dataset.copy()
    if not set(uk_total_columns()) <= set(new_dataset.household.columns):
        new_dataset = add_uk_totals(new_dataset)
    person = new_dataset.person
    # These are imputed across the whole population: birthdays are spread over
    # the year, and private school attendance follows each household's income
    # percentile (one household alone would rank at the 100th). Carry each
    # person's value across rather than recompute it for one household.
    from policyengine_uk.data.id_matching import _match_id_positions

    def _lookup_series_by_id(series: pd.Series, target_ids) -> np.ndarray:
        pos = _match_id_positions(series.index.to_numpy(), np.asarray(target_ids))
        if (pos >= 0).all():
            return series.iloc[pos].to_numpy()
        return series.loc[target_ids].to_numpy()

    pops = getattr(sim, "populations", None) or {}
    person_pop_ids = np.asarray(pops["person"].ids) if "person" in pops else None
    for variable in ("months_since_last_birthday", "attends_private_school"):
        if variable not in person.columns:
            calc_vals = np.asarray(sim.calculate(variable, year))
            p_index = (
                person_pop_ids
                if person_pop_ids is not None and len(person_pop_ids) == len(calc_vals)
                else np.asarray(sim.calculate("person_id", year))
            )
            values = pd.Series(calc_vals, index=p_index)
            person = person.assign(
                **{variable: _lookup_series_by_id(values, person.person_id)}
            )
    hh_id_col = new_dataset.household.household_id
    hh_pop_ids_top = np.asarray(pops["household"].ids) if "household" in pops else None
    hh_pos = _match_id_positions(hh_id_col.to_numpy(), [household_id])
    full_hh_pos_top = None
    if hh_pop_ids_top is not None:
        full_hh_pos_top = _match_id_positions(hh_pop_ids_top, hh_id_col.to_numpy())
        if hh_pos[0] < 0:
            pop_q = _match_id_positions(hh_pop_ids_top, [household_id])
            if pop_q[0] >= 0:
                matches = np.flatnonzero(full_hh_pos_top == int(pop_q[0]))
                if len(matches) == 1:
                    hh_pos = np.array([int(matches[0])], dtype=int)
    if hh_pos[0] >= 0:
        hh = new_dataset.household.iloc[[int(hh_pos[0])]].copy()
    else:
        hh = new_dataset.household.iloc[0:0].copy()
    p_hh_col = person.person_household_id
    if hh_pos[0] >= 0:
        p_hh_pos = _match_id_positions(
            hh_id_col.to_numpy(), p_hh_col.to_numpy(), many_to_one=True
        )
        if (
            (p_hh_pos < 0).any()
            and hh_pop_ids_top is not None
            and full_hh_pos_top is not None
        ):
            pop_to_row = {
                int(pop_i): row_i
                for row_i, pop_i in enumerate(full_hh_pos_top.tolist())
                if pop_i >= 0
            }
            missing_p = p_hh_pos < 0
            p_pop_pos = _match_id_positions(
                hh_pop_ids_top,
                p_hh_col.to_numpy()[missing_p],
                many_to_one=True,
            )
            p_hh_pos = p_hh_pos.copy()
            p_hh_pos[missing_p] = [
                pop_to_row.get(int(pp), -1) for pp in p_pop_pos.tolist()
            ]
        if (
            (p_hh_pos < 0).any()
            and person_pop_ids is not None
            and "household" in pops
            and full_hh_pos_top is not None
        ):
            pop_to_row = {
                int(pop_i): row_i
                for row_i, pop_i in enumerate(full_hh_pos_top.tolist())
                if pop_i >= 0
            }
            p_pop_pos_all = _match_id_positions(
                person_pop_ids, person.person_id.to_numpy()
            )
            hh_members = np.asarray(pops["household"].members_entity_id).tolist()
            p_hh_pos = p_hh_pos.copy()
            for r_i in np.flatnonzero(p_hh_pos < 0).tolist():
                pop_p_i = int(p_pop_pos_all[r_i])
                if 0 <= pop_p_i < len(hh_members):
                    p_hh_pos[r_i] = pop_to_row.get(int(hh_members[pop_p_i]), -1)
        p_mask = pd.Series(p_hh_pos == int(hh_pos[0]), index=person.index)
    else:
        p_mask = pd.Series(False, index=person.index)
    # Match person -> benunit on the FULL person table before slicing to one
    # household so exact matches on other households' residents disambiguate
    # ID format drift (e.g. ["1", "01"] -> ["001", "01"]).
    full_bu_ids_arr = new_dataset.benunit.benunit_id.to_numpy()
    full_p_bu_pos = (
        _match_id_positions(
            full_bu_ids_arr, person.person_benunit_id.to_numpy(), many_to_one=True
        )
        if len(full_bu_ids_arr) > 0 and len(person) > 0
        else np.full(len(person), -1, dtype=int)
    )
    if (full_p_bu_pos < 0).any() and "benunit" in pops and len(full_bu_ids_arr) > 0:
        bu_pop_ids = np.asarray(pops["benunit"].ids)
        full_bu_pos = _match_id_positions(bu_pop_ids, full_bu_ids_arr)
        bu_pop_to_row = {
            int(pop_i): row_i
            for row_i, pop_i in enumerate(full_bu_pos.tolist())
            if pop_i >= 0
        }
        full_p_bu_pos = full_p_bu_pos.copy()
        missing_bu = full_p_bu_pos < 0
        p_bu_pop_pos = _match_id_positions(
            bu_pop_ids,
            person.person_benunit_id.to_numpy()[missing_bu],
            many_to_one=True,
        )
        full_p_bu_pos[missing_bu] = [
            bu_pop_to_row.get(int(bp), -1) for bp in p_bu_pop_pos.tolist()
        ]
        if (full_p_bu_pos < 0).any() and person_pop_ids is not None:
            p_pop_pos_all = _match_id_positions(
                person_pop_ids, person.person_id.to_numpy()
            )
            bu_members = np.asarray(pops["benunit"].members_entity_id).tolist()
            for r_i in np.flatnonzero(full_p_bu_pos < 0).tolist():
                pop_p_i = int(p_pop_pos_all[r_i])
                if 0 <= pop_p_i < len(bu_members):
                    full_p_bu_pos[r_i] = bu_pop_to_row.get(int(bu_members[pop_p_i]), -1)
    new_dataset.person = person[p_mask].copy()
    if len(hh) == 1 and len(new_dataset.person) > 0:
        canon_hh_id = hh["household_id"].iloc[0]
        if not all(
            v == canon_hh_id and type(v) is type(canon_hh_id)
            for v in new_dataset.person["person_household_id"].to_numpy().tolist()
        ):
            new_dataset.person["person_household_id"] = pd.Series(
                [canon_hh_id] * len(new_dataset.person),
                index=new_dataset.person.index,
                dtype=hh["household_id"].dtype,
            )
    if "oa_code" in sim.tax_benefit_system.variables and len(hh) > 0:
        from policyengine_core import periods as pe_periods
        from policyengine_uk.utils.oa_resolver import effective_oa_code, lookup_oas

        eff_oas = effective_oa_code(sim.household, pe_periods.period(year))
        hh_pop_ids = np.asarray(pops["household"].ids) if "household" in pops else None
        hh_ids = (
            hh_pop_ids
            if hh_pop_ids is not None and len(hh_pop_ids) == len(eff_oas)
            else np.asarray(sim.calculate("household_id", year))
        )
        full_hh_pos = _match_id_positions(hh_ids, hh_id_col.to_numpy())
        sel_sim_hh_idx = (
            int(full_hh_pos[int(hh_pos[0])])
            if hh_pos[0] >= 0
            and int(hh_pos[0]) < len(full_hh_pos)
            and full_hh_pos[int(hh_pos[0])] >= 0
            else -1
        )

        def _lookup_hh_series(series: pd.Series) -> np.ndarray:
            if 0 <= sel_sim_hh_idx < len(series):
                return series.iloc[[sel_sim_hh_idx]].to_numpy()
            return _lookup_series_by_id(series, hh.household_id)

        oa_series = pd.Series(
            [
                (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                for v in np.asarray(eff_oas).tolist()
            ],
            index=hh_ids,
        )
        carried_oas = _lookup_hh_series(oa_series)
        if "oa_code" not in hh.columns:
            if any(o and o.upper() != "UNKNOWN" for o in carried_oas.tolist()):
                hh = hh.assign(oa_code=carried_oas)
        else:
            existing_oas = hh["oa_code"].tolist()
            merged_oas = []
            for cur, carried in zip(existing_oas, carried_oas.tolist()):
                cur_s = (
                    (
                        cur.decode("utf-8") if isinstance(cur, bytes) else str(cur)
                    ).strip()
                    if cur is not None and not pd.isna(cur)
                    else ""
                )
                merged_oas.append(
                    carried if (carried and carried.upper() != "UNKNOWN") else cur_s
                )
            hh = hh.assign(oa_code=merged_oas)
        if "oa_code" in hh.columns and "brma" in sim.tax_benefit_system.variables:
            brma_raw = sim.calculate("brma", year, decode_enums=True)
            brma_series = pd.Series(
                [
                    (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                    for v in np.asarray(brma_raw).tolist()
                ],
                index=hh_ids,
            )
            carried_brmas = _lookup_hh_series(brma_series).tolist()
            primary_brmas = lookup_oas(
                np.array(hh["oa_code"].tolist(), dtype=str)
            ).brma.tolist()
            if "brma" in hh.columns or any(
                cb and pb and cb != pb for cb, pb in zip(carried_brmas, primary_brmas)
            ):
                hh = hh.assign(brma=carried_brmas)
        # For unanchored rows (e.g. a prior-year region/LA/BRMA move with no
        # OA in this year), preserve effective region/country/LA/BRMA so
        # reloading the extracted single-year dataset does not revert to London.
        eff_hh_oas = (
            hh["oa_code"].tolist() if "oa_code" in hh.columns else [""] * len(hh)
        )
        unanchored_mask = [
            not (o and str(o).strip() and str(o).strip().upper() != "UNKNOWN")
            for o in eff_hh_oas
        ]
        if any(unanchored_mask):
            target_period = pe_periods.period(year)
            input_keys = getattr(sim, "_user_input_keys", None)
            visible_branches = sim._get_visible_branch_names()
            for geo_col in ("region", "country", "local_authority", "brma"):
                if geo_col not in sim.tax_benefit_system.variables:
                    continue
                holder = sim.get_holder(geo_col)
                is_input_fn = getattr(holder, "_is_input", None)
                has_prior_input = False
                for kp in holder.get_known_periods():
                    if kp.start > target_period.start:
                        continue
                    for vb in visible_branches:
                        if holder._get_array_from_storage(kp, vb) is None:
                            continue
                        if (input_keys is None or (geo_col, vb, kp) in input_keys) and (
                            is_input_fn is None or is_input_fn(kp, vb)
                        ):
                            has_prior_input = True
                        break
                    if has_prior_input:
                        break
                if (
                    geo_col != "region"
                    and not has_prior_input
                    and geo_col not in hh.columns
                ):
                    continue
                eff_raw = sim.calculate(geo_col, year, decode_enums=True)
                eff_series = pd.Series(
                    [
                        (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                        for v in np.asarray(eff_raw).tolist()
                    ],
                    index=hh_ids,
                )
                eff_vals = _lookup_hh_series(eff_series).tolist()
                if geo_col not in hh.columns:
                    if any(
                        u and v and v.upper() != "UNKNOWN"
                        for u, v in zip(unanchored_mask, eff_vals)
                    ):
                        hh = hh.assign(**{geo_col: eff_vals})
                else:
                    existing_vals = hh[geo_col].tolist()
                    merged_vals = []
                    for u, cur, eff in zip(unanchored_mask, existing_vals, eff_vals):
                        cur_s = (
                            (
                                cur.decode("utf-8")
                                if isinstance(cur, bytes)
                                else str(cur)
                            ).strip()
                            if cur is not None and not pd.isna(cur)
                            else ""
                        )
                        if u and (not cur_s or cur_s.upper() == "UNKNOWN") and eff:
                            merged_vals.append(eff)
                        else:
                            merged_vals.append(cur_s)
                    hh = hh.assign(**{geo_col: merged_vals})
    new_dataset.household = hh
    benunits = new_dataset.person.person_benunit_id.unique()
    if len(benunits) > 0:
        bu_ids_arr = full_bu_ids_arr
        p_bu_pos = full_p_bu_pos[p_mask.to_numpy()]
        matched_bu_idx = sorted({int(p) for p in p_bu_pos.tolist() if p >= 0})
        new_dataset.benunit = new_dataset.benunit.iloc[matched_bu_idx]
        if (p_bu_pos >= 0).any():
            canon_bu_vals = bu_ids_arr.tolist()
            cur_p_bu = new_dataset.person.person_benunit_id.to_numpy().tolist()
            remapped = [
                canon_bu_vals[int(p)] if p >= 0 else cur
                for p, cur in zip(p_bu_pos.tolist(), cur_p_bu)
            ]
            if any(
                a != b or type(a) is not type(b) for a, b in zip(remapped, cur_p_bu)
            ):
                new_dataset.person = new_dataset.person.copy()
                new_dataset.person["person_benunit_id"] = pd.Series(
                    remapped,
                    index=new_dataset.person.index,
                    dtype=(
                        new_dataset.benunit.benunit_id.dtype
                        if (p_bu_pos >= 0).all()
                        else object
                    ),
                )
    else:
        new_dataset.benunit = new_dataset.benunit.iloc[0:0]

    out_ds = UKSingleYearDataset(
        person=new_dataset.person,
        household=new_dataset.household,
        benunit=new_dataset.benunit,
        fiscal_year=year,
        energy_price_basis=new_dataset.energy_price_basis,
        isa_income_contract=new_dataset.isa_income_contract,
        savings_income_projection=new_dataset.savings_income_projection,
    )
    from policyengine_uk.data.isa_income import (
        _inherited_isa_for,
        _inherited_non_cash_isa_detail_for,
    )

    orig_year_ds = (
        sim.dataset[year]
        if hasattr(sim, "dataset") and sim.dataset is not None
        else None
    )
    if orig_year_ds is not None:
        orig_pids = (
            orig_year_ds.person["person_id"].to_numpy()
            if "person_id" in orig_year_ds.person.columns
            else None
        )
        new_pids = (
            out_ds.person["person_id"].to_numpy()
            if "person_id" in out_ds.person.columns
            else None
        )
        if orig_pids is not None and new_pids is not None:
            from policyengine_uk.data.isa_income import _align_person_values

            inh_isa = _inherited_isa_for(orig_year_ds)
            if inh_isa is not None:
                out_ds._inherited_isa = np.asarray(
                    _align_person_values(out_ds.person, inh_isa, orig_pids),
                    dtype=float,
                ).copy()
                out_ds._inherited_isa_person_ids = new_pids.copy()
                if getattr(orig_year_ds, "_inherited_isa_source", None) is not None:
                    out_ds._inherited_isa_source = orig_year_ds._inherited_isa_source
            inh_det = _inherited_non_cash_isa_detail_for(orig_year_ds)
            if inh_det is not None:
                out_ds._inherited_non_cash_isa_detail = np.asarray(
                    _align_person_values(out_ds.person, inh_det, orig_pids),
                    dtype=float,
                ).copy()
                out_ds._inherited_non_cash_isa_detail_person_ids = new_pids.copy()
    return out_ds
