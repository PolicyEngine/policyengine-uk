from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount, whole_pence


class student_support_contribution(Variable):
    value_type = float
    entity = Person
    label = "Student's contribution from household income"
    documentation = (
        "The contribution that reduces the grants for dependants where the "
        "household income is high: £1 for each complete step of household "
        "income above a threshold, up to a maximum (Education (Student "
        "Support) Regulations 2011 Sch 4 para 9). Household income is the "
        "student's own income other than pay for work, their partner's "
        "residual income, or a dependent student's parents' residual income, "
        "less an amount for each dependent child of the couple, or each other "
        "dependent child of the parents (Sch 4 paras 3 to 6). Students in a couple who share the household income "
        "split the contribution (para 10). For a student who began since August "
        "2016 the law limits this contribution and the one that reduces the "
        "maintenance loan to the maximum together (para 9(1B) and (2)), without "
        "saying which gives way. The model applies the maximum to this one "
        "alone. It reduces Adult Dependants' "
        "Grant first, then Childcare Grant, then Parents' Learning Allowance "
        "except its first £50 (reg 103)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/103",
    )

    def formula_2015(person, period, parameters):
        dfe = parameters(period).gov.dfe
        p = dfe.student_support_contribution
        household_income = exact_amount(
            person("maintenance_loan_household_income", period)
        )
        # Rounding to six places first keeps an exact number of steps from
        # falling a hair short.
        steps = np.floor(
            np.round(max_(0, household_income - p.threshold) / p.income_step, 6)
        )
        shares = contribution_shares(person, period, dfe)
        return min_(steps, p.maximum) / shares


def contribution_shares(person, period, dfe, assessed_income=None):
    """Schedule 4 paragraph 10, using the model's student couple proxy."""
    student = person("student_support_is_claimant_or_partner", period) & person(
        "maintenance_loan_in_higher_education", period
    )
    independent = person("age", period) >= dfe.maintenance_loans.independent_student_age
    shares_income = student & (person.benunit("is_married", period) | independent)
    count = person.benunit.sum(shares_income)
    if assessed_income is not None:
        # Travel Grant can have a separate assessment for each partner.
        pence = whole_pence(assessed_income)
        total = person.benunit.sum(where(shares_income, pence, 0))
        shares_income = shares_income & (total == count * pence)
    return where(shares_income, count, 1)
