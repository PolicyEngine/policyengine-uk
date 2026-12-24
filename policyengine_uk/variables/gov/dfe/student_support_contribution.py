from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence


class student_support_contribution(Variable):
    value_type = float
    entity = Person
    label = "Student's contribution from household income"
    documentation = (
        "The contribution that reduces the grants for dependants where the "
        "household income is high: £1 for each complete step of household "
        "income above a threshold, up to a maximum (Education (Student "
        "Support) Regulations 2011 Sch 4 para 9). Household income is the "
        "model's estimate for the maintenance loan, less an amount for each "
        "dependent child (Sch 4 para 3(3)). It reduces Adult Dependants' "
        "Grant first, then Childcare Grant, then Parents' Learning Allowance "
        "except its first £50 (reg 103)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/103",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.student_support_contribution
        children = person.benunit(
            "parents_learning_allowance_dependent_children", period
        )
        # Count complete steps in whole pence.
        excess = max_(
            0,
            whole_pence(person("maintenance_loan_household_income", period))
            - whole_pence(p.child_deduction) * children
            - whole_pence(p.threshold),
        )
        return min_(np.floor(excess / whole_pence(p.income_step)), p.maximum)
