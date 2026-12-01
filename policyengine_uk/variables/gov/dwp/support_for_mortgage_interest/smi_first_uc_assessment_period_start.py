from policyengine_uk.model_api import *


class smi_first_uc_assessment_period_start(Variable):
    value_type = date
    entity = BenUnit
    definition_period = YEAR
    unit = "date"
    default_value = date(9999, 1, 1)
    label = "Start of the first payable Universal Credit assessment period for Support for Mortgage Interest"
    documentation = (
        "Supply the first day of the first Universal Credit assessment period "
        "for which the claimant qualifies for Support for Mortgage Interest, "
        "after the wait or under an exception. For a continuous award, the "
        "date can be before the tax year. Supply the regular start day "
        "separately if the first period starts on a different day under "
        "the short-month rules."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/8/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/8/2026-04-06",
    )
