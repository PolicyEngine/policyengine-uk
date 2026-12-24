from policyengine_uk.model_api import *


class cost_of_living_pensioner_payment(Variable):
    label = "Pensioner cost-of-living payment"
    documentation = (
        "The Pensioner Cost of Living Payment to the person in the year. The "
        "regulations add it to each person's Winter Fuel Payment: £300 to a "
        "full payment and £150 to a shared one. A person on a relevant "
        "benefit has a full payment, and so does a person who lives with no "
        "other recipient. Anyone else shares. The model doesn't cover care homes, "
        "whose residents had the smaller amounts even without another recipient."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/813/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2023/549/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2022/215/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2023/85/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2000/729/regulation/2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.treasury.cost_of_living_support.pensioners
        if p.amount == 0:
            return person.empty_array()
        paid = person("winter_fuel_payment", period) > 0
        lives_with_another = person.household.sum(paid) > 1
        shares = lives_with_another & ~person(
            "is_on_winter_fuel_payment_relevant_benefit", period
        )
        return paid * p.amount * where(shares, p.shared_fraction, 1)
