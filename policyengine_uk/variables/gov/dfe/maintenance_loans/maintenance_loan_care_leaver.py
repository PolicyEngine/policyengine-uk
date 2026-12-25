from policyengine_uk.model_api import *


class maintenance_loan_care_leaver(Variable):
    value_type = bool
    entity = Person
    label = "Care leaver for student finance in England"
    documentation = (
        "Whether a local authority looked after the student throughout any three "
        "months that ended on or after their 16th birthday and before the first "
        "day of the first academic year of the course, and they were at no time "
        "in those months under the charge or control of their parents "
        "(Education (Student Support) Regulations 2011 Sch 4 para 2(1)(f)). "
        "Such a student is independent, so their parents' income doesn't count, "
        "and from 2026/27 their maintenance loan doesn't fall with income. There "
        "is no upper age limit. The model can't work this out, so it is false "
        "unless it is entered."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4/2026-08-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/2/2026-08-01",
    )
