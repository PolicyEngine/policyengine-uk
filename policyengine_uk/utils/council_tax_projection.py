import numpy as np

from policyengine_uk.utils.dated_reforms import legacy_override_bounds


def band_d_amounts_and_base_years(household, period, parameters):
    """Annual charge and the year from which to compound it for each home."""
    from policyengine_uk.tax_benefit_system import projected_timelines

    # One traced lookup per authority. Northern Ireland and abolished
    # districts have no charge.
    authorities = household("local_authority", period).decode_to_str()
    names, index = np.unique(authorities, return_inverse=True)
    index = index.reshape(-1)
    amounts = parameters(period).gov.local_authorities.council_tax.band_d.amounts
    children = amounts._children
    charges = np.array([children.get(name, 0) for name in names], dtype=float)
    year = period.start.year
    if year <= 2026:
        # All authorities with charges have published amounts through 2026.
        return charges[index], np.full(household.count, year)
    # Dated reforms use the fiscal snapshot. Single-day overrides edit
    # the annualised value read on 1 January. A freeze can equal the
    # published amount, so comparing values alone would miss it.
    system = household.simulation.tax_benefit_system
    day = f"{year}-04-30"
    stated = {
        a.path for a in system.dated_assignments if str(a.start) <= day <= str(a.stop)
    }
    prefix = parameters.gov.local_authorities.council_tax.band_d.amounts.name + "."
    for override in system.legacy_overrides:
        if override.path.startswith(prefix):
            start, stop = legacy_override_bounds(override, parameters)
            if start <= period.start <= stop:
                stated.add(override.path)

    # Only unreformed publications can restart growth. The converted
    # tree also contains annual copies and restorations after a reform.
    published = projected_timelines()
    years = []
    for name, charge in zip(names, charges):
        path = prefix + name
        base = year
        for entry in published.get(path, ()):
            if entry.instant_str <= day:
                if path not in stated and charge == entry.value:
                    base = int(entry.instant_str[:4]) + (
                        entry.instant_str[5:] > "04-30"
                    )
                break
        years.append(base)
    return charges[index], np.asarray(years, dtype=int)[index]
