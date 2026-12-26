from policyengine_core.parameters import (
    ParameterNode,
    Parameter,
)

from policyengine_uk.parameters.gov.economic_assumptions.lagged_series import (
    lag_source_years,
)

FIRST_YEAR = 2020


def add_private_pension_uprating_factor(
    parameters: ParameterNode,
) -> ParameterNode:
    values = {}
    rpi = parameters.gov.economic_assumptions.yoy_growth.obr.rpi
    for year in lag_source_years(rpi, FIRST_YEAR):
        values[f"{year}-01-01"] = min(rpi(year - 1), 0.05)
    new_parameter = Parameter(
        "gov.economic_assumptions.yoy_growth.obr.private_pension_index",
        data={
            "values": values,
            # Anchor the index at 1 on 1 January 2019 so it includes the
            # 2020 growth, the first listed (#2692).
            "metadata": {"index_base_year": FIRST_YEAR - 1},
        },
    )

    parameters.gov.economic_assumptions.yoy_growth.obr.add_child(
        "private_pension_index", new_parameter
    )
    return parameters
