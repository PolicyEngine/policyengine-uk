from policyengine_uk.model_api import *


class uc_young_adult_housing_costs_excluded(Variable):
    value_type = bool
    default_value = False
    entity = BenUnit
    definition_period = YEAR
    label = "Universal Credit young adult housing costs exclusion applies"
    documentation = (
        "Set only for an award within Schedule 4 paragraphs 4A to 4C. "
        "Allow for rollout, previous housing support, all work-related "
        "requirements and exceptions including shared accommodation rules, "
        "family circumstances, expected hours and current or recent earnings. "
        "The model checks dates, country, claimant age, single claim status "
        "and responsibility for a child or qualifying young person."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/252/made",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/2017-10-01",
    )
