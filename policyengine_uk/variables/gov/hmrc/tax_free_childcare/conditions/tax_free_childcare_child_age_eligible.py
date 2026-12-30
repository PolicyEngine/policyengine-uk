from policyengine_uk.model_api import *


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
