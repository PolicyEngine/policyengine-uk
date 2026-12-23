import typing

import numpy as np
import pandas as pd

from policyengine_uk.data.dataset_schema import _split_for_export
from policyengine_uk.data.entity_contract import (
    UKDatasetContractError,
    align_years,
    identifier_positions,
    value_kind,
    whole_identifiers,
)
from policyengine_uk.utils.uk_totals import (
    EMPLOYMENT_INCOME_TOTAL,
    employment_income_total,
    uk_total_columns,
    uk_totals,
)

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

    Raises
    ------
    UKDatasetContractError
        If the simulation's dataset breaks the identity contract
        (policyengine_uk.data.entity_contract), or household_id is not a
        whole number naming a household of the year.
    ValueError
        If the dataset needs UK totals calculated and a household weight
        is negative or non-finite.
    """
    dataset: UKSingleYearDataset = align_years(sim.dataset)[year]
    # A caller may take household_id from licensed microdata, so neither
    # refusal quotes it.
    try:
        wanted = whole_identifiers("household_id", [household_id], year)
    except UKDatasetContractError as error:
        raise UKDatasetContractError(
            f"filter_dataset takes a household_id for {year} that is a whole "
            f"number, not {value_kind(household_id)}."
        ) from error
    households = whole_identifiers(
        "household_id", dataset.household["household_id"], year
    )
    if identifier_positions(households, wanted)[0] < 0:
        raise UKDatasetContractError(
            f"The household_id given to filter_dataset names no household in {year}."
        )
    new_dataset = dataset.copy()
    missing = [name for name in uk_total_columns() if name not in new_dataset.household]
    if missing:
        totals = uk_totals(new_dataset.household)
        new_dataset.household = new_dataset.household.assign(
            **{name: totals[name] for name in missing}
        )
    if EMPLOYMENT_INCOME_TOTAL not in new_dataset.household:
        new_dataset.household = new_dataset.household.assign(
            **{
                EMPLOYMENT_INCOME_TOTAL: employment_income_total(
                    new_dataset.person, new_dataset.household
                )
            }
        )
    columns = None
    if hasattr(sim, "populations"):
        sim, columns, _ = _split_for_export(sim, year)
    person = new_dataset._person_for_export(columns)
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
    new_dataset.household = new_dataset.household[
        new_dataset.household.household_id == household_id
    ]
    benunits = new_dataset.person.person_benunit_id.unique()
    new_dataset.benunit = new_dataset.benunit[
        new_dataset.benunit.benunit_id.isin(benunits)
    ]

    return UKSingleYearDataset(
        person=new_dataset.person,
        household=new_dataset.household,
        benunit=new_dataset.benunit,
        # Firms are not members of households, so filtering to one household
        # does not select among them: the firm table passes through whole.
        firm=new_dataset.firm,
        fiscal_year=year,
        energy_price_basis=new_dataset.energy_price_basis,
        isa_income_contract=new_dataset.isa_income_contract,
        savings_income_projection=new_dataset.savings_income_projection,
    )
