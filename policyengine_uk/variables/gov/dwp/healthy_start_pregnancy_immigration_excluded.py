from policyengine_uk.model_api import *


class healthy_start_pregnancy_immigration_excluded(Variable):
    label = "Immigration exclusion for Healthy Start pregnancy"
    documentation = "Whether section 115 of the Immigration and Asylum Act 1999 excludes this person from the Healthy Start route for pregnant people under 18."
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ukpga/1999/33/section/115"
