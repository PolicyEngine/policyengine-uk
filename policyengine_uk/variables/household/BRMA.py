from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.locations import BRMAName
from policyengine_uk.variables.household.demographic.geography import Region

# The BRMA a household is placed in when none is input: the BRMA with the
# most private-rented households in the region, from the 2021 (England, Wales,
# Northern Ireland) and 2022 (Scotland) censuses mapped to BRMAs
# (parameters/gov/dwp/LHA/brma_private_rented_households.csv.gz).
# Microsimulation datasets set brma for every household and do not use this
# table. test_brma_region_default.py checks it against the CSV.
REGION_DEFAULT_BRMA = {
    Region.NORTH_EAST: BRMAName.TYNESIDE,
    Region.NORTH_WEST: BRMAName.CENTRAL_GREATER_MANCHESTER,
    Region.YORKSHIRE: BRMAName.LEEDS,
    Region.EAST_MIDLANDS: BRMAName.LEICESTER,
    Region.WEST_MIDLANDS: BRMAName.BIRMINGHAM,
    Region.EAST_OF_ENGLAND: BRMAName.CENTRAL_NORFOLK_NORWICH,
    Region.LONDON: BRMAName.INNER_SOUTH_EAST_LONDON,
    Region.SOUTH_EAST: BRMAName.SOUTHAMPTON,
    Region.SOUTH_WEST: BRMAName.BRISTOL,
    Region.WALES: BRMAName.CARDIFF,
    Region.SCOTLAND: BRMAName.LOTHIAN,
    Region.NORTHERN_IRELAND: BRMAName.BELFAST,
}


class brma(Variable):
    value_type = Enum
    possible_values = BRMAName
    default_value = BRMAName.MAIDSTONE
    entity = Household
    label = "Broad Rental Market Area"
    documentation = (
        "The Broad Rental Market Area whose Local Housing Allowance rates "
        "apply to the household. If it is not provided, the latest BRMA from "
        "an earlier year applies unless the household has changed region "
        "since; otherwise the household is placed in its region's BRMA with "
        "the most private-rented households (Maidstone if the region is "
        "unknown)."
    )
    definition_period = YEAR

    def formula(household, period, parameters):
        from policyengine_uk.utils.oa_resolver import effective_oa_code, lookup_oas

        # When anchored to a Census Output Area, derive BRMA deterministically,
        # preserving a prior explicit secondary BRMA INPUT on split-BRMA OAs (e.g.
        # NI Data Zones straddling two BRMAs) when the household's OA is unchanged.
        oa = effective_oa_code(household, period)
        attrs = lookup_oas(oa)
        branch_name = household.simulation.branch_name
        brma_holder = household.get_holder("brma")
        anchored_brma = np.asarray(attrs.brma, dtype=object).copy()
        if attrs.matched.any():
            input_keys = getattr(household.simulation, "_user_input_keys", None)
            is_input_fn = getattr(brma_holder, "_is_input", None)
            visible_branches = household.simulation._get_visible_branch_names()
            prior_periods = sorted(
                (p for p in brma_holder.get_known_periods() if p.start < period.start),
                key=lambda p: p.start,
                reverse=True,
            )
            for prev_p in prior_periods:
                prev_vals = None
                for vb in visible_branches:
                    arr = brma_holder._get_array_from_storage(prev_p, vb)
                    if arr is None:
                        continue
                    is_stored_input = (
                        input_keys is None or ("brma", vb, prev_p) in input_keys
                    ) and (is_input_fn is None or is_input_fn(prev_p, vb))
                    if is_stored_input:
                        prev_vals = arr
                    break
                if prev_vals is None:
                    continue
                from microcosm.geo.countries.uk import _uk_split_brma_maps
                from policyengine_uk.utils.oa_resolver import enum_array_to_names

                oa_to_extra, _ = _uk_split_brma_maps(None)
                if oa_to_extra:
                    prev_oa = effective_oa_code(household, prev_p)
                    prev_names = enum_array_to_names(prev_vals, BRMAName)
                    oa_holder = household.get_holder("oa_code")
                    mid_oas = [
                        effective_oa_code(household, mp).tolist()
                        for mp in oa_holder.get_known_periods()
                        if prev_p.start < mp.start < period.start
                    ]
                    for i, (is_m, cur_o, old_o, prev_b) in enumerate(
                        zip(
                            attrs.matched.tolist(),
                            oa.tolist(),
                            prev_oa.tolist(),
                            prev_names.tolist(),
                        )
                    ):
                        if not is_m:
                            continue
                        cur_norm = str(cur_o).strip().upper()
                        old_norm = str(old_o).strip().upper()
                        if (
                            cur_norm == old_norm
                            and prev_b in oa_to_extra.get(cur_norm, ())
                            and all(
                                str(m[i]).strip().upper() == cur_norm for m in mid_oas
                            )
                        ):
                            anchored_brma[i] = prev_b
                break
        if attrs.matched.all():
            return BRMAName.encode(anchored_brma.astype(str))

        # Legacy dataset / unanchored fallback: derive effective region via
        # formula (cache-order independent) and inspect only explicit BRMA inputs.
        region = household("region", period)
        region_default = select(
            [region == region_value for region_value in REGION_DEFAULT_BRMA],
            list(REGION_DEFAULT_BRMA.values()),
            default=BRMAName.MAIDSTONE,
        )
        input_keys_leg = getattr(household.simulation, "_user_input_keys", None)
        brma_is_input = getattr(brma_holder, "_is_input", None)
        vis_branches = household.simulation._get_visible_branch_names()
        latest = None
        latest_brma = None
        for known_period in sorted(
            (kp for kp in brma_holder.get_known_periods() if kp.start < period.start),
            key=lambda kp: kp.start,
            reverse=True,
        ):
            for vb in vis_branches:
                arr = brma_holder._get_array_from_storage(known_period, vb)
                if arr is None:
                    continue
                if (
                    input_keys_leg is None
                    or ("brma", vb, known_period) in input_keys_leg
                ) and (brma_is_input is None or brma_is_input(known_period, vb)):
                    latest = known_period
                    latest_brma = arr
                break
            if latest is not None:
                break
        if latest is None:
            legacy = region_default
        else:
            start_region = np.asarray(household("region", latest))
            cur_region_arr = np.asarray(region)
            moved = cur_region_arr != start_region
            region_holder = household.get_holder("region")
            reg_is_input = getattr(region_holder, "_is_input", None)
            for known_period in region_holder.get_known_periods():
                if latest.start < known_period.start <= period.start:
                    for vb in vis_branches:
                        arr = region_holder._get_array_from_storage(known_period, vb)
                        if arr is None:
                            continue
                        if (
                            input_keys_leg is None
                            or ("region", vb, known_period) in input_keys_leg
                        ) and (reg_is_input is None or reg_is_input(known_period, vb)):
                            moved |= np.asarray(arr) != start_region
                        break
            if not moved.any():
                legacy = latest_brma
            else:
                legacy = where(moved, region_default, latest_brma.decode())
        if not attrs.matched.any():
            return legacy
        from policyengine_uk.utils.oa_resolver import enum_array_to_names

        legacy_str = enum_array_to_names(legacy, BRMAName)
        return BRMAName.encode(
            np.where(attrs.matched, anchored_brma.astype(str), legacy_str)
        )
