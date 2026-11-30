from policyengine_uk.model_api import *


class housing_benefit_social_sector_pre_1996_tenancy(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit tenancy qualifies for the original pre-1996 saving"
    documentation = "Whether the claim satisfies the original Great Britain pre-1996 eligible rent saving, including the continuity and dwelling conditions."
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/217/schedule/3/paragraph/4/2013-04-01",
        "https://www.legislation.gov.uk/uksi/2014/212/made",
    )
