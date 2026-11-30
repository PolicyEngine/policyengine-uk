from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit._child_disability_premiums import (
    child_disability_premium_benefit_conditions,
)


class housing_benefit_child_disability_premiums(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Housing Benefit child disability premiums"
    documentation = (
        "Annual disabled-child and enhanced-child premiums included in the "
        "Housing Benefit applicable amount. The model uses a positive "
        "Disability Living Allowance or Personal Independence Payment amount, "
        "Armed Forces Independence Payment or blindness for the "
        "disabled-child premium. The enhanced premium uses the highest care "
        "rate of Disability Living Allowance, the enhanced daily living rate "
        "of Personal Independence Payment or Armed Forces Independence "
        "Payment. Enter Scottish replacement awards in the corresponding "
        "fields. The calculation leaves hospital suspension, the blindness "
        "run-on and bereavement continuation outside the annual model."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/15",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/15",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/16",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4/paragraph/7",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4/paragraph/8",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.premiums
        person = benunit.members
        child = person("is_child_or_young_person_for_legacy_benefits", period)
        disabled, enhanced = child_disability_premium_benefit_conditions(person, period)
        # The formula counts AFIP for any child or young person in both premiums.
        afip = person("armed_forces_independence_payment", period) > 0
        disabled = disabled | afip
        enhanced = enhanced | afip
        weekly = p.disabled_child * disabled + p.enhanced_disabled_child * enhanced
        return benunit.sum(child * weekly) * WEEKS_IN_YEAR
