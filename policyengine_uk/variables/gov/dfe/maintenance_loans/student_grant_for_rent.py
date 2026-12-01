from policyengine_uk.model_api import *


class student_grant_for_rent(Variable):
    value_type = float
    entity = Person
    label = "Student grant for rent at the home occupied during the course"
    documentation = (
        "Part of a student grant earmarked for rent at the home occupied "
        "during the course. If the award includes a Universal Credit housing "
        "element, enter only rent covered by that element. Enter rent for a "
        "second home separately."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/68"
