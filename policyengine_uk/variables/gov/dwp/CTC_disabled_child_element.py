from policyengine_uk.model_api import *


class CTC_disabled_child_element(Variable):
    value_type = float
    entity = BenUnit
    label = "CTC entitlement from disabled child elements"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/7",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/8",
    )
    unit = GBP

    def formula(benunit, period, parameters):
        person = benunit.members
        child_or_qualifying_young_person = person(
            "is_child_or_qualifying_young_person_for_child_tax_credit", period
        )
        # The higher statutory amount is represented as the ordinary amount
        # plus the severe addition. Reported awards and the model's disability
        # flags are also accepted when the underlying benefit is unavailable.
        disabled = (
            person("is_disabled_for_benefits", period)
            | person("is_severely_disabled_for_benefits", period)
            | person("is_blind", period)
            | (add(person, period, ["dla", "pip"]) > 0)
            | (person("child_disability_payment", period) > 0)
            | (person("adult_disability_payment", period) > 0)
        )
        is_disabled_child = child_or_qualifying_young_person & disabled
        disabled_children = benunit.sum(is_disabled_child)
        child_tax_credit = parameters(period).gov.dwp.tax_credits.child_tax_credit
        amount = child_tax_credit.elements.dis_child_element * disabled_children
        return benunit("is_CTC_eligible", period) * amount
