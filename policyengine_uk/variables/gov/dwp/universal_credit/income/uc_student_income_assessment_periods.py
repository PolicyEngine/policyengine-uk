from policyengine_uk.model_api import *


class uc_student_income_assessment_periods(Variable):
    value_type = int
    default_value = 9
    entity = Person
    label = "Universal Credit assessment periods with student income in a course year"
    documentation = (
        "The number of monthly assessment periods in the course year for "
        "which a student is treated as having student income (Universal "
        "Credit Regulations 2013 reg. 68(1)). Count the period in which the "
        "course or a later course year begins, even if the course also ends "
        "in it, so a course within one period counts 1. Count each other "
        "period in which the student is on the course, but leave out the "
        "period in which the long vacation begins, those within it, and the "
        "one in which the course ends. Enter 0 only if none of these periods "
        "falls in the year. From April 2024 count periods before the award "
        "began too (reg. 71 step 2, in force from 1 April 2024 in Great "
        "Britain and 3 April 2024 in Northern Ireland). "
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
