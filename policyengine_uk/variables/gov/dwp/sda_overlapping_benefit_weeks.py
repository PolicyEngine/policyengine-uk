from policyengine_uk.model_api import *


class sda_overlapping_benefit_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of the year with a benefit that overlaps with Severe Disablement Allowance"
    documentation = (
        "The number of weeks in the year for which the person was paid one or "
        "more of the benefits that reduce Severe Disablement Allowance "
        "(gov.dwp.sda.overlapping_benefits), with a part of a week as a "
        "fraction (regulation 14 counts each day as a seventh). More than 52 "
        "counts as 52. Count a shared week once. Supply individual durations "
        "as well when payment periods differ. Zero means unknown."
    )
    definition_period = YEAR
    unit = "week"
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/14",
    )
