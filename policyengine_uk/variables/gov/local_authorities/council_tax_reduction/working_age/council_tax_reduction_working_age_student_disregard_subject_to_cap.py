from policyengine_uk.model_api import *


class council_tax_reduction_working_age_student_disregard_subject_to_cap(Variable):
    value_type = float
    entity = Person
    label = "Student disregards subject to the working-age Council Tax Reduction cap"
    documentation = (
        "Annual sum of the corresponding student income disregards before the shared cap. "
        "Apply the scheme rules for each assessed week before adding the amounts here."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/40",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/40/2022-03-31",
    )
