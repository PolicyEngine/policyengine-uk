from policyengine_uk.model_api import *


class healthy_start_mother_has_parental_responsibility(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = True
    label = "The child's mother has parental responsibility for Healthy Start"
    documentation = (
        "Set this on the child. The child receives the maternal food award "
        "when the mother would qualify apart from parental responsibility."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )
