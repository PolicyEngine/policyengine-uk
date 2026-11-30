from policyengine_uk.model_api import *
from policyengine_uk.utils.winter_heating import (
    winter_heating_payment_amount,
    pawhp_reaches_age_by_qualifying_week,
    pawhp_winter_rules,
)


class pension_age_winter_heating_payment(Variable):
    value_type = float
    entity = Person
    label = "Pension Age Winter Heating Payment"
    documentation = (
        "The Pension Age Winter Heating Payment made to this individual. An "
        "individual entitled to a relevant benefit receives the full amount "
        "(the higher amount if they or their partner have reached 80), once "
        "per couple. From the 2025 qualifying week anyone else receives the "
        "full amount if they do not live with another entitled individual, "
        "and a shared amount otherwise. A person in residential care who "
        "qualifies receives the shared care rate. This is the amount paid, before any "
        "winter fuel payment charge (winter_fuel_payment_charge). The model "
        "reads the payment rules on 20 November for each winter."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/10/made",
        "https://www.legislation.gov.uk/ssi/2025/282/regulation/9/made",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/10",
    )

    def formula(person, period, parameters):
        p = pawhp_winter_rules(parameters, period.start.year)
        amount = winter_heating_payment_amount(
            person,
            period,
            person("pawhp_eligible", period),
            person("is_on_pawhp_relevant_benefit", period),
            p.amount,
            pawhp_reaches_age_by_qualifying_week(
                person, period, p.eligibility.higher_age_requirement
            ),
            in_residential_care=person("pawhp_in_residential_care", period),
        )
        return where(p.opt_out_available & person("pawhp_opted_out", period), 0, amount)
