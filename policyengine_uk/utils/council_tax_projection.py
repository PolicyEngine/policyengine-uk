import numpy as np


def band_d_base_years(household, period, parameters):
    """Latest published year per home, leaving historical gaps unprojected."""
    year = period.start.year
    if year <= 2026:
        # All authorities with charges have published amounts through 2026.
        return np.full(household.count, year)
    authorities = household("local_authority", period).decode_to_str()
    names, index = np.unique(authorities, return_inverse=True)
    amounts = parameters.gov.local_authorities.council_tax.band_d.amounts
    years = []
    for name in names:
        # Histories run newest first. Ignore future publications and the
        # synthetic start date used to extend the first value backwards.
        history = amounts.children.get(name)
        base = year
        if history is not None:
            for entry in history.values_list:
                if "2026-01-01" <= entry.instant_str <= f"{year}-01-01":
                    base = int(entry.instant_str[:4])
                    break
        years.append(base)
    return np.asarray(years, dtype=int)[index.reshape(-1)]
