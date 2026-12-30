from policyengine_uk.model_api import *


class adult_dependants_grant(Variable):
    value_type = float
    entity = Person
    label = "Adult Dependants' Grant"
    documentation = (
        "Student Finance England Adult Dependants' Grant. "
        "Before 2019/20 each pound above the family disregard reduces this grant first. "
        "From 2019/20 the maximum falls by 50p per pound above a separate threshold, and nothing "
        "is paid above the income limit (Education (Student Support) Regulations 2011 reg 47(1A) to (1B)). The "
        "student's contribution from a high household income then reduces it (reg 103(a)). The "
        "protection for students who began before August 2019 (reg 47(1C)) is not modelled."
    )
    definition_period = YEAR
    quantity_type = FLOW
    unit = GBP
    defined_for = "adult_dependants_grant_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47/2026-08-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/103/2026-08-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4/2026-08-01",
    )

    def formula(person, period, parameters):
        # Reg 103(a): the contribution reduces this grant first.
        return max_(
            0,
            person("adult_dependants_grant_before_contribution", period)
            - person("student_support_contribution", period),
        )
