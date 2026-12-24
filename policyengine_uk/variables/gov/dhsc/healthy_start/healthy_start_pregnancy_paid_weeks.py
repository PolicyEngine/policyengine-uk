from policyengine_uk.model_api import *


class healthy_start_pregnancy_paid_weeks(Variable):
    label = (
        "Weeks of pregnancy after the tenth during the fiscal year for Healthy Start"
    )
    documentation = (
        "Number of weeks during the fiscal year when the person has been "
        "pregnant for more than ten weeks. The model works out whether those "
        "weeks qualify for Healthy Start. Survey data does not currently "
        "record this input."
    )
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "week"
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )
