from policyengine_uk.model_api import *


class is_housing_benefit_approved_foster_parent_without_placement(Variable):
    value_type = bool
    entity = Person
    label = "Housing Benefit approved foster parent between placements"
    documentation = (
        "Whether this person is an approved foster parent or carer with no "
        "child or qualifying young person currently placed with them, within "
        "52 consecutive weeks of their last placement ending, or of first "
        "approval if they have never had a placement. This assessed fact "
        "describes the annual scenario; the model does not calculate elapsed "
        "time from dates. It defaults to False and is not inferred from "
        "is_approved_foster_parent_without_placement, which uses Universal "
        "Credit's separate 12-calendar-month condition."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
        "https://www.gov.uk/housing-benefit/what-youll-get",
    )
