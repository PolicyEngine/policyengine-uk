from policyengine_uk.model_api import *


class child_benefit_partner_id_in_week(Variable):
    value_type = str
    entity = Person
    label = "Child Benefit claimant's partner ID throughout the benefit week"
    definition_period = DAY
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681B",
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681G",
    )
    documentation = (
        "Enter the ID of the person who was the claimant's partner throughout "
        "the benefit week, against the claimant on that week's Monday. Use "
        "the simulation's person key, as text for both situations and datasets. "
        "Leave blank when nobody was their partner throughout the week."
    )
