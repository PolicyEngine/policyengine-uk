from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day


class pension_age_fuel_support_payment(Variable):
    value_type = float
    entity = Person
    label = "Pension Age Fuel Support Payment"
    definition_period = YEAR
    unit = GBP
    end = "2024-12-31"
    documentation = (
        "The one-off Emergency Fuel Payment in winter 2024–25 for home "
        "residents in Northern Ireland who had reached State Pension age "
        "by the end of the qualifying week and whose couple had no Winter "
        "Fuel Payment entitlement. The model uses annual residence and "
        "Winter Fuel Payment eligibility for that week. It pays the lower "
        "amount when another eligible person lives in the household."
    )
    reference = "https://www.legislation.gov.uk/nisr/2025/23/schedule/1/2025-03-21"

    def formula_2024(person, period, parameters):
        p = parameters(period).gov.dfc.pension_age_fuel_support_payment
        country = person.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        pension_age = birth_day(person, period) <= p.latest_birth_date
        wfp_eligible = person("winter_fuel_payment_eligible", period)
        claimant_or_partner = person("is_claimant_or_partner", period)
        couple_has_wfp = claimant_or_partner & person.benunit.any(
            claimant_or_partner & wfp_eligible
        )
        eligible = in_northern_ireland & pension_age & ~(wfp_eligible | couple_has_wfp)
        shares_payment = person.household.sum(eligible) > 1
        return eligible * where(shares_payment, p.shared_amount, p.sole_amount)
