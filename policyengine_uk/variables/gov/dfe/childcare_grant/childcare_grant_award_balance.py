from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import supplied_rows


def estimated_dependants_income(person, period, parameters):
    """This year's income of the student's dependants, in place of the prior
    financial year's (reg 42(1)(ga)).

    An entered household income is an assessment of that earlier year. It holds
    the partner's income less an amount for each dependent child (Sch 4 paras 3
    to 6), so the partner's income was at most the two together."""
    income = exact_amount(person("student_support_dependants_income", period))
    name = "maintenance_loan_household_income"
    entered = supplied_rows(person, name, period)
    if not entered.any():
        return income
    family = person.benunit
    children = family.sum(person("is_dependent_child_for_student_support", period))
    deduction = parameters(period).gov.dfe.student_support_contribution.child_deduction
    # Somebody left out of an entry for the family reads as 0.
    most = family.max(exact_amount(person(name, period))) + children * deduction
    partner = exact_amount(person("student_support_partner_income", period))
    return where(entered, income - max_(partner - most, 0), income)


class childcare_grant_award_balance(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant annual award balance before charges"
    documentation = (
        "The 52-week award ceiling less the reduction for reported assessed "
        "dependants' income. Above the statutory upper income limit this is "
        "zero. From 2019, estimate dependants' income when neither an "
        "assessment nor childcare_grant_household_income is entered. An entered "
        "maintenance_loan_household_income limits the partner's income in that "
        "estimate. The household-income cutoff also applies whenever the "
        "assessment is missing. The reduction comes off the ceiling, as in the "
        "Student Finance England guide, and not off 85% of lower charges."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "childcare_grant_eligible_children"
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/45",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
        "https://www.practitioners.slc.co.uk/media/2156/sfe-grants-for-dependants-ay2627-v30.pdf#page=45",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.childcare_grant
        one_child = person.benunit("childcare_grant_eligible_children", period) == 1
        weekly_maximum = where(
            one_child, p.weekly_maximum.one_child, p.weekly_maximum.two_or_more_children
        )
        annual_maximum = weekly_maximum * WEEKS_IN_YEAR
        lower_limit = where(
            one_child,
            p.assessed_income.lower_limit.one_child,
            p.assessed_income.lower_limit.two_or_more_children,
        )
        upper_limit = where(
            one_child, p.income_limit.one_child, p.income_limit.two_or_more_children
        )
        income = person("childcare_grant_assessed_dependants_income", period)
        # Reg 47(2A)–(2B) applies from academic year 2019/20.
        if period.start.year >= 2019:
            estimate = (income < 0) & ~supplied_rows(
                person, "childcare_grant_household_income", period
            )
            if estimate.any():
                income = where(
                    estimate,
                    estimated_dependants_income(person, period, parameters),
                    income,
                )

        # Core stores currency inputs as float32. Recover whole pence before
        # comparing to the ceiling or subtracting two large amounts near it.
        income_pence = round_(income.astype("float64") * 100)
        excess_pence = max_(income_pence - round_(lower_limit * 100), 0)
        reduction_pence = excess_pence * p.assessed_income.reduction_rate
        balance_pence = max_(round_(annual_maximum * 100) - reduction_pence, 0)
        assessed_balance = where(
            income_pence <= round_(upper_limit * 100), balance_pence / 100, 0
        )
        return where(income >= 0, assessed_balance, annual_maximum)
