from policyengine_uk.model_api import *


class council_tax_reduction_working_age_student_income_subject_to_cap(Variable):
    value_type = float
    entity = Person
    label = (
        "Student income subject to the working-age Council Tax Reduction disregard cap"
    )
    documentation = (
        "Annual sum of assessable student income before the shared cap, after any other "
        "student deductions and statutory apportionment. Include covenant income, student "
        "loans and access funds only where their disregards share the cap in Wales or "
        "Scotland before April 2022."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/40",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/40/2022-03-31",
    )
