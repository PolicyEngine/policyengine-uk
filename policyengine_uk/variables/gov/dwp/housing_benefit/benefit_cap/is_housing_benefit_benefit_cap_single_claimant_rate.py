from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import has_sixteen_year_old_dependant


class is_housing_benefit_benefit_cap_single_claimant_rate(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit benefit cap single claimant rate applies"
    documentation = (
        "Whether the model uses the single claimant rate for the Housing "
        "Benefit cap. It starts with the single-person family type and treats "
        "a member aged 16 who is neither the claimant nor their partner as a "
        "young person for the year. The law uses responsibility for a child "
        "or young person, including the Child Benefit qualifying young person "
        "rules."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75CA",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73CA",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/17",
        "https://www.legislation.gov.uk/uksi/2006/223/regulation/4",
        "https://www.legislation.gov.uk/uksi/2006/223/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/223/regulation/7",
    )

    def formula(benunit, period, parameters):
        return benunit("is_single_person", period) & ~has_sixteen_year_old_dependant(
            benunit, period
        )
