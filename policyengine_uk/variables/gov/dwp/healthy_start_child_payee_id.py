from policyengine_uk.model_api import *


class healthy_start_child_payee_id(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Person ID of the child's Healthy Start recipient"
    documentation = (
        "Enter the positive person_id of the parent with parental responsibility, "
        "guardian or carer claiming for the child in the same household. "
        "The mother's own award follows the mother independently."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/3",
    )
