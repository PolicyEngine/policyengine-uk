from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.travel_grant.travel_grant_eligible import (
    qualifies_for_travel_grant,
)


class parents_learning_allowance_dependent_children(Variable):
    value_type = int
    entity = BenUnit
    label = "Dependent children for Parents' Learning Allowance"
    documentation = (
        "Number of dependent children of the student (Education (Student "
        "Support) Regulations 2011 regs 42 and 46). There is no age limit. "
        "Eligibility for a maintenance loan or a Travel Grant identifies "
        "students excluded under regulation 42(1)(c)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/46",
    )

    def formula(benunit, period, parameters):
        child = benunit.members("is_dependent_child_for_student_support", period)
        student = benunit.members(
            "maintenance_loan_eligible", period
        ) | qualifies_for_travel_grant(benunit.members, period)
        return benunit.sum(child & ~student)
