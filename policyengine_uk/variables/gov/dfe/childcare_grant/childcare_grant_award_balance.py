from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_rows


class childcare_grant_award_balance(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant annual award balance before charges"
    documentation = (
        "The 52-week award ceiling less the reduction for reported assessed "
        "dependants' income. Above the statutory upper income limit this is "
        "zero. From 2019, estimate dependants' income when neither an "
        "assessment nor household income is entered. The household-income "
        "cutoff also applies whenever the assessment is missing."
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
                    person("student_support_dependants_income", period),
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
