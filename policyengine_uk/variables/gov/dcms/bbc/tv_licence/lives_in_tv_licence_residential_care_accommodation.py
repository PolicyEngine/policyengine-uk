from policyengine_uk.model_api import *


class lives_in_tv_licence_residential_care_accommodation(Variable):
    label = "Lives in accommodation covered by the residential care TV licence"
    documentation = (
        "Whether the household is a resident of accommodation that qualifies "
        "for the Accommodation for Residential Care TV licence. The "
        "accommodation is a care home or similar establishment, or a group "
        "of at least four dwellings provided for disabled or retired people "
        "by a council, housing association or similar body, with someone who "
        "cares for their needs and lives there or works there at least 30 "
        "hours a week, or a dwelling whose occupiers keep the licence under "
        "Schedule 4 paragraphs 12 and 13. Those two paragraphs do not cover a "
        "dwelling where everyone who kept the licence is aged 75 or over. A "
        "resident is disabled, or is aged 60 or over and "
        "works no more than 15 hours a week; the scheme's staff and their "
        "families are not residents. The licence costs a flat amount for "
        "each dwelling or room, and is free for a resident aged 75 or over "
        "whether or not they receive Pension Credit. The model does not "
        "check any of these conditions, so set this only for a household "
        "that meets them. It is false unless supplied."
    )
    entity = Household
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2004/692/schedule/4",
        "https://www.gov.uk/free-discount-tv-licence",
    )
