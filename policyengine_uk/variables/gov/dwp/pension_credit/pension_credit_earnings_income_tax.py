from policyengine_uk.model_api import *
from policyengine_uk.utils.pension_credit import employed_earnings_sources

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


def income_tax_with_inputs_zeroed(simulation, period, variables):
    """Each person's income tax before the winter fuel payment charge with
    every person's value of each of ``variables`` set to nil, on a branch
    that is dropped afterwards."""
    return person_variable_with_inputs_zeroed(
        simulation, period, variables, PRE_CHARGE_TAX
    )


def person_variable_with_inputs_zeroed(simulation, period, variables, output):
    """Each person's ``output`` with every person's value of each of
    ``variables`` set to nil on a temporary branch."""
    count = simulation.populations["person"].count
    inputs = {variable: np.zeros(count) for variable in variables}
    return person_variable_with_inputs(simulation, period, inputs, output)


def person_variable_with_inputs(simulation, period, inputs, output, *, recalculate=()):
    """Read a person variable on a branch after replacing selected inputs."""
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
        return people(output, period)
    finally:
        del simulation.branches[name]


def tax_on_private_pension_share(
    person, period, share, zeroed, output, deductible, *, retained=None
):
    """Tax to remove from each person's deduction for a disregarded pension."""
    if not (share > 0).any():
        return np.zeros_like(share)

    simulation = person.simulation
    inputs = {variable: np.zeros(person.count) for variable in zeroed}
    if retained:
        inputs.update(retained)
    private_pension = person("private_pension_income", period)
    inputs["private_pension_income"] = private_pension
    # Supplied liability and subtotals still apply to the actual assessment.
    # Price the share from calculated tax on both branches, keeping the other
    # income and relief inputs the caller supplied.
    # A supplied adjusted_net_income also fixes net_income, which normally
    # aggregates the taxable components. Rebuild the base as well as the tax.
    recalculate = (
        "taxable_pension_income",
        "net_income_before_trade_loss_relief",
        "net_income",
        "adjusted_net_income",
        "non_savings_income_after_allowances",
        "earned_taxable_income",
        "earned_income_tax",
        "income_tax_pre_charges",
        PRE_CHARGE_TAX,
    )
    if output != PRE_CHARGE_TAX:
        recalculate += (output,)
    full_tax = person_variable_with_inputs(
        simulation, period, inputs, output, recalculate=recalculate
    )
    inputs["private_pension_income"] = private_pension - share
    reduced_tax = person_variable_with_inputs(
        simulation, period, inputs, output, recalculate=recalculate
    )
    # A share cannot use up another person's deduction. Keep signed changes
    # to either partner's own tax, for example through Marriage Allowance.
    return min_(full_tax - reduced_tax, max_(0, deductible))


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
        "paternity pay) or self-employment income. " + DECISION
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        without_employment = person(
            "pension_credit_income_tax_without_employment_income", period
        )
        if not (person("self_employment_income", period) != 0).any():
            return without_employment
        return income_tax_with_inputs_zeroed(
            person.simulation,
            period,
            employed_earnings_sources(parameters, period) + ["self_employment_income"],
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
        added = person(PRE_CHARGE_TAX, period) - person(
            "pension_credit_income_tax_without_employment_income", period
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
        added = person(
            "pension_credit_income_tax_without_employment_income", period
        ) - person("pension_credit_income_tax_without_earnings", period)
        claimant_or_partner = person("is_claimant_or_partner", period)
        return max_(0, benunit.sum(added * claimant_or_partner))
