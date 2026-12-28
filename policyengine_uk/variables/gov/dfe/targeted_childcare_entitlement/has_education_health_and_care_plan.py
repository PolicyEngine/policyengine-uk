from policyengine_uk.model_api import *


class has_education_health_and_care_plan(Variable):
    value_type = bool
    entity = Person
    label = "Child has an education, health and care plan"
    documentation = (
        "Whether a plan is in force for the child under section 37 of the "
        "Children and Families Act 2014. In England it gives a two-year-old "
        "targeted childcare whatever the family's income. Defaults to false."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2014/6/section/37"
