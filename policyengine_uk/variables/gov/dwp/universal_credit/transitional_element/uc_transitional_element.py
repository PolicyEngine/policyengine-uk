from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.transitional_element._transitional_protection import (
    transitional_protection,
)


class uc_transitional_element(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    unit = GBP
    label = "Universal Credit transitional element"
    documentation = (
        "The transitional element in pounds for the assessment period that "
        "starts in this month. It begins as uc_initial_transitional_element. "
        "Each rise in the standard allowance, child, housing, health or carer "
        "elements reduces it for good; childcare costs do not. It ends when a "
        "couple forms or separates, after three assessment periods of low "
        "earnings, or when the award ends, unless earnings ended it and it "
        "returns within three months. Enter the facts of every month from the "
        "first assessment period. A missing standard allowance, earnings or "
        "award fact makes the element nil from then on, but a missing "
        "housing, health, carer or child amount counts as zero. "
        "This separate amount leaves the annual universal_credit unchanged. "
        "The law adds it to the maximum amount before income is deducted, "
        "month by month, which an annual award cannot represent. A year's "
        "value is the sum over calendar months. The amounts for a former "
        "severe or other disability premium (Schedules 2 and 3) are excluded."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/52",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/57",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/53",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/56",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/57",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/58",
    )

    def formula(benunit, period, parameters):
        element, _ = transitional_protection(benunit, period, parameters)
        return element
