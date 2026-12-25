from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.entries_for_one_year import entered_for
from policyengine_uk.utils.statutory_income import statutory_income_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input

MARRIAGE_ALLOWANCE_ENTRIES = (
    "makes_marriage_allowance_election",
    "marriage_allowance_relinquished",
    "marriage_allowance",
    "marriage_allowance_tax_reduction",
)


def refuse_entered_marriage_allowance(person, period, claims):
    """A couple that claims Married Couple's Allowance cannot use Marriage
    Allowance (ITA 2007 s. 55B(2)(d)). The model makes no election for it, but
    an entered one is used as it stands, so the couple would get both."""
    for name in MARRIAGE_ALLOWANCE_ENTRIES:
        entered = person.simulation.get_array(name, period)
        if entered is None or not is_supplied_input(person, name, period, entered):
            continue
        if (claims & person.benunit.any(entered > 0)).any():
            raise ValueError(
                "A couple with claims_married_couples_allowance also has an "
                f"entry in {name}. A couple that claims Married Couple's "
                "Allowance cannot use Marriage Allowance (Income Tax Act 2007 "
                "s. 55B(2)(d)): leave out one of the two."
            )


class married_couples_allowance_from_claim(Variable):
    value_type = float
    entity = Person
    label = "Married Couple's Allowance worked out from a claim"
    documentation = (
        "The amount on which the couple's tax reduction is worked out, for a "
        "couple that claims it (claims_married_couples_allowance) and in which "
        "one spouse or civil partner was born before 6 April 1935. The husband "
        "gets it if the couple married before 5 December 2005 and has not "
        "chosen the newer rules (married_couples_allowance_goes_to_husband). "
        "Otherwise the one with the higher net income gets it: income after "
        "pension contributions under a net pay arrangement and the other "
        "reliefs of ITA 2007 s. 24, such as gifts of shares to charity. If "
        "their net incomes are the same to the penny, the law gives it to "
        "neither until both sign an election that names one of them (s. "
        "46(2)(e) and (6)), "
        "so the model gives nothing: enter the amount in "
        "married_couples_allowance for the one named. It is nil for a couple "
        "with an amount other than nil entered there, which is used instead. "
        "The model does not reduce the allowance in the year of the marriage."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
    )
    unit = GBP

    def formula(person, period, parameters):
        claims = entered_for(person.benunit, "claims_married_couples_allowance", period)
        if not claims.any():
            # Nobody's income is needed.
            return person.empty_array()
        refuse_entered_marriage_allowance(person, period, claims)
        p = parameters(period).gov.hmrc.income_tax.allowances.married_couples_allowance
        spouse = person("is_marriage_allowance_spouse", period)
        born_early_enough = birth_day(person, period) <= p.latest_birth_date
        entered = person("married_couples_allowance", period) != 0
        qualifies = (
            claims
            & person.benunit.any(spouse & born_early_enough)
            & ~person.benunit.any(entered)
        )

        husband = spouse & person("is_male", period)
        goes_to_husband = entered_for(
            person.benunit, "married_couples_allowance_goes_to_husband", period
        ) & (person.benunit.sum(husband) == 1)
        net_income, adjusted_net_income = statutory_income_pence(
            person, period, parameters
        )
        # s. 46(2)(e): the recipient's net income exceeds their spouse's.
        least, most = net_income
        others_most = person.benunit.sum(spouse * most) - most
        higher_earner = spouse & (least > others_most)
        recipient = where(goes_to_husband, husband, higher_earner)

        income = adjusted_net_income.mean(axis=0) / 100
        excess_income = max_(income - p.income_limit, 0)
        amount = max_(p.maximum - p.reduction_rate * excess_income, p.minimum)
        return where(qualifies & recipient, amount, 0)
