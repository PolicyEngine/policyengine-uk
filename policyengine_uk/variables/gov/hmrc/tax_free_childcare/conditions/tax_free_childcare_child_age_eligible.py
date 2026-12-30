from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_awards import positive_award


def is_disabled_child_for_tax_free_childcare(person, period, parameters):
    """A child paid a listed benefit or certified blind (SI 2015/448 reg 5(5)).

    The model also accepts the generic disability input."""
    benefits = parameters(period).gov.hmrc.tax_free_childcare.disabled_child_benefits
    disabled = person("is_disabled_for_benefits", period) | person("is_blind", period)
    for benefit in benefits:
        disabled = disabled | positive_award(person, period, benefit)
    return disabled


class tax_free_childcare_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "eligible child for the tax-free childcare"
    documentation = (
        "Whether Tax-Free Childcare is open to this child on at least one day "
        "of the year, by date of birth and disability (see "
        "tax_free_childcare_child_share_of_year)."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2015/448/regulation/5"

    def formula(person, period, parameters):
        return person("tax_free_childcare_child_share_of_year", period) > 0
