from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import household_subset, release_branch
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
    # HMRC Gift Aid guidance 3.5.2: count the UK dividend credit once.
    # Step 5 already includes the tax covered by it in 2015-16.
    return max_(0, tax - max_(0, reductions))


def dividend_exposure(person, period, income_tax):
    """Gross dividends that could lose relief, those already taxed, and the
    allowances on interest at 0% that the law sets against dividends."""
    credit = income_tax.rates.dividend_tax_credit
    nothing = person.empty_array()
    if period.start.year != 2015 or not credit:
        return nothing, nothing, nothing
    sheltered = person("received_allowances_dividend_income", period)
    if not (sheltered > 0).any():
        return nothing, nothing, nothing
    withdrawn = add(
        person,
        period,
        [
            "personal_allowance",
            "blind_persons_allowance",
            "blind_persons_allowance_from_claim",
        ],
    )
    # Pay and interest take the remaining allowances before dividends, as in
    # the model's income tax. Trade losses stay deducted in net income.
    remaining = max_(0, income_tax_base(person, "allowances", period) - withdrawn)
    net_income = income_tax_base(person, "net_income", period)
    taxable = max_(0, net_income - remaining)
    dividends = income_tax_base(person, "taxable_dividend_income", period)
    already_taxed = max_(0, dividends - sheltered)
    exposed = max_(0, min_(dividends, taxable) - already_taxed)
    # ITA 2007 s. 25(2) asks for the greatest reduction in the liability under
    # s. 23, which doesn't know the dividend credit. So dividends at 10% come
    # before interest at 0%. Whoever has allowances on dividends has all pay
    # covered, and the starting rate for savings covers its full band.
    interest = max_(
        0, income_tax_base(person, "taxable_savings_interest_income", period)
    )
    at_nil = min_(interest, income_tax.rates.savings_starter_rate.allowance)
    misplaced = min_(at_nil, already_taxed)
    # Negative where a trading loss already took more than the other income: the
    # rest of the loss belongs on dividends too, before interest at 0%.
    before_nil = net_income - dividends - at_nil
    misplaced_after = min_(
        min_(at_nil, max_(0, remaining - before_nil)), exposed + already_taxed
    )
    return max_(0, exposed - misplaced_after), already_taxed, misplaced


def credit_from_withdrawal(
    rates, gross_gift, shortfall, exposed, already_taxed, misplaced
):
    """Stop withdrawing relief when the reclaim is covered (s. 423(4)).

    Setting the ``misplaced`` allowances against dividends lowers the tax
    before the credit, and the credit, by the same amount. So that much more
    has to be covered, and that much of the dividends brings no further credit.
    """
    scale = rates.dividends
    ordinary, upper, additional = scale.rates[:3]
    # Only people whose allowances reach dividends can gain credit. In the
    # model's order the income in charge is then all dividends; by law part of
    # it is interest at 0%, and the total is the same.
    basic_room = max_(0, scale.thresholds[1] + gross_gift - already_taxed)
    higher_room = max_(0, scale.thresholds[2] + gross_gift - already_taxed)
    shortfall = shortfall + misplaced * ordinary
    basic_tax = min_(shortfall, basic_room * ordinary)
    rest = shortfall - basic_tax
    upper_tax = min_(rest, (higher_room - basic_room) * upper)
    needed = basic_tax / ordinary + upper_tax / upper + (rest - upper_tax) / additional
    # ITTOIA 2005 s. 397(3) gives credit only on newly taxed dividends.
    credit = rates.dividend_tax_credit
    maximum = exposed * credit / (1 + credit)
    # At the ordinary rate the credit cancels the tax exactly, unless the
    # dividends also push capital gains into the higher rate.
    # Where the law gives less credit than the model's income tax already did,
    # that income tax stays.
    partial = max_(0, needed - misplaced) * credit / (1 + credit)
    return where(rest > 0, min_(maximum, partial), maximum)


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
            tax = section_425_tax(donor, period, income_tax)
            exposure = dividend_exposure(donor, period, income_tax)
            return tuple(donors.expand(values) for values in (tax, *exposure))
        finally:
            # Core keeps a removed branch until the outermost calculation ends.
            release_branch(source.branches.pop(name))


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
        "difference and leaves the allowances as they are. In 2015-16 it "
        "deducts the credit only on dividends needed at the successive "
        "dividend rates to cover the shortfall, up to the dividends exposed "
        "by the restriction (ITTOIA 2005 s. 397(3)). A donor with interest at "
        "0% gets no credit for dividends which the allowances on that interest "
        "would have covered by law (s. 25(2)); their income tax itself keeps "
        "the model's order, which can leave it up to £500 too low. For a donor "
        "with capital gains the credit can be too high, because the sum leaves "
        "out the gains that move to the higher rate. Section 423 gives no order "
        "between the personal allowance and the married couple's allowance; "
        "the personal allowance goes first here. Income tax here is "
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

    def formula(person, period, parameters, donors=True):
        # A comparison of allowance choices asks for some donors' charge only
        # (compared_gift_aid_charge). It is then nil for everyone else.
        income_tax = parameters(period).gov.hmrc.income_tax
        treated_as_deducted = income_tax.rates.uk.rates[0] * max_(
            0, person("gift_aid_grossed_up", period) * donors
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
        exposure = dividend_exposure(person, period, income_tax)
        if recalculate.any():
            revised = tax_without_relief_at_source(
                person, period, income_tax, at_source, recalculate
            )
            tax, *exposure = [
                where(recalculate, new, old)
                for new, old in zip(revised, (tax, *exposure))
            ]
        exposed, taxed, misplaced = exposure
        uncovered = max_(0, treated_as_deducted - tax)
        if not (uncovered > 0).any():
            return uncovered
        shortfall = max_(0, uncovered - max_(0, person("capital_gains_tax", period)))
        if not (exposed > 0).any():
            return shortfall
        credit = credit_from_withdrawal(
            income_tax.rates,
            person("gift_aid_grossed_up", period),
            shortfall,
            exposed,
            taxed,
            misplaced,
        )
        return max_(0, shortfall - credit)
