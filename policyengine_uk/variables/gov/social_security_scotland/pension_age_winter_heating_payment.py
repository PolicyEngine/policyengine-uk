from policyengine_uk.model_api import *
from policyengine_uk.utils.winter_heating import winter_heating_payment_amount


class pension_age_winter_heating_payment(Variable):
    value_type = float
    entity = Person
    label = "Pension Age Winter Heating Payment"
    documentation = (
        "The modelled Pension Age Winter Heating Payment for this person "
        "before any winter fuel payment charge. The model gives the full "
        "rate to a person on a relevant benefit, using the higher rate "
        "if they or their partner are aged 80 or over. It gives one payment "
        "to a couple on a relevant benefit. From the 2025 qualifying week, "
        "other eligible people receive the full rate for their age if nobody "
        "else in their household qualifies. Otherwise they receive a shared "
        "rate, which depends on whether they and another eligible household "
        "member are aged 80 or over. The model omits opt-outs and the "
        "residential care rates."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/10/made",
        "https://www.legislation.gov.uk/ssi/2025/282/regulation/9/made",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/9A",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/10",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.pawhp
        return winter_heating_payment_amount(
            person,
            period,
            person("pawhp_eligible", period),
            person("is_on_pawhp_relevant_benefit", period),
            p.amount,
            p.eligibility.higher_age_requirement,
        )
