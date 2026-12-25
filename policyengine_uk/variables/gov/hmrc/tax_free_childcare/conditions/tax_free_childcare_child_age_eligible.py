from policyengine_uk.model_api import *


def is_disabled_child_for_tax_free_childcare(person, period, parameters):
    """A child paid a listed benefit or certified blind (SI 2015/448 reg 5(5)).

    The model also accepts the generic disability input."""
    benefits = parameters(period).gov.hmrc.tax_free_childcare.disabled_child_benefits
    disabled = person("is_disabled_for_benefits", period) | person("is_blind", period)
    for benefit in benefits:
        disabled = disabled | (person(benefit, period) > 0)
    return disabled


class tax_free_childcare_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "eligible child for the tax-free childcare"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2015/448/regulation/5"

    def formula(person, period, parameters):
        # Get person's characteristics
        age = person("age", period)

        # Get age thresholds from parameters
        p = parameters(period).gov.hmrc.tax_free_childcare.age

        # Check disability status
        is_disabled = is_disabled_child_for_tax_free_childcare(
            person, period, parameters
        )

        # Determine age limit based on disability status
        age_limit = where(is_disabled, p.disability, p.standard)
        return age < age_limit
