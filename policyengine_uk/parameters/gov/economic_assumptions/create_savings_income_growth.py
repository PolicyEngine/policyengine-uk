"""One growth series for the path dataset projection grows savings income by.

Under the ``obr_savings_income_2022_2025`` rule
(policyengine_uk/data/savings_income_projection.py), dataset projection grows
savings income by the OBR's savings income forecast per person from 2022-23 to
2025-26 and by GDP per head in other years. The savings inputs declare one
index, which policyengine-core uses to carry an amount entered for one year
into a later one (#1862). This series joins the two sources, so its index
grows an entered amount as the projection grows a stored one. It is generated
before the index pass, so it gets its index like any other.

GDP per head's index starts in 2020, so this one does too. Dataset projection
also grows data for earlier years, by the first listed rate; an index doesn't
move before it starts, as for every other input that follows GDP per head.

Dataset projection reads the two sources and not this series (``growth_rate``
in policyengine_uk/data/economic_assumptions.py), because a dataset can also
declare GDP per head in every year. To change savings income growth, change a
source: this series and the projection both follow it.
"""

from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_uk.data.savings_income_projection import (
    OBR_SAVINGS_INCOME_2022_2025,
    SAVINGS_INCOME_SERIES_YEARS,
)
from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    index_start_year,
    last_year,
)

NAME = "savings_income_then_gdp"


def add_savings_income_growth(parameters: ParameterNode) -> ParameterNode:
    per_capita = parameters.gov.economic_assumptions.yoy_growth.obr.per_capita
    gdp = per_capita.gdp
    savings_income = per_capita.savings_income
    first, last = SAVINGS_INCOME_SERIES_YEARS[OBR_SAVINGS_INCOME_2022_2025]
    base = index_start_year(gdp)
    per_capita.add_child(
        NAME,
        Parameter(
            f"{per_capita.name}.{NAME}",
            data={
                "description": (
                    "Per capita savings income year-on-year growth from "
                    f"{first} to {last}, and per capita GDP growth in other "
                    "years."
                ),
                "values": {
                    f"{year}-01-01": (savings_income if first <= year <= last else gdp)(
                        year
                    )
                    for year in range(base + 1, max(last_year(gdp), last + 1) + 1)
                },
                "metadata": {
                    # Anchor the index at 1 on 1 January of the year before
                    # the first growth, so it includes that growth (#2692).
                    "index_base_year": base,
                    "unit": "/1",
                    "label": "Per capita savings income, then GDP, growth",
                },
            },
        ),
    )
    return parameters
