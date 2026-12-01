"""Build the uprating index for the Universal Credit standard allowance.

Universal Credit Act 2025 s. 1 sets minimum standard allowance amounts for
tax years 2026-27 to 2029-30 in three steps:

1. Take the 2025-26 amounts for 2026-27, and the previous year's Step 2
   amounts for each later year.
2. Increase them by the relevant CPI percentage, never below 0% (s. 1(3)).
3. Increase the result by the relevant uplift percentage for the year: 2.3%,
   3.1%, 4.0% and 4.8% (s. 1(4)).

Each uplift is measured against the CPI-only path from 2025-26, not compounded
on the previous uplift, because Step 1 takes the previous year's amount before
its Step 3. From one year to the next the allowance therefore grows by CPI
times (1 + this year's uplift) / (1 + last year's uplift).

The 2026-27 rates use the statutory amounts. The baseline uses DWP's proposed
2027-28 amounts and projects subsequent years from them. If a reform changes
the 2027-28 uplift or switches rebalancing off that year, the model projects
from the 2026-27 amount instead. A reform that sets an amount applies its own
value. After 2029-30 the uplift stays at 4.8%, so CPI determines the growth.

The model measures September CPI growth using gov.benefit_uprating_cpi. The
index samples 30 April for each year and floors annual CPI growth at zero
throughout the Act's four-year schedule. Projections retain any margin in the
starting amounts above the statutory minimum.

This runs once per tree in the shared parameter generation pipeline before
uprating. Dated changes through ``Scenario(parameter_changes=...)`` or a
``reform=`` dict rebuild that pipeline, as does resetting and reprocessing
parameters, so they reach the allowance.
"""

from policyengine_core.parameters import Parameter, ParameterNode, get_parameter

INDEX_NAME = "gov.economic_assumptions.indices.uc_standard_allowance"
# Universal Credit Act 2025 s. 1(1): tax years 2026-27 to 2029-30.
FIRST_ACT_YEAR = 2026
LAST_ACT_YEAR = 2029
# Statutory minimum uplift percentages under section 1(4).
STATUTORY_UPLIFT = {2026: 0.023, 2027: 0.031, 2028: 0.040, 2029: 0.048}


def tax_year_instant(year: int) -> str:
    """Date at which policy parameters are read for the tax year from April
    ``year``: 30 April, the date fiscal-year conversion samples."""
    return f"{year}-04-30"


def uplift_in_force(rebalancing: ParameterNode, year: int) -> float:
    instant = tax_year_instant(year)
    if not rebalancing.active(instant):
        return 0.0
    uplift = rebalancing.standard_allowance_uplift(instant)
    # Nil before the uplift parameter starts (2025-26).
    return 0.0 if uplift is None else uplift


def benefit_index_values(parameters: ParameterNode) -> dict:
    """``gov.benefit_uprating_cpi`` for each year of its uprating index, as
    uprating will extend it: its own values up to its latest one, then that
    value moved with its uprating index. Each year is read on 30 April and
    keyed by 1 January, as the index is."""
    benefit_index = parameters.gov.benefit_uprating_cpi
    cpi_index = get_parameter(parameters, benefit_index.metadata["uprating"])
    last_instant = benefit_index.values_list[0].instant_str
    value_at_last = benefit_index(last_instant)
    cpi_at_last = cpi_index(last_instant)
    values = {}
    for entry in sorted(cpi_index.values_list, key=lambda e: e.instant_str):
        instant = tax_year_instant(int(entry.instant_str[:4]))
        if instant <= last_instant or cpi_at_last is None:
            values[entry.instant_str] = benefit_index(instant)
        else:
            values[entry.instant_str] = value_at_last * cpi_index(instant) / cpi_at_last
    return values


def add_uc_standard_allowance_uprating(parameters: ParameterNode) -> ParameterNode:
    universal_credit = parameters.gov.dwp.universal_credit
    rebalancing = universal_credit.rebalancing

    values = {}
    cpi_path = 1.0
    previous_cpi = None
    for instant, cpi in benefit_index_values(parameters).items():
        year = int(instant[:4])
        if cpi is None:
            continue
        if previous_cpi is not None:
            growth = cpi / previous_cpi
            if FIRST_ACT_YEAR <= year <= LAST_ACT_YEAR:
                growth = max(1.0, growth)
            cpi_path *= growth
        previous_cpi = cpi
        uplift = (
            STATUTORY_UPLIFT[year]
            if year == FIRST_ACT_YEAR
            else uplift_in_force(rebalancing, year)
        )
        values[instant] = cpi_path * (1 + uplift)

    proposal_year = 2027
    if uplift_in_force(rebalancing, proposal_year) != STATUTORY_UPLIFT[proposal_year]:
        prior_year = proposal_year - 1
        growth = values[f"{proposal_year}-01-01"] / values[f"{prior_year}-01-01"]
        for amount in universal_credit.standard_allowance.amount.children.values():
            for entry in amount.values_list:
                if entry.instant_str.startswith(
                    str(proposal_year)
                ) and entry.metadata.get("proposed"):
                    # Explicit amount reforms replace the proposed entry.
                    entry.value = amount(tax_year_instant(prior_year)) * growth
                    amount.parent.clear_parent_cache()
                    break

    parameters.gov.economic_assumptions.indices.add_child(
        "uc_standard_allowance",
        Parameter(
            name=INDEX_NAME,
            data={
                "description": (
                    "Uprating index for the Universal Credit standard "
                    "allowance: benefit uprating CPI times one plus the "
                    "Universal Credit Act 2025 uplift."
                ),
                "values": values,
                "metadata": {
                    "unit": "/1",
                    "label": "Universal Credit standard allowance uprating index",
                    "reference": [
                        {
                            "title": "Universal Credit Act 2025 s. 1",
                            "href": "https://www.legislation.gov.uk/ukpga/2025/22/section/1",
                        }
                    ],
                },
            },
        ),
    )
    return parameters
