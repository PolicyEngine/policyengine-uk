from policyengine_uk.model_api import *


class carer_additional_person_weeks(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    default_value = -1
    label = "Award weeks for Carer Additional Person Payment"
    documentation = (
        "Enter 0 to 52 award weeks for which the additional people qualify "
        "and Carer Support Payment is payable. Supply the amount actually "
        "paid as carer_support_payment, including for moves outside Scotland. "
        "Use known weeks for varying overlaps, partial weeks or bereavement. "
        "An earlier year's value carries forward. Enter the weeks again each year. "
        "Leave at -1 to estimate from annual amounts. This input does not "
        "change Scottish Carer Supplement or Carer Support Payment."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/42",
    ]
