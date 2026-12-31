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
        "For the loan exemption the student must also belong to the 2016 cohort. "
        "The default is false. Entering true leaves out the parents' income, "
        "but keeps a spouse's or civil partner's income. An unmarried partner's "
        "income counts only from age 25. Exempt London students can gain "
        "£8,376 on special support. Excluding a negative sponsor income can cut "
        "a 2025 loan by £5,629 and travel grant by £2,297. Excluding a positive "
        "income can restore £3,545 of Adult Dependants' Grant."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4/2026-08-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/2/2026-08-01",
    )
