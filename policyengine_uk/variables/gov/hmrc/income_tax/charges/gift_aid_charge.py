from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import _release_branch, household_subset
from policyengine_uk.utils.income_tax import income_tax_base
from policyengine_uk.utils.income_tax_reductions import add_step_6_reductions

# Settled for the whole household before the comparison, and kept in it.
HELD = [
    "personal_allowance",
    "makes_marriage_allowance_election",
    "uses_property_allowance",
]


def section_425_tax(person, period, income_tax):
    """Step 5 tax less the Step 6 reductions that count (s. 425(3))."""
    step_6 = [
        name for name in income_tax.step_6_tax_reductions if name != "other_tax_credits"
    ]
    reductions = add_step_6_reductions(person, period, step_6) if step_6 else 0
    tax = person("income_tax_pre_charges", period)
    # HMRC Gift Aid guidance 3.5.2. Count the UK credit here only,
    # leaving the historical dividend tax approximation unchanged.
    if period.start.year == 2015:
        gross = income_tax_base(person, "taxable_dividend_income", period)
        taxable = max_(0, gross - person("received_allowances_dividend_income", period))
        tax = tax + taxable * 0.10
    return max_(0, tax - max_(0, reductions))


def may_fall_short(person, period):
    """False only where the charge is certain to be nil: the donor's tax, even
    with a contribution relieved at source off income, passes the tax treated as
    deducted by a penny or more. True for everyone where the charge is supplied
    or a reform replaces its formula."""
    simulation = person.simulation
    system = simulation.tax_benefit_system
    formula = system.get_variable("gift_aid_charge").get_formula(period)
    if (
        simulation.get_array("gift_aid_charge", period) is not None
        or formula is None
        or formula.__code__.co_filename != __file__
    ):
        return np.ones(person.count, dtype=bool)
    income_tax = system.parameters(period).gov.hmrc.income_tax
    treated_as_deducted = income_tax.rates.uk.rates[0] * person(
        "gift_aid_grossed_up", period
    )
    return treated_as_deducted > section_425_tax(person, period, income_tax) - 0.01


def tax_without_relief_at_source(person, period, income_tax, at_source, people):
    """The donors' tax with contributions relieved at source left in income.

    The provider claims that relief, so it is no deduction from income (FA 2004
    s. 192(1)). The model takes the contribution off income instead. Leave it in,
    on a branch that holds only the households of ``people``. The Personal
    Allowance keeps its value: the contribution does lower adjusted net income
    (ITA 2007 s. 58). The raised limits of s. 192(4) and (4A) need no place here:
    they apply only where non-savings income passes the basic rate limit, itself
    raised by the gift, and such a donor's tax always covers the gift.
    """
    simulation = person.simulation
    held = {name: person(name, period) for name in HELD}
    relief = person("pension_contributions_relief", period) - at_source
    with household_subset(simulation, "gift_aid_donors", people) as donors:
        source = donors.simulation
        name = "without_relief_at_source"
        while name in source.branches or name == source.branch_name:
            name += "_"
        branch = source.get_branch(name)
        try:
            for variable, values in {
                "personal_pension_contributions": np.zeros(person.count),
                "pension_contributions_relief": relief,
                **held,
            }.items():
                branch.set_input(variable, period, donors.take(values))
            donor = branch.populations["person"]
            # Removing contributions can change Carer's Allowance. Resolve
            # income here so its NI calculation does not sit under the tax
            # reductions and band calculations inside an election.
            donor("net_income", period)
            return donors.expand(section_425_tax(donor, period, income_tax))
        finally:
            # Core keeps a removed branch until the outermost calculation ends.
            _release_branch(source.branches.pop(name))


class gift_aid_charge(Variable):
    value_type = float
    entity = Person
    label = "Income Tax on Gift Aid donations that the donor's tax does not cover"
    documentation = (
        "A Gift Aid gift is treated as made after basic rate tax, which the "
        "charity reclaims (ITA 2007 s. 414(2)(a)). Where that tax is more than "
        "the donor's income tax and capital gains tax, the donor loses the "
        "personal, blind person's and married couple's allowances as far as "
        "needed to make them equal (s. 423), and any difference left is "
        "charged as income tax (s. 424). Together these bring the two taxes up "
        "to the tax treated as deducted, so this variable holds the whole "
        "difference and leaves the allowances as they are. Income tax here is "
        "the Step 5 tax less the Step 6 reductions, without Step 7 charges "
        "(s. 425). Section 425(4) ignores the reductions for maintenance and "
        "foreign tax. Section 29(4A) caps investment reductions collectively "
        "at Step 5 tax less the reclaim. The model excludes other_tax_credits "
        "because the input does not identify these amounts separately. This "
        "can understate a donor's liability. The model takes personal "
        "pension contributions off income in place of the relief given at "
        "source (FA 2004 s. 192), which doesn't lower the donor's own tax. So "
        "the charge compares the gift with the tax they would pay with the "
        "contribution left in income. Marriage Allowance and property "
        "allowance comparisons include the charge. UC estimates tax on "
        "profits exposed by allowance withdrawal. For employment, supply "
        "the actual tax deducted through payroll."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 414",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/414",
        ),
        dict(
            title="Income Tax Act 2007 s. 423",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/423",
        ),
        dict(
            title="Income Tax Act 2007 s. 424",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/424",
        ),
        dict(
            title="Income Tax Act 2007 s. 425",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/425",
        ),
    ]

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        treated_as_deducted = income_tax.rates.uk.rates[0] * max_(
            0, person("gift_aid_grossed_up", period)
        )
        if not (treated_as_deducted > 0).any():
            return person.empty_array()
        tax = section_425_tax(person, period, income_tax)
        # Taking a contribution off income never raises the tax, so only donors
        # whose tax falls short with it off can fall short without.
        at_source = min_(
            person("personal_pension_contributions", period),
            person("pension_contributions_relief", period),
        )
        recalculate = (at_source > 0) & (treated_as_deducted > tax)
        if recalculate.any():
            # Without any income before deductions, removing pension relief
            # cannot uncover taxable income. Use the pooled bases where applicable.
            has_income = person("net_income", period) > 0
            for component in income_tax.adjusted_net_income_components:
                has_income |= income_tax_base(person, component, period) > 0
            recalculate &= has_income
        if recalculate.any():
            tax = where(
                recalculate,
                tax_without_relief_at_source(
                    person, period, income_tax, at_source, recalculate
                ),
                tax,
            )
        uncovered = max_(0, treated_as_deducted - tax)
        if not (uncovered > 0).any():
            return uncovered
        return max_(0, uncovered - max_(0, person("capital_gains_tax", period)))
