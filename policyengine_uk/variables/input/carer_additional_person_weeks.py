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
        "At -1 we assume a whole year of qualifying care and a constant "
        "weekly overlap unless the award amounts indicate a shorter period. "
        "Without entered weeks, we use the unreduced rate if constant "
        "overlap leaves nothing payable or the reported payment exceeds "
        "52 reduced weeks by more than £1. Annual totals do "
        "not show which weeks were payable. Enter weeks when an overlapping "
        "pension leaves few payable weeks, you move within the UK, the "
        "underlying award lasts part of the year, earnings fall, care starts "
        "late or has ended (enter 0 if no weeks qualify), or for bereavement. "
        "An earlier year's value carries forward. Enter the weeks again each year. "
        "This input does not "
        "change Scottish Carer Supplement or Carer Support Payment."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/42",
    ]
