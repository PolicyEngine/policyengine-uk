from policyengine_uk.model_api import *


class had_targeted_childcare_place(Variable):
    value_type = bool
    entity = Person
    label = "Already had a two-year-old childcare place at the start of April"
    definition_period = YEAR
    documentation = (
        "The child took up a qualifying place before this model year. "
        "It continues until universal hours start even if the child or "
        "parent no longer qualifies. Enter this separately for each child "
        "and year. It takes precedence over a later qualifying term."
    )
    reference = "https://www.gov.uk/government/publications/early-education-and-childcare--2/early-education-and-childcare-valid-from-1-april-2026"
