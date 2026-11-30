import pandas as pd
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from policyengine_uk.simulation import Microsimulation


def compare_simulations(
    simulations: list["Microsimulation"],
    names: list[str],
    year: int,
    variables: list[str],
):
    scenarios = [
        (name, sim.calculate_dataframe(variables, year))
        for sim, name in zip(simulations, names)
    ]
    columns = [
        data[variable].rename(f"{variable}_{name}")
        for variable in variables
        for name, data in scenarios
    ]
    if not variables:
        columns = [data for _, data in scenarios]
    return pd.concat(columns, axis=1).reset_index(drop=True)
