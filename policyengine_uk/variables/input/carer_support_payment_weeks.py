from policyengine_uk.model_api import *


class carer_support_payment_weeks(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    default_value = -1
    label = "Weeks in which Carer Support Payment is payable"
    documentation = (
        "Enter 0 to 52 weeks after overlapping benefits for this year only. "
        "Leave at -1 to estimate from annual amounts. This sets the weeks for "
        "Scottish Carer Supplement and, unless carer_additional_person_weeks "
        "is entered, Carer Additional Person Payment. Beside assessed "
        "contribution-based Jobseeker's Allowance it also decides in which "
        "weeks Carer Support Payment itself is reduced. Neither component is "
        "paid without a positive Carer Support Payment. Enter the amount "
        "actually paid separately as carer_support_payment."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14A",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
    ]
