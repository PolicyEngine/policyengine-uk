from policyengine_uk.model_api import *


class targeted_childcare_education_health_and_care_plan(Variable):
    value_type = bool
    entity = Person
    label = "Has an education, health and care plan for targeted childcare"
    documentation = (
        "Whether the child has an education, health and care plan under "
        "section 37 of the Children and Families Act 2014."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"
