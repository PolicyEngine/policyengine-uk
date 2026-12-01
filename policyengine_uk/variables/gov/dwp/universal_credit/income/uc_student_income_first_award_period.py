from policyengine_uk.model_api import *


class uc_student_income_first_award_period(Variable):
    value_type = int
    entity = Person
    label = "First award assessment period with student income"
    documentation = (
        "Position of the first assessment period with student income within "
        "the modelled award. Use 1 for the first period. Together with the "
        "number of periods with student income, this places each student's "
        "income within the award. The model treats these periods as consecutive."
    )
    definition_period = YEAR
    default_value = 1
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/68"
