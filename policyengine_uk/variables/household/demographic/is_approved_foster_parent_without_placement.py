from policyengine_uk.model_api import *


class is_approved_foster_parent_without_placement(Variable):
    value_type = bool
    entity = Person
    label = "Universal Credit approved foster parent between placements"
    documentation = (
        "Whether this person is an approved foster parent (in Scotland, a "
        "foster carer or kinship carer) with no child currently placed with "
        "them, whose last placement ended, or who was approved and has had "
        "no placement since, no more than 12 calendar months ago. This "
        "assessed fact describes the annual Universal Credit scenario. "
        "Housing Benefit uses the separate 52-week input "
        "is_housing_benefit_approved_foster_parent_without_placement. Its "
        "calculated default uses this Universal Credit fact as a legacy "
        "compatibility assumption, not proof of the 52-week condition; an "
        "explicit Housing Benefit input overrides that default. The "
        "Housing Benefit assessment does not change this Universal Credit fact."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
    )
