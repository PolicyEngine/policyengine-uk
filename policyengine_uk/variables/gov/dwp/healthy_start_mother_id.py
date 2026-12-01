from policyengine_uk.model_api import *


class healthy_start_mother_id(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Person ID of the child's mother for Healthy Start"
    documentation = (
        "Enter the mother's positive person_id on the child. Both must live "
        "in the same household and can belong to different benefit units. "
        "Where no ID is given, the model uses a female parent or the eldest "
        "claimant or partner in the child's benefit unit."
    )
