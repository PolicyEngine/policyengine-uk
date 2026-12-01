from policyengine_core.parameters import Parameter

from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    growth_horizon,
)


def add_wpa_additional_pension_growth(parameters):
    growth = parameters.gov.economic_assumptions.yoy_growth
    cpi = growth.obr.consumer_price_index
    enacted = parameters.gov.social_security_scotland.carer_support_payment.widowed_parents_allowance_additional_pension_uprating
    first_year = int(cpi.values_list[-1].instant_str[:4])
    values = {}
    for year in range(first_year, growth_horizon(growth) + 1):
        rate = enacted(f"{year}-04-30")
        values[f"{year}-01-01"] = cpi(year) if rate is None else rate
    name = "widowed_parents_allowance_additional_pension"
    growth.add_child(
        name,
        Parameter(
            f"{growth.name}.{name}",
            data={
                "description": (
                    "Growth of the Widowed Parent's Allowance additional pension, "
                    "using enacted increases where available and OBR CPI otherwise."
                ),
                "values": values,
            },
        ),
    )
    return parameters
