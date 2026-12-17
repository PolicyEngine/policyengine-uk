from policyengine_uk.model_api import *
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.utils.supplied_inputs import is_supplied_input

DECISION = (
    "PolicyEngine does not model PAYE codes, so which part of a person's "
    "income tax is payable on their earnings is a methodology choice "
    "(PolicyEngine/policyengine-uk#2019): earnings are treated as the top "
    "slice of the person's income. "
)

# Income tax here is before the winter fuel payment charge, as in every means
# test: the charge recovers a payment rather than taxing earnings, and it
# depends on Pension Credit, so deducting it would make the model circular.
PRE_CHARGE_TAX = "income_tax_before_winter_fuel_payment_charge"


def tax_without_earnings(person, period, parameters, *, employment_only=False):
    """Read the assessment for the means test, including any supplied tax."""
    name = (
        "pension_credit_income_tax_without_employment_income"
        if employment_only
        else "pension_credit_income_tax_without_earnings"
    )
    tax = person(name, period)
    if not is_supplied_input(person, name, period, tax):
        return tax

    # Core supplies a whole array, with zero for omitted people. Where the
    # family has no earnings to remove, its tax is known even if an entry
    # is missing or the assessment conflicts with the actual liability.
    sources = employed_earnings_sources(parameters, period) + ["self_employment_income"]
    earners = np.logical_or.reduce([person(source, period) != 0 for source in sources])
    return where(person.benunit.any(earners), tax, person(PRE_CHARGE_TAX, period))


def income_tax_with_inputs_zeroed(simulation, period, variables):
    """Each person's income tax before the winter fuel payment charge with
    every person's value of each of ``variables`` set to nil, on a branch
    that is dropped afterwards."""
    return person_variable_with_inputs_zeroed(
        simulation, period, variables, PRE_CHARGE_TAX
    )


def person_variable_with_inputs_zeroed(
    simulation, period, variables, output, *, person_mask=None
):
    """Each person's ``output`` with ``variables`` set to nil on a temporary
    branch, for the people in ``person_mask`` or for everyone if it is absent."""
    people = simulation.populations["person"]
    if person_mask is None:
        inputs = {variable: np.zeros(people.count) for variable in variables}
    else:
        inputs = {
            variable: where(person_mask, 0, people(variable, period))
            for variable in variables
        }
    return person_variable_with_inputs(simulation, period, inputs, output)


def person_variable_with_inputs(simulation, period, inputs, output, *, recalculate=()):
    """Evaluate a person variable or function on a branch with replaced inputs."""
    # Core uses the branch name in filenames when it spills arrays to disk.
    name = "means_test_adjusted_inputs"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        # Keep supplied inputs except the tax results the caller needs to
        # recalculate at the branch's income inputs.
        branch.drop_computed_arrays()
        for variable in recalculate:
            branch.delete_arrays(variable, period)
        people = branch.populations["person"]
        for variable, values in inputs.items():
            branch.set_input(variable, period, values)
        if callable(output):
            return output(people, period)
        return people(output, period)
    finally:
        del simulation.branches[name]


class pension_credit_income_tax_without_employment_income(Variable):
    value_type = float
    entity = Person
    label = "Income tax without employed earnings, for Pension Credit"
    documentation = (
        "The person's income tax before the winter fuel payment charge if "
        "nobody in the simulation had employed "
        "earnings: employment income and the statutory sick, maternity and "
        "paternity pay that SPC Regs 2002 reg. 17A(2) counts as earnings. " + DECISION
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        income_tax = person(PRE_CHARGE_TAX, period)
        sources = employed_earnings_sources(parameters, period)
        if not any((person(source, period) != 0).any() for source in sources):
            return income_tax
        return income_tax_with_inputs_zeroed(person.simulation, period, sources)


class pension_credit_income_tax_without_earnings(Variable):
    value_type = float
    entity = Person
    label = "Income tax without earnings, for Pension Credit"
    documentation = (
        "The person's income tax before the winter fuel payment charge if "
        "nobody in the simulation had employed "
        "earnings (employment income and statutory sick, maternity and "
        "paternity pay) or self-employment income. A household with wages "
        "but no trade keeps supplied tax without wages. Means tests use "
        "actual tax for a benefit unit with no earnings. For units with "
        "earnings, supply an assessment for everyone or omit it for everyone. "
        "Missing entries in a supplied array count as zero. " + DECISION
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        without_employment = tax_without_earnings(
            person, period, parameters, employment_only=True
        )
        self_employed = person("self_employment_income", period) != 0
        if not self_employed.any():
            return without_employment
        # The Child Benefit charge can move between members. Even across
        # benefit units, a shared Winter Fuel Payment can change a landlord's
        # property allowance election. Keep the whole household together.
        without_earnings = income_tax_with_inputs_zeroed(
            person.simulation,
            period,
            employed_earnings_sources(parameters, period) + ["self_employment_income"],
        )
        return where(
            person.household.any(self_employed), without_earnings, without_employment
        )


class pension_credit_employment_income_tax(Variable):
    value_type = float
    entity = BenUnit
    label = "Income tax on employed earnings, for Pension Credit"
    documentation = (
        "The income tax payable on the claimant's and partner's employed "
        "earnings (employment income and statutory sick, maternity and "
        "paternity pay), which SPC Regs 2002 reg. 17(10) disregards in their "
        "net amount: the fall in the claimant's and partner's income tax "
        "before the winter fuel payment charge "
        "without anyone's employed earnings, never negative. It includes any tax the "
        "earnings add on savings and dividends (a lost starting-rate band or "
        "personal savings allowance) and any effect of one partner's earnings "
        "on the other's tax (through the marriage allowance), so Pension "
        "Credit income does not change with either partner's earnings while "
        "the disregard covers them, provided the zero floor on net earnings "
        "does not limit the pension-contribution deduction. " + DECISION
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17A",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        added = person(PRE_CHARGE_TAX, period) - tax_without_earnings(
            person, period, parameters, employment_only=True
        )
        claimant_or_partner = person("is_claimant_or_partner", period)
        return max_(0, benunit.sum(added * claimant_or_partner))


class pension_credit_self_employment_income_tax(Variable):
    value_type = float
    entity = BenUnit
    label = "Income tax actually payable on self-employed profit, for Pension Credit"
    documentation = (
        "The income tax the claimant's and partner's self-employment income "
        "adds to their income tax before the winter fuel payment charge, "
        "beneath any employed earnings: the fall in "
        "their income tax without anyone's employed earnings when nobody has "
        "self-employment income either, never negative. Pension Credit income "
        "replaces it with the notional tax of the Computation of Earnings "
        "Regulations 1996 reg. 14 (SPC Regs 2002 reg. 17(11)). " + DECISION
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17"

    def formula(benunit, period, parameters):
        person = benunit.members
        added = tax_without_earnings(
            person, period, parameters, employment_only=True
        ) - tax_without_earnings(person, period, parameters)
        claimant_or_partner = person("is_claimant_or_partner", period)
        return max_(0, benunit.sum(added * claimant_or_partner))
