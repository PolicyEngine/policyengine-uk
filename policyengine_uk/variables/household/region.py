from policyengine_uk.model_api import *
from policyengine_uk.utils.oa_resolver import (
    _uk_enum_classes,
    effective_oa_code,
    enum_array_to_names,
    lookup_oas,
    resolve_oa_code,
)
from policyengine_uk.variables.household.demographic.geography import Region


class region(Variable):
    value_type = Enum
    possible_values = Region
    default_value = Region.LONDON
    entity = Household
    label = "region"
    documentation = "Area of the UK"
    definition_period = YEAR

    def formula(household, period, parameters):
        oa = effective_oa_code(household, period)
        attrs = lookup_oas(oa)
        if attrs.matched.all():
            return Region.encode(attrs.region)
        simulation = household.simulation
        branch_name = simulation.branch_name
        visible_branches = (
            simulation._get_visible_branch_names()
            if hasattr(simulation, "_get_visible_branch_names")
            else (branch_name,)
        )
        input_keys = getattr(simulation, "_user_input_keys", None)
        n_hh = len(attrs.region)
        fallback = np.full(n_hh, "", dtype=object)
        missing_idxs = [i for i in range(n_hh) if not attrs.matched[i]]
        if missing_idxs:
            enum_map = _uk_enum_classes()
            country_to_reg = {
                "SCOTLAND": Region.SCOTLAND.name,
                "WALES": Region.WALES.name,
                "NORTHERN_IRELAND": Region.NORTHERN_IRELAND.name,
                "ENGLAND": Region.LONDON.name,
            }
            src_vars = [
                v
                for v in ("local_authority", "brma", "region", "country")
                if v in simulation.tax_benefit_system.variables
            ]
            holders = {v: simulation.get_holder(v) for v in src_vars}
            candidate_periods = sorted(
                {
                    kp
                    for v, h in holders.items()
                    for kp in h.get_known_periods()
                    if (
                        kp.start < period.start
                        if v == "region"
                        else kp.start <= period.start
                    )
                },
                key=lambda kp: kp.start,
                reverse=True,
            )
            for kp in candidate_periods:
                if not missing_idxs:
                    break
                for src_var in src_vars:
                    if not missing_idxs:
                        break
                    if src_var == "region" and kp.start >= period.start:
                        continue
                    holder = holders[src_var]
                    is_inp = getattr(holder, "_is_input", None)
                    arr_kp = None
                    for vb in visible_branches:
                        arr = holder._get_array_from_storage(kp, vb)
                        if arr is None:
                            continue
                        if (input_keys is None or (src_var, vb, kp) in input_keys) and (
                            is_inp is None or is_inp(kp, vb)
                        ):
                            arr_kp = arr
                        break
                    if arr_kp is None:
                        continue
                    names_kp = enum_array_to_names(arr_kp, enum_map[src_var]).tolist()
                    still_missing = []
                    for i in missing_idxs:
                        val = names_kp[i] if i < len(names_kp) else ""
                        if not val or val == "UNKNOWN":
                            still_missing.append(i)
                            continue
                        if src_var == "region":
                            mapped = val
                        elif src_var == "country":
                            mapped = country_to_reg.get(val, "")
                        else:
                            try:
                                mapped = str(
                                    resolve_oa_code({src_var: val}).attributes.get(
                                        "region", ""
                                    )
                                    or ""
                                )
                            except ValueError:
                                mapped = ""
                        if mapped and mapped != "UNKNOWN":
                            fallback[i] = mapped
                        else:
                            still_missing.append(i)
                    missing_idxs = still_missing
        fallback = np.where(fallback != "", fallback, Region.LONDON.name)
        resolved = np.where(attrs.matched, attrs.region, fallback)
        return Region.encode(resolved)
