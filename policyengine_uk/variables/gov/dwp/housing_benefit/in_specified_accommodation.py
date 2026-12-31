from policyengine_uk.model_api import *


class in_specified_accommodation(Variable):
    value_type = bool
    entity = BenUnit
    label = "In specified accommodation for the Housing Benefit cap"
    documentation = (
        "Whether the dwelling meets regulation 75H in Great Britain or "
        "73H in Northern Ireland. Set in_specified_or_temporary_accommodation "
        "as well. This flag identifies the specified subset for the cap "
        "and does not itself establish the family's Housing Benefit route. "
        "Temporary accommodation alone does not qualify. For part of a year, "
        "enter the status held for most of it. The entry carries into later "
        "years, so enter false for the year the family moves out."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75H",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73H",
    )
