from policyengine_uk.model_api import *


class lone_pensioner_allowance(Variable):
    value_type = float
    entity = Household
    label = "Lone Pensioner Allowance"
    documentation = (
        "The 20% rebate on the domestic rates of someone aged 70 or over who "
        "lives alone in Northern Ireland, whatever their income (SR 2008/124 "
        "regulations 3 and 8). Residents in "
        "is_disregarded_for_lone_pensioner_allowance don't count. "
        "Regulation 8 takes the 20% after a Housing Benefit rate rebate and "
        "after rate relief. The model calculates neither, so the allowance is "
        "too high for a household that gets one. Regulation 8 doesn't name "
        "Disabled Person's Allowance, so that doesn't lower the 20%. Someone "
        "who turns 70 during the year gets a part-year rebate in law "
        "(regulation 3(5)); the model reads their age for the year."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_lone_pensioner_allowance"
    reference = (
        "https://www.legislation.gov.uk/nisr/2008/124/regulation/3",
        "https://www.legislation.gov.uk/nisr/2008/124/regulation/8",
    )

    def formula_2008_04_01(household, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.domestic_rates.lone_pensioner_allowance
        person = household.members
        counted = ~person("is_disregarded_for_lone_pensioner_allowance", period)
        # Regulation 3(3) ignores "any other person" in a listed description,
        # so a pensioner who is in one can still get the allowance.
        others_counted = household.project(household.sum(counted)) - counted
        lives_alone = household.any(
            (person("age", period) >= p.minimum_age) & (others_counted == 0)
        )
        country = household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        bill = max_(household("domestic_rates", period), 0)
        return where(in_northern_ireland & lives_alone, bill * p.rate, 0)
