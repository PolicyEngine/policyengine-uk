from policyengine_core.parameters import (
    ParameterNode,
    Parameter,
    get_parameter,
)


UNROUNDED_INDICES = (
    "gov.economic_assumptions.yoy_growth.obr.per_capita.savings",
    "gov.economic_assumptions.yoy_growth.earnings_uprating",
    "gov.economic_assumptions.yoy_growth.triple_lock",
)

# The year and level some indices are counted from, forwards and backwards. An
# index with no entry is 1 in its start year. Later levels are rounded,
# so counting from another level shifts the ratios between them a little, and a
# limit that moves by pence can move a person across it. These are the levels
# the indices had before CPI and RPI growth to 2021 was corrected (#3244). A
# correction to growth up to the base year leaves them, and every later level,
# as they were.
INDEX_BASES = {
    "gov.economic_assumptions.yoy_growth.obr.consumer_price_index": (2021, 1.29848),
    "gov.economic_assumptions.yoy_growth.obr.rpi": (2021, 1.30407),
    # UK spending combines CPI with population growth from 2021.
    "gov.economic_assumptions.yoy_growth.uk_totals.consumer_price_index": (
        2021,
        1.30316,
    ),
    # These two read the previous year's CPI or RPI growth.
    "gov.economic_assumptions.yoy_growth.obr.lagged_cpi": (2022, 1.29848),
    "gov.economic_assumptions.yoy_growth.obr.private_pension_index": (2022, 1.07632),
}


def last_year(parameter: Parameter) -> int:
    """The first year whose 1 January reads the parameter's final value."""
    final_instant = max(value.instant_str for value in parameter.values_list)
    year = int(final_instant[:4])
    return year if final_instant.endswith("-01-01") else year + 1


def growth_horizon(yoy_growth: ParameterNode) -> int:
    """The last year any growth series covers, where the indices end.

    The indices read each series on 1 January, so a value dated later in a
    year first reaches them the year after. Pass the series as the builder
    sees them: fiscal conversion moves a value dated before May to that year's
    January, so a converted series can report a year less.
    """
    return max(
        (
            last_year(parameter)
            for parameter in yoy_growth.get_descendants()
            if isinstance(parameter, Parameter)
        ),
        default=0,
    )


def index_start_year(parameter: Parameter) -> int:
    """The index starts one year before its first growth step.

    By default the first growth year is the index base, so its growth is not in
    the index. A series can set `index_base_year` to an earlier year to anchor
    the start there instead, so the first growth step is included. The start
    level is 1 unless INDEX_BASES sets a later level. A reform can state growth in
    or before that year (an undated change starts in 2000); the index then
    starts in the reform's first year, as it does for a series without the
    setting.
    """
    first_growth_year = int(parameter.values_list[-1].instant_str[:4])
    base_year = (parameter.metadata or {}).get("index_base_year")
    return first_growth_year if base_year is None else min(first_growth_year, base_year)


def add_savings_growth(yoy_growth: ParameterNode) -> None:
    # Copy the reformed rates, before compounding. Rounding the levels can
    # move savings across a capital limit. Other GDP-linked inputs retain
    # their existing levels, including reported benefit-unit capital.
    per_capita = getattr(getattr(yoy_growth, "obr", None), "per_capita", None)
    if not hasattr(per_capita, "gdp"):
        return
    gdp = per_capita.gdp
    per_capita.add_child(
        "savings",
        Parameter(
            name=f"{per_capita.name}.savings",
            data={
                "description": "GDP growth per person used to project savings balances.",
                "metadata": {**gdp.metadata, "label": "Savings balance growth"},
                "values": {v.instant_str: v.value for v in gdp.values_list},
            },
        ),
    )


def create_economic_assumption_indices(
    parameters: ParameterNode,
) -> ParameterNode:
    econ_assumptions: ParameterNode = parameters.gov.economic_assumptions
    yoy_growth: ParameterNode = econ_assumptions.yoy_growth
    add_savings_growth(yoy_growth)
    horizon = growth_horizon(yoy_growth)
    # Index levels dated 1 January, one per calendar year, so a bare-year
    # reform key names the calendar year (policyengine_uk.utils.dated_reforms).
    indices = ParameterNode(
        name="gov.economic_assumptions.indices",
        data={"metadata": {"calendar_year_series": True}},
    )
    econ_assumptions.add_child(
        "indices",
        indices,
    )

    for descendant in yoy_growth.get_descendants():
        parent_node = parameters.get_child(
            descendant.parent.name.replace("yoy_growth", "indices")
        )
        full_name = descendant.name
        child_name = full_name.split(".")[-1]
        if isinstance(descendant, ParameterNode):
            # A group without a label is shown by its name, as "Obr".
            label = descendant.metadata.get("label")
            mirror_node = ParameterNode(
                name=descendant.name.replace("yoy_growth", "indices"),
                data={"metadata": {"label": label}} if label else {},
            )
            parent_node.add_child(
                child_name,
                mirror_node,
            )
        else:
            start_year = index_start_year(descendant)
            base_year, base_level = INDEX_BASES.get(full_name, (start_year, 1.0))
            if not start_year <= base_year <= horizon:
                base_year, base_level = start_year, 1.0
            values = {base_year: base_level}

            # Not rounded: under a reform with fast growth these are small.
            for year in range(base_year, start_year, -1):
                values[year - 1] = values[year] / (1 + descendant(year))

            for year in range(base_year + 1, horizon + 1):
                yoy_growth = descendant(year)
                indices_value = values[year - 1] * (1 + yoy_growth)
                # Rounding an earnings index down can put the projected
                # guarantee below its statutory annual earnings floor.
                # Rounding the triple lock index would add up to about 3e-6
                # to its yearly growth, enough to tip a State Pension rate
                # to the other 5p (create_rate_projection).
                if full_name not in UNROUNDED_INDICES:
                    indices_value = round(indices_value, 5)
                values[year] = indices_value

            mirror_parameter = Parameter(
                name=descendant.name.replace("yoy_growth", "indices"),
                data={
                    "values": {
                        f"{year}-01-01": values[year] for year in sorted(values)
                    },
                },
            )

            parent_node.add_child(
                child_name,
                mirror_parameter,
            )

    return parameters
