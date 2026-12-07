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
        # preserving a prior explicit secondary BRMA on split-BRMA OAs (e.g.
        # NI Data Zones straddling two BRMAs) when the household's OA is unchanged.
        oa = effective_oa_code(household, period)
        attrs = lookup_oas(oa)
        if attrs.matched.all():
            brma_out = np.asarray(attrs.brma, dtype=object).copy()
            branch_name = household.simulation.branch_name
            brma_holder = household.get_holder("brma")
            prior_periods = sorted(
                (p for p in brma_holder.get_known_periods() if p.start < period.start),
                key=lambda p: p.start,
                reverse=True,
            )
            for prev_p in prior_periods:
                prev_vals = brma_holder.get_array(prev_p, branch_name)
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
                    for i, (cur_o, old_o, prev_b) in enumerate(
                        zip(oa.tolist(), prev_oa.tolist(), prev_names.tolist())
                    ):
                        if (
                            cur_o == old_o
                            and prev_b in oa_to_extra.get(str(cur_o), ())
                            and all(m[i] == cur_o for m in mid_oas)
                        ):
                            brma_out[i] = prev_b
                break
            return BRMAName.encode(brma_out.astype(str))

        # Legacy dataset / unanchored fallback: read stored region & prior BRMA.
        branch_name = household.simulation.branch_name
        region_holder = household.get_holder("region")
        brma_holder = household.get_holder("brma")

        def latest_readable(holder, condition):
            known_periods = sorted(
                (
                    known_period
                    for known_period in holder.get_known_periods()
                    if condition(known_period)
                ),
                key=lambda known_period: known_period.start,
                reverse=True,
            )
            for known_period in known_periods:
                values = holder.get_array(known_period, branch_name)
                if values is not None:
                    return known_period, values
            return None, None

        def region_in(year):
            _, values = latest_readable(
                region_holder, lambda known: known.start <= year.start
            )
            return region_holder.default_array() if values is None else values

        region = region_in(period)
        region_default = select(
            [region == region_value for region_value in REGION_DEFAULT_BRMA],
            list(REGION_DEFAULT_BRMA.values()),
            default=BRMAName.MAIDSTONE,
        )
        latest, latest_brma = latest_readable(
            brma_holder, lambda known: known.start < period.start
        )
        if latest is None:
            legacy = region_default
        else:
            start_region = np.asarray(region_in(latest))
            moved = np.zeros(household.count, dtype=bool)
            for known_period in region_holder.get_known_periods():
                if latest.start < known_period.start <= period.start:
                    values = region_holder.get_array(known_period, branch_name)
                    if values is not None:
                        moved |= np.asarray(values) != start_region
            if not moved.any():
                legacy = latest_brma
            else:
                legacy = where(moved, region_default, latest_brma.decode())
        if not attrs.matched.any():
            return legacy
        from policyengine_uk.utils.oa_resolver import enum_array_to_names

        legacy_str = enum_array_to_names(legacy, BRMAName)
        return BRMAName.encode(np.where(attrs.matched, attrs.brma, legacy_str))
