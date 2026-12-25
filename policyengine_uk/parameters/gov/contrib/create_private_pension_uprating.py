from policyengine_core.parameters import (
    ParameterNode,
    Parameter,
)

# From the first year the model covers. Processing fills the years before a
# series starts with its first value, so in a series that started later, each of
# them would rise by one later year's RPI.
YEARS = list(range(2015, 2035))


def add_private_pension_uprating_factor(
    parameters: ParameterNode,
) -> ParameterNode:
    values = {}
    rpi = parameters.gov.economic_assumptions.yoy_growth.obr.rpi
    for year in YEARS:
        values[f"{year}-01-01"] = min(rpi(year - 1), 0.05)
    new_parameter = Parameter(
        "gov.economic_assumptions.yoy_growth.obr.private_pension_index",
        data={
            "values": values,
            # Anchor the index at 1 on 1 January 2019 so it includes the
            # 2020 growth, the first listed (#2692).
            "metadata": {"index_base_year": YEARS[0] - 1},
        },
    )

    parameters.gov.economic_assumptions.yoy_growth.obr.add_child(
        "private_pension_index", new_parameter
    )
    return parameters
