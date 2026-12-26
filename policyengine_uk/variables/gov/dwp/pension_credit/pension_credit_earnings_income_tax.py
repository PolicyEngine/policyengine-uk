from policyengine_uk.model_api import *
from policyengine_uk.utils.compared_choices import (
    COUNTERFACTUAL,
    keep_compared_choice,
)
from policyengine_uk.utils.income_tax import (
    age_allowance_affects_profit_tax,
    extra_allowance_born_before_1938,
    supplied_tax_input,
)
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
NO_WAGES = "pension_credit_income_tax_without_employment_income"
NO_EARNINGS = "pension_credit_income_tax_without_earnings"

ASSESSMENT_GUIDANCE = (
    "Means tests use actual tax where nobody in the household has earnings. "
    "With wages but no trade, either assessment covers both calculations. "
    "If both are supplied, tax without earnings takes precedence because it "
    "directly assesses the residual income and there is no profit to tax. "
    "Supply each assessment for everyone in a household with earnings, "
    "including people without earnings, or omit it for the whole simulation. "
    "Missing entries in a supplied array count as zero. "
)


def earnings_sources(parameters, period, assessment):
    """The earnings removed for this assessment, for the whole household."""
    wages = employed_earnings_sources(parameters, period)
    return wages if assessment == NO_WAGES else wages + ["self_employment_income"]


def has_wages(person, period, parameters):
    sources = employed_earnings_sources(parameters, period)
    return np.logical_or.reduce([person(source, period) != 0 for source in sources])


def assessed_tax(person, period, parameters, assessment):
    """Read the requested assessment, resolving Core's supplied arrays by household."""
    tax = person(assessment, period)
    if supplied_tax_input(person, assessment, period) is None:
        return tax
    trade = person.household.any(person("self_employment_income", period) != 0)
    if assessment == NO_WAGES:
        residual = supplied_tax_input(person, NO_EARNINGS, period)
        if residual is not None:
            tax = where(trade, tax, residual)
    earnings = trade | person.household.any(has_wages(person, period, parameters))
    return where(earnings, tax, person(PRE_CHARGE_TAX, period))


def calculated_income_tax(person, period, inputs):
    """Price a changed tax base without inheriting a fixed liability."""
    return person_variable_with_inputs(
        person.simulation, period, inputs, PRE_CHARGE_TAX, recalculate=(PRE_CHARGE_TAX,)
    )


def employment_tax_change(person, period, parameters):
    """Each person's share of the tax caused by the household's wages."""
    change = person(PRE_CHARGE_TAX, period) - assessed_tax(
        person, period, parameters, NO_WAGES
    )
    # A partner without wages can still gain or lose a tax reduction.
    # Measure that effect directly. An omitted assessment is zero, but
    # the partner's pension tax is not a payroll deduction.
    if supplied_tax_input(person, NO_WAGES, period) is not None:
        supplied = True
    elif supplied_tax_input(person, NO_EARNINGS, period) is not None:
        supplied = ~person.household.any(person("self_employment_income", period) != 0)
    else:
        return change
    wages = has_wages(person, period, parameters)
    partner = supplied & ~wages
    if not partner.any():
        return change
    effect = person.empty_array()
    if (partner & person.household.any(wages)).any():
        without = dict.fromkeys(
            earnings_sources(parameters, period, NO_WAGES), np.zeros(person.count)
        )
        effect = calculated_income_tax(person, period, {}) - calculated_income_tax(
            person, period, without
        )
    return where(partner, min_(change, effect), change)


def income_tax_with_inputs_zeroed(simulation, period, variables):
    """Each person's income tax before the winter fuel payment charge with
    every person's value of each of ``variables`` set to nil, on a branch
    that is dropped afterwards."""
    person = simulation.populations["person"]
    return calculated_income_tax(
        person, period, dict.fromkeys(variables, np.zeros(person.count))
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


def without_unpaid_payroll_giving(simulation, period, inputs):
    """Remove the Payroll Giving donation of anyone the inputs leave without pay.

    An employer withholds the donation from pay (ITEPA 2003 s. 713), so it
    goes when every source of employed earnings goes. Left in place, it would
    come off other income, such as a company car benefit. Inputs that leave
    out a source of employed earnings, or set the donation, stay as they are.
    """
    sources = employed_earnings_sources(
        simulation.tax_benefit_system.parameters, period
    )
    if "payroll_giving" in inputs or not set(sources) <= set(inputs):
        return inputs
    donations = simulation.populations["person"]("payroll_giving", period)
    if not donations.any():
        return inputs
    unpaid = np.logical_and.reduce([inputs[source] == 0 for source in sources])
    return {**inputs, "payroll_giving": where(unpaid, 0, donations)}


def person_variable_with_inputs(simulation, period, inputs, output, *, recalculate=()):
    """Evaluate a person variable or function on a branch with replaced inputs.

    Inputs that remove all of a person's employed earnings also remove their
    Payroll Giving donation.
    """
    inputs = without_unpaid_payroll_giving(simulation, period, inputs)
    # Core uses the branch name in filenames when it spills arrays to disk.
    name = "means_test_adjusted_inputs"
    # Reusing an ancestor's name can hide a nearer override of the same input.
    visible = simulation._get_visible_branch_names()
    while name in simulation.branches or name in visible:
        name += "_"
    branch = simulation.get_branch(name)
    setattr(branch, COUNTERFACTUAL, True)
    try:
        if period.start.year == 2015 and not hasattr(
            simulation, "_age_allowance_available"
        ):
            people = simulation.populations["person"]
            parameters = simulation.tax_benefit_system.parameters
            branch._age_allowance_available = (
                extra_allowance_born_before_1938(people, period, parameters) > 0
            )
            # A change of earnings cannot create or undo an election.
            # This also fixes the tax left on the partner's pension for CTR.
            traders = people("self_employment_income", period) > 0
            if traders.any():
                traders &= age_allowance_affects_profit_tax(people, period, parameters)
            if traders.any():
                # -1 leaves unrelated families free to make their own choice.
                branch._age_allowance_election = np.where(
                    people.benunit.any(traders),
                    people("makes_marriage_allowance_election", period),
                    -1,
                )
        # Keep supplied inputs except the tax results the caller needs to
        # recalculate at the branch's income inputs.
        branch.drop_computed_arrays()
        # A changed tax base also changes the assessments that Pension
        # Credit can read while pricing a property allowance election.
        if PRE_CHARGE_TAX in recalculate:
            recalculate = (*recalculate, NO_WAGES, NO_EARNINGS)
            keep_compared_choice(branch, "uses_property_allowance")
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
        "paternity pay that SPC Regs 2002 reg. 17A(2) counts as earnings. "
        "Everyone keeps their self-employment income. " + ASSESSMENT_GUIDANCE + DECISION
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        income_tax = person(PRE_CHARGE_TAX, period)
        wages = person.household.any(has_wages(person, period, parameters))
        if not wages.any():
            return income_tax
        residual = supplied_tax_input(person, NO_EARNINGS, period)
        if residual is not None:
            trade = person.household.any(person("self_employment_income", period) != 0)
            income_tax = where(wages & ~trade, residual, income_tax)
            wages = wages & trade
            if not wages.any():
                return income_tax
        calculated = income_tax_with_inputs_zeroed(
            person.simulation, period, earnings_sources(parameters, period, NO_WAGES)
        )
        return where(wages, calculated, income_tax)


class pension_credit_income_tax_without_earnings(Variable):
    value_type = float
    entity = Person
    label = "Income tax without earnings, for Pension Credit"
    documentation = (
        "The person's income tax before the winter fuel payment charge if "
        "nobody in the simulation had employed "
        "earnings (employment income and statutory sick, maternity and "
        "paternity pay) or self-employment income. " + ASSESSMENT_GUIDANCE + DECISION
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        without_employment = assessed_tax(person, period, parameters, NO_WAGES)
        self_employed = person("self_employment_income", period) != 0
        if not self_employed.any():
            return without_employment
        # The Child Benefit charge can move between members. Even across
        # benefit units, a shared Winter Fuel Payment can change a landlord's
        # property allowance election. Keep the whole household together.
        without_earnings = income_tax_with_inputs_zeroed(
            person.simulation,
            period,
            earnings_sources(parameters, period, NO_EARNINGS),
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
        "without anyone's employed earnings, never negative. When using a "
        "supplied assessment for someone without wages, cap their share at "
        "the calculated change in their tax caused by other people's wages. "
        "The tax on earnings includes any tax the "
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
        added = employment_tax_change(person, period, parameters)
        claimant_or_partner = person("is_claimant_or_partner", period)
        return max_(0, benunit.sum(added * claimant_or_partner))


def counted_tax_on_profit(person, period, traders):
    """Remove profit without undoing the couple's Marriage Allowance election.

    Use counted tax on both sides. The giver's tax on a pension remains
    deductible under SPC reg 17(10)(a), but tax on excluded rent does not.
    """
    deduction = "legacy_means_test_deducted_income_tax"
    election = "makes_marriage_allowance_election"
    inputs = {election: person(election, period)}
    # Pay is the top slice. Measure the tax added by profit beneath it.
    parameters = person.simulation.tax_benefit_system.parameters
    wages = person.benunit.any(has_wages(person, period, parameters))
    before = person(deduction, period)
    if (wages & traders).any():
        for source in earnings_sources(parameters, period, NO_WAGES):
            inputs[source] = where(wages, 0, person(source, period))
        without_pay = person_variable_with_inputs(
            person.simulation, period, inputs, deduction
        )
        before = where(wages, without_pay, before)
    other = person_variable_with_inputs(
        person.simulation,
        period,
        {
            "self_employment_income": where(
                traders, 0, person("self_employment_income", period)
            ),
            **inputs,
        },
        deduction,
    )
    return before - other


class pension_credit_self_employment_income_tax(Variable):
    value_type = float
    entity = BenUnit
    label = "Income tax actually payable on self-employed profit, for Pension Credit"
    documentation = (
        "The income tax the claimant's and partner's self-employment income "
        "adds to their income tax before the winter fuel payment charge, "
        "beneath any employed earnings: the fall in "
        "their income tax without anyone's employed earnings when nobody has "
        "self-employment income either, never negative. For a 2015-16 age "
        "allowance election, compare counted tax with and without profit "
        "while keeping the election fixed. Pension Credit income "
        "replaces it with the notional tax of the Computation of Earnings "
        "Regulations 1996 reg. 14 (SPC Regs 2002 reg. 17(11)). " + DECISION
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17"

    def formula(benunit, period, parameters):
        person = benunit.members
        added = assessed_tax(person, period, parameters, NO_WAGES) - assessed_tax(
            person, period, parameters, NO_EARNINGS
        )
        claimant_or_partner = person("is_claimant_or_partner", period)
        if period.start.year == 2015:
            traders = claimant_or_partner & (
                person("self_employment_income", period) > 0
            )
            affected = benunit.any(
                traders & age_allowance_affects_profit_tax(person, period, parameters)
            ) & benunit.any(
                claimant_or_partner
                & person("makes_marriage_allowance_election", period)
            )
            if (
                affected.any()
                and supplied_tax_input(
                    person, "legacy_means_test_deducted_income_tax", period
                )
                is None
            ):
                added = where(
                    benunit.project(affected),
                    counted_tax_on_profit(person, period, traders),
                    added,
                )
        return max_(0, benunit.sum(added * claimant_or_partner))
