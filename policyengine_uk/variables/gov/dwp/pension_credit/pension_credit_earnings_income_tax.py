import copy

from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import SHARED_CALCULATIONS, household_subset
from policyengine_uk.utils.income_tax import supplied_tax_input
from policyengine_uk.utils.legacy_means_test_tax import TAXED_BUT_NOT_COUNTED_BENEFITS
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.utils.shared_calculations import _key, shared_calculation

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
    # The assessment reads this too. Working it out here first keeps the
    # calculation from nesting one level deeper.
    person("legacy_means_test_uncounted_benefit_income_tax", period)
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


def supplement_households(person, period, inputs):
    """Select whole households so a change can move tax between partners."""
    benefits = [name for name in TAXED_BUT_NOT_COUNTED_BENEFITS if name not in inputs]
    if not benefits:
        return None
    paid = np.logical_or.reduce([person(name, period) != 0 for name in benefits])
    if not paid.any():
        return None
    return household_subset(person.simulation, "supplement_tax", paid)


def without_supplements(homes, period, inputs, output, recalculate=(PRE_CHARGE_TAX,)):
    """Remove only supplements not already set by the assessment."""
    zeros = np.zeros(homes.simulation.populations["person"].count)
    changed = dict.fromkeys(TAXED_BUT_NOT_COUNTED_BENEFITS, zeros)
    changed.update({key: homes.take(value) for key, value in inputs.items()})
    return person_variable_with_inputs(
        homes.simulation, period, changed, output, recalculate=recalculate
    )


def supplement_tax_change(person, period, output, tax=None):
    """A supplied liability does not identify the tax on a supplement."""
    selected = supplement_households(person, period, {})
    if selected is None:
        return person.empty_array()
    supplied = supplied_tax_input(person, PRE_CHARGE_TAX, period) is not None
    if not supplied and tax is None:
        tax = person(PRE_CHARGE_TAX, period)
    with selected as homes:
        if supplied:
            full = person_variable_with_inputs(
                homes.simulation, period, {}, output, recalculate=(PRE_CHARGE_TAX,)
            )
        else:
            full = homes.take(tax)
        return homes.expand(full - without_supplements(homes, period, {}, output))


def replace_selected(homes, original, replacement):
    """Keep the ordinary assessment outside the selected households."""
    if homes.person is None:
        return replacement
    result = original.copy()
    result[homes.person] = replacement
    return result


def limit_uncounted_benefit_tax(person, period, added):
    """Limit the tax these benefits add without pay to the tax they do add.

    Without pay they can also use up the starting rate for savings, or an
    allowance, that the pay uses up anyway. Counting that would make the pay
    seem to cause less tax, and so lower an award. Compare whole households,
    because Marriage Allowance and Step 7 charges move between people.
    """
    actual = person("legacy_means_test_uncounted_benefit_income_tax", period)
    household = person.household
    return where(household.sum(added) > household.sum(actual), actual, added)


def calculated_income_tax(
    person, period, inputs, output=PRE_CHARGE_TAX, recalculate=()
):
    """Price a changed tax base without inheriting a fixed liability, or a
    fixed value of the variables in ``recalculate``.

    The benefits that the legacy tests don't count add no more than they add to
    the actual tax. An ``output`` other than the tax comes without that limit.
    """
    recalculate = (PRE_CHARGE_TAX, *recalculate)
    tax = person_variable_with_inputs(
        person.simulation, period, inputs, output, recalculate=recalculate
    )
    if output != PRE_CHARGE_TAX or not inputs:
        return tax
    return adjusted_assessment(person, period, inputs, tax, recalculate)


def adjusted_assessment(person, period, inputs, tax, recalculate=(PRE_CHARGE_TAX,)):
    """Limit the supplement tax in a changed earnings or Part 2 assessment."""
    selected = supplement_households(person, period, inputs)
    if selected is None:
        return tax
    with selected as homes:
        reduced = without_supplements(
            homes, period, inputs, PRE_CHARGE_TAX, recalculate
        )
        without = replace_selected(homes, tax, reduced)
    return without + limit_uncounted_benefit_tax(person, period, tax - without)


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
    (see ``person_variable_with_inputs``)."""
    person = simulation.populations["person"]
    return calculated_income_tax(
        person, period, dict.fromkeys(variables, np.zeros(person.count))
    )


def person_variable_with_inputs_zeroed(
    simulation, period, variables, output, *, person_mask=None
):
    """Each person's ``output`` with ``variables`` set to nil on a branch, for
    the people in ``person_mask`` or for everyone if it is absent."""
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


def person_variable_with_inputs(
    simulation, period, inputs, output, *, recalculate=(), only_if_priced=False
):
    """Evaluate a person variable or function on a branch with replaced inputs.

    Inputs that remove all of a person's employed earnings also remove their
    Payroll Giving donation. Keep actual carer payments and supplements
    unless the caller replaces them. Otherwise removing earnings can create
    a taxable award that the person did not receive.

    ``recalculate`` names the variables to calculate from the replaced inputs
    even where the simulation holds an input for them. Formulas that replace
    the same inputs share one branch, unless a function given as ``output``
    changes the branch's inputs.
    """
    inputs = without_unpaid_payroll_giving(simulation, period, inputs)
    person = simulation.populations["person"]
    benefits = TAXED_BUT_NOT_COUNTED_BENEFITS
    # These two payments count as income. Only care hours or a reported
    # award can let lower earnings create an award. Entered amounts already
    # carry over to the branch even when neither is present.
    if (
        person("care_hours", period).any()
        or person("carers_allowance_reported", period).any()
    ):
        benefits = (*benefits, "carers_allowance", "carer_support_payment")
    inputs = {
        **{
            benefit: person(benefit, period)
            for benefit in benefits
            if benefit not in inputs
        },
        **inputs,
    }
    keep_choices = ()
    # A changed tax base also changes the assessments that Pension
    # Credit can read while pricing a property allowance election.
    if PRE_CHARGE_TAX in recalculate:
        recalculate = (*recalculate, NO_WAGES, NO_EARNINGS)
        keep_choices = ("uses_property_allowance",)
    if only_if_priced:
        # Use exactly the same replacements and choices as shared_calculation.
        # A name now in use would make it build a fresh branch.
        key = _key(simulation, period, inputs, recalculate, keep_choices)
        existing = getattr(simulation, SHARED_CALCULATIONS, {}).get(key)
        if (
            existing is None
            or existing.branch_name in simulation.branches
            or existing.get_array(PRE_CHARGE_TAX, period) is None
        ):
            return None
    with shared_calculation(
        simulation, period, inputs, recalculate, keep_choices
    ) as branch:
        people = branch.populations["person"]
        values = output(people, period) if callable(output) else people(output, period)
        # The branch keeps its own arrays for the next caller. A function can
        # return several.
        return copy.deepcopy(values)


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
        added = assessed_tax(person, period, parameters, NO_WAGES) - assessed_tax(
            person, period, parameters, NO_EARNINGS
        )
        claimant_or_partner = person("is_claimant_or_partner", period)
        return max_(0, benunit.sum(added * claimant_or_partner))
