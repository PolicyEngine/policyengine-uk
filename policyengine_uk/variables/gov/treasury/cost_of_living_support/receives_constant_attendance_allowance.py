from policyengine_uk.model_api import *


class receives_constant_attendance_allowance(Variable):
    label = "Receives Constant Attendance Allowance"
    documentation = "Whether the person receives Constant Attendance Allowance for the Disability Cost of Living Payment."
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/38/section/5/enacted",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/5/enacted",
    )
