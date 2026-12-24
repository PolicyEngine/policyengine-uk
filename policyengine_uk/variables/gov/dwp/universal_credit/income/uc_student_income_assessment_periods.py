from policyengine_uk.model_api import *


class uc_student_income_assessment_periods(Variable):
    value_type = int
    default_value = 9
    entity = Person
    label = "Universal Credit assessment periods with student income in a course year"
    documentation = (
        "The number of monthly assessment periods in the course year for "
        "which a student is treated as having student income (Universal "
        "Credit Regulations 2013 reg. 68(1)). Count each period in which the "
        "student is on the course, including the one in which the course or a "
        "later course year begins. Leave out the period in which the long "
        "vacation begins, those within it, and the one in which the course "
        "ends. Count periods before the award began too (reg. 71 step 2). "
        "The default, 9, is the number in each course year of DWP's example "
        "of a course from October to July (Advice for Decision Making "
        "H6116). It has no effect unless the person has a countable loan or "
        "grant."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/71",
        "https://www.gov.uk/government/publications/advice-for-decision-making-staff-guide",
    )
