from policyengine_uk.model_api import *
from policyengine_uk.utils.winter_heating import winter_heating_payment_amount


class winter_fuel_payment(Variable):
    value_type = float
    entity = Person
    label = "Winter Fuel Payment"
    documentation = (
        "The Winter Fuel Payment made to this person. A person on a relevant "
        "benefit receives the full amount (the higher amount if they or their "
        "partner have reached 80), once per couple. Anyone else receives the "
        "full amount if no other person in their household is eligible, and "
        "a shared amount otherwise. This is the amount paid, before any "
        "winter fuel payment charge (winter_fuel_payment_charge). In 2022-23 "
        "and 2023-24 the model assumes age-qualified residents qualify, "
        "subject to the couple rule. If a long hospital stay, prison or a "
        "care home prevents payment, enter zero for that person and the "
        "actual awards for everyone else. A relevant benefit paid in the "
        "year is taken as paid for the qualifying week. If it wasn't, enter "
        "everyone's actual award. In 2022-23 and 2023-24 that is £200 for "
        "someone paid the benefit for that week (£300 if they or their "
        "partner had reached 80), and for anyone else who shares £100, or "
        "from age 80 £150, or £200 if every other recipient is younger than "
        "80. Once one award is entered, anyone without an entry counts as "
        "getting none, so enter every recipient's."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2000/729/regulation/2",
        "https://www.legislation.gov.uk/uksi/2024/869/regulation/3",
        "https://www.legislation.gov.uk/uksi/2025/969/regulation/3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.winter_fuel_payment
        return winter_heating_payment_amount(
            person,
            period,
            person("winter_fuel_payment_eligible", period),
            person("is_on_winter_fuel_payment_relevant_benefit", period),
            p.amount,
            p.eligibility.higher_age_requirement,
        )
