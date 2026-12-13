from policyengine_uk.model_api import *


class housing_benefit_rent_payer_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Rent payer excluded from Housing Benefit non-dependants"
    documentation = (
        "Whether a member of the survey benefit unit is excluded under "
        "regulation 3(2)(d) as an established joint occupier or under "
        "regulation 3(2)(e) using the board-or-lodging liability indicator. "
        "Regulation 3(3) restores non-dependant status where regulation 9 "
        "treats the person as non-liable."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/9",
    )

    def formula(person, period, parameters):
        jointly_liable = person(
            "housing_benefit_is_jointly_liable_with_claimant", period
        )
        pays_householder = person("pays_rent_to_householder", period)
        status = person("housing_benefit_rent_liability_status", period)
        return (jointly_liable | pays_householder) & (
            status != status.possible_values.TREATED_AS_NOT_LIABLE
        )
