from policyengine_uk.model_api import *


class carer_additional_people_count(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    min_value = 0
    default_value = 0
    label = "Number of additional people qualifying for Carer Additional Person Payment"
    documentation = (
        "Enter the number of people beyond the person covered by Carer Support "
        "Payment for whom you meet the conditions. Count each person who normally "
        "gets a qualifying disability benefit, whom you care for at least 20 hours "
        "a week and for whom no other carer is entitled to this additional payment. "
        "Hours may overlap. Exclude care under a contract unless exempt, and "
        "unpaid voluntary work for a charity or other non-profit. Your count "
        "confirms these conditions for all payable weeks. Enter "
        "carer_additional_person_weeks if the duration is known, including "
        "up to 12 further award weeks after an additional person's death "
        "while Carer Support Payment remains payable (regulation 16(4A))."
    )
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B"
