import warnings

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
        "time from dates. Without an explicit input for the annual period, "
        "the calculated default uses "
        "is_approved_foster_parent_without_placement as a legacy compatibility "
        "assumption, with a migration warning when that default is true. "
        "Universal Credit's 12-calendar-month fact does not prove the "
        "52-week condition. An explicit Housing Benefit input array for the "
        "period overrides this default, including false values."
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

    def formula(person, period, parameters):
        legacy = person("is_approved_foster_parent_without_placement", period)
        if legacy.any():
            warnings.warn(
                "Housing Benefit foster-gap migration: using "
                "is_approved_foster_parent_without_placement as the legacy "
                "compatibility default. Universal Credit's 12-calendar-month "
                "fact does not prove Housing Benefit's 52-week condition. "
                "Supply is_housing_benefit_approved_foster_parent_without_placement "
                "explicitly for the assessed Housing Benefit condition.",
                UserWarning,
                stacklevel=2,
            )
        return legacy
