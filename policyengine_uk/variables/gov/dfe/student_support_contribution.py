from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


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
        "residual income, or a dependent student's sponsoring parents' income, "
        "less an amount for each of the couple's dependent children (Sch 4 "
        "paras 3 to 6). Students in a couple who share the household income "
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

    def formula(person, period, parameters):
        dfe = parameters(period).gov.dfe
        p = dfe.student_support_contribution
        # Para 4(1)(a): pay for work done during the course doesn't count.
        own_income = max_(
            0,
            exact_amount(person("net_income_before_trade_loss_relief", period))
            - exact_amount(person("taxable_employment_income", period))
            - exact_amount(person("pension_contributions_relief", period)),
        )
        partner_income = exact_amount(person("student_support_partner_income", period))
        claimant_or_partner = person("student_support_is_claimant_or_partner", period)
        over_independent_age = (
            person("age", period) >= dfe.maintenance_loans.independent_student_age
        )
        # Para 2: a student under 25 who has no partner or child depends on
        # their parents.
        depends_on_parents = ~(
            over_independent_age
            | (claimant_or_partner & person.benunit("is_couple", period))
            | person("is_parent", period)
        )
        # In the parents' benefit unit, their income as the model adds it up
        # includes the student's own, which is counted separately.
        own_in_parents_income = where(
            claimant_or_partner, 0, exact_amount(person("net_income", period))
        )
        parents_income = where(
            depends_on_parents,
            max_(
                0,
                exact_amount(person("maintenance_loan_sponsor_income", period))
                - own_in_parents_income,
            ),
            0,
        )
        children = where(
            claimant_or_partner,
            person.benunit.sum(
                person("is_dependent_child_for_student_support", period)
                & ~claimant_or_partner
            ),
            0,
        )
        household_income = (
            own_income + partner_income + parents_income - p.child_deduction * children
        )
        # Rounding to six places first keeps an exact number of steps from
        # falling a hair short.
        steps = np.floor(
            np.round(max_(0, household_income - p.threshold) / p.income_step, 6)
        )
        student = claimant_or_partner & person(
            "maintenance_loan_in_higher_education", period
        )
        partner_counts = person.benunit("is_married", period) | over_independent_age
        shares_income = student & partner_counts
        shares = where(shares_income, person.benunit.sum(shares_income), 1)
        return min_(steps, p.maximum) / shares
