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
    for variable in ("months_since_last_birthday", "attends_private_school"):
        if variable not in person.columns:
            values = pd.Series(
                np.asarray(sim.calculate(variable, year)),
                index=np.asarray(sim.calculate("person_id", year)),
            )
            person = person.assign(**{variable: values.loc[person.person_id].values})
    new_dataset.person = person[person.person_household_id == household_id]
    hh = new_dataset.household[
        new_dataset.household.household_id == household_id
    ].copy()
    if "oa_code" in sim.tax_benefit_system.variables and len(hh) > 0:
        from policyengine_core import periods as pe_periods
        from policyengine_uk.utils.oa_resolver import effective_oa_code, lookup_oas

        hh_ids = np.asarray(sim.calculate("household_id", year))
        eff_oas = effective_oa_code(sim.household, pe_periods.period(year))
        oa_series = pd.Series(
            [
                (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                for v in np.asarray(eff_oas).tolist()
            ],
            index=hh_ids,
        )
        carried_oas = oa_series.loc[hh.household_id].values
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
            carried_brmas = brma_series.loc[hh.household_id].values.tolist()
            primary_brmas = lookup_oas(
                np.array(hh["oa_code"].tolist(), dtype=str)
            ).brma.tolist()
            if "brma" in hh.columns or any(
                cb and pb and cb != pb for cb, pb in zip(carried_brmas, primary_brmas)
            ):
                hh = hh.assign(brma=carried_brmas)
    new_dataset.household = hh
    benunits = new_dataset.person.person_benunit_id.unique()
    new_dataset.benunit = new_dataset.benunit[
        new_dataset.benunit.benunit_id.isin(benunits)
    ]

    return UKSingleYearDataset(
        person=new_dataset.person,
        household=new_dataset.household,
        benunit=new_dataset.benunit,
        fiscal_year=year,
        energy_price_basis=new_dataset.energy_price_basis,
        isa_income_contract=new_dataset.isa_income_contract,
        savings_income_projection=new_dataset.savings_income_projection,
    )
