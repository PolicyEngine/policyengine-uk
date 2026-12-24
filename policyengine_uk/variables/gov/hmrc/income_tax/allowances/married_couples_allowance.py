from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_inputs import latest_entered_amount
from policyengine_uk.utils.dates import birth_day


class married_couples_allowance(Variable):
    value_type = float
    entity = Person
    label = "Married Couples' allowance for the year"
    documentation = (
        "The amount on which the couple's tax reduction is worked out, for a "
        "couple that claims it (claims_married_couples_allowance) and in which "
        "one spouse or civil partner was born before 6 April 1935. The husband "
        "gets it if the couple married before 5 December 2005, and otherwise "
        "the one with the higher income (the older, if their incomes are "
        "equal). Amounts can be entered instead, for example where the couple "
        "shares the minimum amount or transfers unused relief. The model does "
        "not reduce the allowance in the year of the marriage."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
    )
    unit = GBP

    def formula(person, period, parameters):
        claims = person.benunit("claims_married_couples_allowance", period)
        if not claims.any():
            # Core then carries an earlier year's entered amount forward, or
            # uses nil.
            return None
        p = parameters(period).gov.hmrc.income_tax.allowances.married_couples_allowance
        spouse = person("is_marriage_allowance_spouse", period)
        born_early_enough = birth_day(person, period) <= p.latest_birth_date
        couple_qualifies = person.benunit.any(spouse & born_early_enough)

        husband = spouse & person("is_male", period)
        goes_to_husband = person.benunit(
            "married_couples_allowance_goes_to_husband", period
        ) & (person.benunit.sum(husband) == 1)
        # The model's net_income is before pension relief. Net pay
        # contributions come off net income in law (FA 2004 s. 193).
        net_income = person("net_income", period) - person(
            "net_pay_pension_relief", period
        )
        higher_income = net_income == person.benunit.max(
            where(spouse, net_income, -np.inf)
        )
        candidate = spouse & higher_income
        higher_earner = candidate & (
            person.get_rank(person.benunit, -person("age", period), condition=candidate)
            == 0
        )
        recipient = where(goes_to_husband, husband, higher_earner)

        excess_income = max_(person("adjusted_net_income", period) - p.income_limit, 0)
        amount = max_(p.maximum - p.reduction_rate * excess_income, p.minimum)
        return where(
            claims,
            where(couple_qualifies & recipient, amount, 0),
            latest_entered_amount(person, "married_couples_allowance", period),
        )
