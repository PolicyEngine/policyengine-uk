from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.local_authorities.universal_credit_rate_relief_above_report import (
    reported_rates_support,
)


class lone_pensioner_allowance(Variable):
    value_type = float
    entity = Household
    label = "Lone Pensioner Allowance"
    documentation = (
        "The 20% rebate on the domestic rates of someone aged 70 or over who "
        "lives alone in Northern Ireland, whatever their income (SR 2008/124 "
        "regulations 3 and 8). Residents in "
        "is_disregarded_for_lone_pensioner_allowance don't count. "
        "The 20% applies after other reliefs (regulation 8 and the "
        "explanatory note, paragraph (h)): the model takes off Disabled "
        "Person's Allowance, Rate Relief with Universal Credit and any support "
        "the household reports as Council Tax Reduction first. Explicit "
        "Housing Benefit rate rebates also come off first (regulation 8(3)). "
        "Unreported rebates and the 2007 low-income relief are not modelled. "
        "Someone who turns 70 during the year gets a part-year rebate in law (regulation "
        "3(5)). Supply date_of_birth for daily apportionment. Without it, "
        "the person must qualify at the start of the model tax year."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_lone_pensioner_allowance"
    reference = (
        "https://www.legislation.gov.uk/nisr/2008/124/regulation/3",
        "https://www.legislation.gov.uk/nisr/2008/124/regulation/8",
    )

    def formula_2008_01_01(household, period, parameters):
        p = parameters(
            f"{period.start.year}-04-01"
        ).gov.local_authorities.domestic_rates.lone_pensioner_allowance
        person = household.members
        counted = ~person("is_disregarded_for_lone_pensioner_allowance", period)
        # Regulation 3(3) ignores "any other person" in a listed description,
        # so a pensioner who is in one can still get the allowance.
        others_counted = household.project(household.sum(counted)) - counted
        year = period.start.year
        given = person("date_of_birth", period)
        supplied = is_supplied_input(person, "date_of_birth", period, given) & (
            given > 0
        )
        birthday = add_months_to_yyyymmdd(birth_day(person, period), 12 * p.minimum_age)
        start = np.datetime64(f"{year}-04-01")
        end = np.datetime64(f"{year + 1}-04-01")
        month = (birthday // 10000 - 1970) * 12 + birthday // 100 % 100 - 1
        day = month.astype("datetime64[M]") + (birthday % 100 - 1).astype(
            "timedelta64[D]"
        )
        fraction = np.clip((end - day) / (end - start), 0, 1)
        eligible = where(supplied, fraction, birthday <= year * 10000 + 406)
        share = household.max(where(others_counted == 0, eligible, 0))
        country = household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        chargeable = max_(
            household("domestic_rates", period)
            - household("domestic_rates_disabled_persons_allowance", period)
            - household("housing_benefit_rate_rebate", period)
            - add(household, period, ["universal_credit_rate_relief_above_report"])
            - reported_rates_support(household, period)
            - add(household, period, ["domestic_rates_support_removed"]),
            0,
        )
        return where(in_northern_ireland, chargeable * p.rate * share, 0)
