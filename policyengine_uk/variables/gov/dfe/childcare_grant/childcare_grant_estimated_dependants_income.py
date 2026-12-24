from policyengine_uk.model_api import *


class childcare_grant_estimated_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant dependants' income, estimated"
    documentation = (
        "The model's estimate of the dependants' income that reduces "
        "Childcare Grant. It adds the residual income of the student's "
        "partner, the children's income after Income Tax and National "
        "Insurance, and the income entered for another adult dependant "
        "(adult_dependants_grant_other_adult_income). Child maintenance paid "
        "to the student counts as the children's income. The student's own "
        "income does not count. A child's income counts even where a tax "
        "allowance or exemption covers it, but not incapacity benefits or "
        "statutory sick pay. It leaves out benefits that the model holds as "
        "untaxed or pays to a whole family. The model uses this year's "
        "incomes, where the law uses the tax year two before the academic "
        "year."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
    )

    def formula(person, period, parameters):
        is_child = person("is_dependent_child_for_student_support", period)
        # Regulation 42(2) starts from a child's income from all sources, so
        # total_income, which is after tax allowances, is too low. Paragraph
        # (2)(a) leaves out benefits paid for incapacity, statutory sick pay
        # included.
        child_net_income = max_(
            0,
            add(
                person,
                period,
                [
                    "market_income",
                    "statutory_maternity_pay",
                    "statutory_paternity_pay",
                    "social_security_income",
                ],
            )
            - add(
                person,
                period,
                [
                    "incapacity_benefit",
                    "esa_contrib_reported",
                    "income_tax",
                    "national_insurance",
                ],
            ),
        )
        child_income = where(is_child, child_net_income, 0)
        # The person's own income comes off: a student can live as a
        # dependent child in their parents' benefit unit.
        other_children_income = person.benunit.sum(child_income) - child_income
        other_adult_income = where(
            person("adult_dependants_grant_has_other_adult_dependant", period),
            max_(0, person("adult_dependants_grant_other_adult_income", period)),
            0,
        )
        return (
            person("dependants_grants_partner_income", period)
            + other_children_income
            + max_(0, person("maintenance_income", period))
            + other_adult_income
        )
