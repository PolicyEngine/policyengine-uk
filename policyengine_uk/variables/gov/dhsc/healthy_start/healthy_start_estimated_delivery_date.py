from policyengine_uk.model_api import *


class healthy_start_estimated_delivery_date(Variable):
    label = "Healthy Start estimated delivery date for the child"
    documentation = (
        "Estimated delivery date as a YYYYMMDD integer. For a child born "
        "before this date whose family gets Income Support, income-based "
        "Jobseeker's Allowance or Child Tax Credit, Healthy Start pays the "
        "second weekly amount until the first anniversary of this date. "
        "Universal Credit and Pension Credit families get it until the first "
        "birthday. A value of zero uses the date of birth."
    )
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "date"
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )
