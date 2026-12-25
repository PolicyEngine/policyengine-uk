from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.universal_credit_rate_relief_above_report import (
    reported_rates_support,
)


class domestic_rates_less_reliefs(Variable):
    value_type = float
    entity = Household
    label = "Domestic rates after reliefs"
    documentation = (
        "A Northern Ireland household's domestic rates bill (domestic_rates) "
        "after Disabled Person's Allowance, Rate Relief for people on "
        "Universal Credit and Lone Pensioner Allowance, and never below zero. "
        "Council Tax Reduction that a Northern Ireland household reports may "
        "be this same Rate Relief (policyengine-uk#2681), and "
        "household_benefits already counts it, so only the part of the relief "
        "above each family's own report comes off "
        "(universal_credit_rate_relief_above_report). Explicit Housing Benefit "
        "rate rebates also reduce the bill. Unreported rebates and the older "
        "low-income rate relief are not calculated (SR 2007/203 and "
        "2007/204). The cap on a home's capital value (£400,000 from 1 April "
        "2009, SR 2009/77) isn't applied either: the model holds the bill, "
        "not the capital value, so a supplied bill should already reflect "
        "the cap."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisi/1977/2157/article/30A",
        "https://www.legislation.gov.uk/nisi/1977/2157/article/31A",
        "https://www.legislation.gov.uk/nisr/2007/184",
    )

    def formula(household, period, parameters):
        bill = max_(household("domestic_rates", period), 0)
        rate_relief = add(
            household, period, ["universal_credit_rate_relief_above_report"]
        )
        reliefs = (
            household("domestic_rates_disabled_persons_allowance", period)
            + rate_relief
            + household("housing_benefit_rate_rebate", period)
            + household("lone_pensioner_allowance", period)
        )
        # Reliefs and reported support together never exceed the bill.
        # Keep the pre-abolition bill available under the switch.
        reported = reported_rates_support(household, period) + add(
            household, period, ["domestic_rates_support_removed"]
        )
        unsupported = max_(bill - reported, 0)
        return bill - min_(reliefs, unsupported)
