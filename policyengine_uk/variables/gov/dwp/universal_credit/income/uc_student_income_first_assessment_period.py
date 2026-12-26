from policyengine_uk.model_api import *


class uc_student_income_first_assessment_period(Variable):
    value_type = int
    default_value = 1
    entity = Person
    label = "First Universal Credit assessment period with student income"
    documentation = (
        "Which of the year's twelve monthly assessment periods is the first "
        "with student income, from 1 to 12. The periods run on from it, as "
        "many as uc_student_income_assessment_periods gives, and after the "
        "twelfth comes the first. It matters only where both members of a "
        "couple have student income: enter it where their periods don't begin "
        "together. The default, 1, has them begin together, so that the "
        "shorter of the two sets falls within the longer."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/68"
