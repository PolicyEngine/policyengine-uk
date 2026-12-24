from policyengine_uk.model_api import *


class childcare_grant_award_balance(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant annual award balance before charges"
    documentation = (
        "The 52-week award ceiling less the reduction for dependants' income, "
        "then less any household contribution that is left after Adult "
        "Dependants' Grant. Above the statutory upper income limit this is "
        "zero. The dependants' income is the reported assessment, or "
        "childcare_grant_household_income where none is reported."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "childcare_grant_eligible_children"
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/45",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/103",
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
        assessed_income = person("childcare_grant_assessed_dependants_income", period)
        income = where(
            assessed_income >= 0,
            assessed_income,
            person("childcare_grant_household_income", period),
        )

        # Core stores currency inputs as float32. Recover whole pence before
        # comparing to the ceiling or subtracting two large amounts near it.
        income_pence = round_(income.astype("float64") * 100)
        excess_pence = max_(income_pence - round_(lower_limit * 100), 0)
        reduction_pence = excess_pence * p.assessed_income.reduction_rate
        balance_pence = max_(round_(annual_maximum * 100) - reduction_pence, 0)
        balance = where(
            income_pence <= round_(upper_limit * 100), balance_pence / 100, 0
        )

        # Reg 103: the contribution reduces Adult Dependants' Grant first.
        adult_dependants_grant_before_contribution = (
            person("adult_dependants_grant_eligible", period)
            * parameters(period).gov.dfe.adult_dependants_grant.maximum
        )
        remaining_contribution = max_(
            person("dependants_grants_contribution", period)
            - adult_dependants_grant_before_contribution,
            0,
        )
        return max_(balance - remaining_contribution, 0)
