from policyengine_core.parameters import Parameter
from policyengine_core.periods import period


def add_wpa_additional_pension_growth(parameters):
    growth = parameters.gov.economic_assumptions.yoy_growth
    cpi = growth.obr.consumer_price_index
    csp = parameters.gov.social_security_scotland.carer_support_payment
    enacted = csp.widowed_parents_allowance_additional_pension_uprating
    name = "widowed_parents_allowance_additional_pension"
    # Preserve the CPI series' dates outside the enacted annual increases.
    additional_pension = Parameter(
        f"{growth.name}.{name}",
        data={
            "description": (
                "Growth of the Widowed Parent's Allowance additional pension, "
                "using enacted increases where available and OBR CPI otherwise."
            ),
            "values": {point.instant_str: point.value for point in cpi.values_list},
        },
    )
    growth.add_child(name, additional_pension)
    years = [int(point.instant_str[:4]) for point in enacted.values_list]
    for year in range(min(years), max(years) + 1):
        increase = enacted(f"{year}-04-30")
        if increase is not None:
            additional_pension.update(period=period(year), value=increase)
    return parameters
