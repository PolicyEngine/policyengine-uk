"""Growth of the UK totals a dataset can carry (policyengine-uk#2896).

A UK total sums a household column over all UK households at their weights.
Household weights grow with population, so the total grows with the column's
own growth and with population: (1 + column growth) x (1 + population growth)
- 1. The totals of corporate and private pension wealth, which grow with
per-capita GDP, therefore grow with nominal GDP; those of spending, which grows
with CPI, with CPI and population; and that of employment income, which grows with
average earnings, with average earnings and population. Each series is generated before the index
pass, so it gets its index like any other.

The column and the weights are carried between years by their own indices,
which can start in different years: CPI's in 2009, population's in 2020. An
index doesn't move up to the year it starts in, so a series adds no growth here
in those years either. The combined index starts with the earlier of the two.
Then the total grows as the column and the weights do, from any year and under
any reform of their growth rates. A reform that sets the level of one of the
two indices itself does not reach the combined index.

Dataset projection grows the column and the weights by their growth rates in
every year, also before their indices start, so it works out a total's growth
from the same two rates and not from these series (uk_total_growth_rate in
policyengine_uk/data/economic_assumptions.py). In data without household weights
each household counts as one in every year, so there a total takes the column's
growth alone, in dataset projection and after it (_uk_total_without_weights in
policyengine_uk/simulation.py).
"""

from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    index_start_year,
    last_year,
)

# Each generated series: the per-household growth it combines with population
# growth, and its label.
UK_TOTAL_GROWTH = {
    "per_capita_gdp": ("obr.per_capita.gdp", "UK total growth with per-capita GDP"),
    "consumer_price_index": ("obr.consumer_price_index", "UK total growth with CPI"),
    "average_earnings": (
        "obr.average_earnings",
        "UK total growth with average earnings",
    ),
}


def _index_growth(parameter: Parameter, year: int) -> float:
    """How much the series' own index grows into the year."""
    return parameter(year) if year > index_start_year(parameter) else 0


def add_uk_total_growth(parameters: ParameterNode) -> ParameterNode:
    yoy_growth = parameters.gov.economic_assumptions.yoy_growth
    population = yoy_growth.ons.population
    node = ParameterNode(
        name="gov.economic_assumptions.yoy_growth.uk_totals",
        data={"metadata": {"label": "UK totals"}},
    )
    for name, (path, label) in UK_TOTAL_GROWTH.items():
        per_household = yoy_growth.get_child(path)
        # A series that ends early holds its last rate, as the index pass reads
        # it.
        base = min(index_start_year(per_household), index_start_year(population))
        last = max(last_year(per_household), last_year(population))
        values = {
            f"{year}-01-01": (1 + _index_growth(per_household, year))
            * (1 + _index_growth(population, year))
            - 1
            for year in range(base + 1, last + 1)
        }
        node.add_child(
            name,
            Parameter(
                f"gov.economic_assumptions.yoy_growth.uk_totals.{name}",
                data={
                    "description": (
                        "Year-on-year growth of a UK total of a household "
                        f"column that grows with {path}: that growth and "
                        "population growth combined."
                    ),
                    "values": values,
                    "metadata": {
                        # Start the index on 1 January of the year
                        # before the first growth, so it includes that growth
                        # (#2692).
                        "index_base_year": base,
                        "unit": "/1",
                        "label": label,
                    },
                },
            ),
        )
    yoy_growth.add_child("uk_totals", node)
    return parameters
