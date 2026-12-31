from policyengine_uk.model_api import *


class attendance_allowance_weeks(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    # Reserve the smallest int32 for omission so even -1 means zero weeks.
    default_value = -2_147_483_648
    label = "Weeks of Attendance Allowance payable this year"
    documentation = (
        "Enter the number of weeks this year for which Attendance Allowance "
        "is payable at the selected rate. Leave out weeks covered by an "
        "award that rules it out. In Scotland, count weeks of Pension Age "
        "Disability Payment too. The model cannot pay a second rate in the "
        "same year or check the count against other awards. Reaching State "
        "Pension age after 6 October does not qualify you in that model year. "
        "Annual receipt tests count more than 26 weeks. "
        "Counts are limited to 0 to 52. If you "
        "leave this blank, the model assumes 52 weeks unless an award "
        "rules it out at any time in the year."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/64",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/65",
    )
