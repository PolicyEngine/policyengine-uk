from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import statutory_marriage_allowance_value
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class would_claim_marriage_allowance(Variable):
    label = "Would claim Marriage Allowance"
    documentation = (
        "Whether this person would claim Marriage Allowance from their spouse "
        "or civil partner's election when it lowers the couple's income tax. "
        "Generated stochastically in the dataset using take-up rates. A "
        "couple elects only in a direction whose gaining spouse has this "
        "true (makes_marriage_allowance_election), so a couple whose "
        "election would lower their tax in either direction claims if "
        "either spouse's value is true."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool

    # No formula - when in dataset, OpenFisca uses dataset value automatically
    # For policy calculator (non-dataset), defaults to True
    default_value = True


class marriage_allowance(Variable):
    value_type = float
    entity = Person
    label = "Marriage Allowance received"
    documentation = (
        "The transferable amount this person's spouse or civil partner gives "
        "up under a Marriage Allowance election. This person's tax reduction "
        "at Step 6 is the appropriate percentage of it "
        "(marriage_allowance_tax_reduction); "
        "the allowance itself does not come off their taxable income."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 55B",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
        ),
        dict(
            title="Income Tax Act 2007 s. 55C",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55C",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        amount = statutory_marriage_allowance_value(
            person, "marriage_allowance_if_income_conditions_met", period
        )
        if not amount.any():
            return amount
        name = "makes_marriage_allowance_election"
        election = person(name, period)
        if is_supplied_input(person, name, period, election):
            return amount
        return amount * person("meets_marriage_allowance_income_conditions", period)
