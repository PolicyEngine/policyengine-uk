from policyengine_uk.model_api import *
from policyengine_uk.utils.oa_resolver import (
    effective_oa_code,
    latest_stored_enum_names,
    lookup_oas,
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
        n_hh = len(attrs.region)
        fallback = np.full(n_hh, "", dtype=object)
        prior_reg = latest_stored_enum_names(
            simulation.get_holder("region"),
            period,
            branch_name,
            Region,
        )
        if prior_reg is not None:
            for i, v in enumerate(prior_reg.tolist()[:n_hh]):
                if v and v != "UNKNOWN":
                    fallback[i] = v
        # If an unmatched row has no explicit prior region (e.g. moved via
        # country="SCOTLAND", local_authority="GLASGOW_CITY", or brma="LOTHIAN"),
        # derive its region from the latest explicit country / LA / BRMA input.
        missing_idxs = [
            i for i in range(n_hh) if not attrs.matched[i] and not fallback[i]
        ]
        if missing_idxs:
            from policyengine_uk.utils.oa_resolver import (
                _uk_enum_classes,
                resolve_oa_code,
            )

            enum_map = _uk_enum_classes()
            country_to_reg = {
                "SCOTLAND": Region.SCOTLAND.name,
                "WALES": Region.WALES.name,
                "NORTHERN_IRELAND": Region.NORTHERN_IRELAND.name,
                "ENGLAND": Region.LONDON.name,
            }
            for src_var in ("country", "local_authority", "brma"):
                if (
                    not missing_idxs
                    or src_var not in simulation.tax_benefit_system.variables
                ):
                    continue
                prior_src = latest_stored_enum_names(
                    simulation.get_holder(src_var),
                    period,
                    branch_name,
                    enum_map[src_var],
                    include_current=True,
                )
                if prior_src is None:
                    continue
                still_missing = []
                for i in missing_idxs:
                    val = str(prior_src[i]) if i < len(prior_src) else ""
                    if not val or val == "UNKNOWN":
                        still_missing.append(i)
                        continue
                    if src_var == "country":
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
