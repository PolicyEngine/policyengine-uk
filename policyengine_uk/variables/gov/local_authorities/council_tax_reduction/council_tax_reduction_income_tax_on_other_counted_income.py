from functools import partial

from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_tax import (
    CPS_SPLIT_ELECTION,
    cps_full_transfer_mask,
    income_tax_base_name,
    supplied_tax_input,
)
from policyengine_uk.utils.legacy_means_test_tax import (
    TAXED_BUT_NOT_COUNTED_BENEFITS,
    tax_on_counted_income_from_withdrawn_allowance,
)
from policyengine_uk.utils.part_2_capital import PART_2_OTHER_SOURCES, ctr_part_2_income
from policyengine_uk.utils.part_2_tax import (
    TAX_BASES_AND_LIABILITY,
    calculated_tax,
    retained_receipts,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    NO_EARNINGS,
    NO_WAGES,
    PRE_CHARGE_TAX,
    adjusted_assessment,
    assessed_tax,
    calculated_income_tax,
    earnings_sources,
    has_wages,
    person_variable_with_inputs,
)

# Taxed income that council_tax_reduction_applicable_income leaves out on the
# pensioner schemes' general route: Carer's Allowance Supplement and the
# Scottish Carer Supplement (SSI 2012/319 reg 27(1)(j)(xxi) and (xxib)),
# benefits in kind (no
# scheme counts a payment in kind as earnings), and income from capital:
# savings interest, other investment income, dividends and the profits of a
# property business (property_income), such as rent from a property the
# applicant doesn't live in.
#
# The pensioner means test counts reported Part 2 capital income when the
# capital totals more than £10,000 (SSI 2012/319 Sch 3 paras 21 and 22;
# SI 2012/2885 Sch 5 paras 22 and 23; WSI 2013/3029 Sch 4 paras 22 and 23).
# SI 2012/2885 Sch 1 para 17(13), WSI 2013/3029 Sch 1 para 11(13) and
# SSI 2012/319 reg 31(12) disregard tax payable on income taken into
# account. Keep only the counted Part 2 amounts in their original sources
# so that the tax calculation applies the appropriate rates and allowances.
# All English pensioner claims use the prescribed scheme in this model.
#
# ITTOIA 2005 ss 783BD–783BF use gross property receipts. Where gross
# rent is known, retained_receipts allocates it and shared expenses in
# proportion to retained profit. Rent-a-room receipts remain separate.
PENSIONER_UNCOUNTED_INCOME = [
    *TAXED_BUT_NOT_COUNTED_BENEFITS,
    "benefits_in_kind",
    "overseas_property_income",
    *(source for source in PART_2_OTHER_SOURCES if source != "miscellaneous_income"),
]

# The Step 7 charges of ITA 2007 s. 23 that income_tax_charges holds,
# other than the winter fuel payment charge
# (gov.hmrc.income_tax.step_7_additional_tax: the High Income Child
# Benefit Charge and the pension annual allowance charge). Neither falls
# on income the pensioner schemes count: through the first, HMRC
# recovers Child Benefit, which council_tax_reduction_applicable_income
# leaves out on the pensioner route, and the second falls on pension
# contributions.
STEP_7_CHARGES = ["income_tax_charges"]


def pensioner_assessments(benunit, period, parameters, members):
    """Choose the same residual tax base for the claim and each disregard."""
    person = benunit.members
    trade = person("self_employment_income", period) != 0
    # When only wages enter the claim, the wage deduction already leaves
    # tax without wages. Otherwise start from tax without all earnings.
    # Without household trade the two assessments coincide.
    wages_only = (
        benunit.any(members & has_wages(person, period, parameters))
        & ~benunit.any(members & trade)
        & benunit.any(person.household.any(trade))
    )
    if not wages_only.any():
        return ((NO_EARNINGS, ~wages_only),)
    return ((NO_EARNINGS, ~wages_only), (NO_WAGES, wages_only))


def step_7_charges(person, period):
    """The Step 7 charges that are not tax on income the schemes count."""
    return add(person, period, STEP_7_CHARGES)


def tax_and_available_amount(person, period):
    """Liability before and after excluding Step 7 charges."""
    tax = person(PRE_CHARGE_TAX, period)
    return tax, max_(0, tax - step_7_charges(person, period))


def ctr_reliefs(person, period):
    """Additional choices held for CTR, including the recipient under ITA s.46."""
    reliefs = {
        name: person(name, period)
        for name in (
            "married_couples_allowance_from_claim",
            "marriage_allowance_reduction_at_stake",
        )
    }
    # The same under the CPS reforms: the Personal Allowance one spouse passes to
    # the other, and the couple's choice to split their income, which comes with
    # pooled tax bases.
    if cps_full_transfer_mask(person, period) is not None:
        transfer = "cps_personal_allowance_transfer"
        reliefs[transfer] = person(transfer, period)
    if income_tax_base_name(person, "net_income") != "net_income":
        reliefs[CPS_SPLIT_ELECTION] = person(CPS_SPLIT_ELECTION, period)
    return reliefs


def assessment_and_available_tax(person, period, inputs, price, cached=None):
    """An assessment as ``price`` gives it and the same without Step 7 charges.

    ``price`` limits the tax on the carers' supplements that the schemes leave
    out, so the tax without the charges has to have the same limit."""
    if cached is None:
        cached = price(person, period, inputs, tax_and_available_amount)
    tax, without_charges = cached
    bases = TAX_BASES_AND_LIABILITY if price is calculated_tax else (PRE_CHARGE_TAX,)
    assessed = adjusted_assessment(person, period, inputs, tax, bases)
    return assessed, max_(0, without_charges + assessed - tax)


def in_households_of(person, people, name, function, amounts, *arguments, cached=None):
    """``function`` for the households of ``people``, and nil for everyone else.

    Each comparison works out income tax again, and only some households need
    one. ``amounts`` holds a figure for each person under each name, and
    ``function`` gets those of its own people."""
    with household_subset(person.simulation, name, people) as homes:
        those = homes.simulation.populations["person"]
        taken = {key: homes.take(values) for key, values in amounts.items()}
        if cached is not None:
            local = tuple(homes.take(value) for value in cached)
            arguments = (*arguments, local)
        result = function(those, taken, *arguments)
        if isinstance(result, tuple):
            return tuple(homes.expand(value) for value in result)
        return homes.expand(result)


def tax_on_uncounted_income(
    person, receipts, period, parameters, assessment, price, cached=None
):
    """Return both the excluded tax and the uncapped price beside pay."""
    earnings = dict.fromkeys(
        earnings_sources(parameters, period, assessment), np.zeros(person.count)
    )
    tax, without_charges = assessment_and_available_tax(
        person, period, earnings, price, cached
    )
    held = receipts.pop("held", None)
    if held is None:
        inputs = pensioner_income_tax_inputs(
            person,
            period,
            parameters,
            receipts,
            assessment,
            ctr_reliefs(person, period),
        )
        held = calculated_tax(person, period, inputs, keep_reliefs=True, assess=price)
    # When wages and pensions are all counted, the assessment without
    # wages cancels the one subtracted in employment_tax_change. Capping
    # each spouse separately would lose tax if the election changed.
    unit = person.simulation.populations["benunit"]
    # Removing trade can itself create an allowance. Without wages the
    # actual liability is the ceiling, even when no rent was excluded.
    trade_only = unit.any(person("self_employment_income", period) != 0) & ~unit.any(
        has_wages(person, period, parameters)
    )
    if trade_only.any():
        _, available = tax_and_available_amount(person, period)
        without_charges = where(unit.project(trade_only), available, without_charges)
    charge_only = unit.any(step_7_charges(person, period) != 0) & ~unit.any(
        np.logical_or.reduce(
            [
                person(name, period) != 0
                for name in (
                    *PENSIONER_UNCOUNTED_INCOME,
                    "part_2_capital_income",
                    "self_employment_income",
                )
            ]
        )
    )
    kept = where(
        unit.project(charge_only), without_charges, min_(held, without_charges)
    )
    return tax - kept, held


def ordinary_excluded_tax(person, amounts, period, parameters, assessment):
    """Working-age rows retain no reliefs. Rebuild a supplied assessment."""
    full = amounts.get("base")
    if full is None:
        earnings = dict.fromkeys(
            earnings_sources(parameters, period, assessment), np.zeros(person.count)
        )
        full = calculated_income_tax(person, period, earnings)
    inputs = pensioner_income_tax_inputs(person, period, parameters, {}, assessment, {})
    return full - calculated_income_tax(person, period, inputs)


def _charges_without_pay(person, period, parameters, recalculate=()):
    """The Step 7 charges if nobody in the simulation had wages."""
    sources = earnings_sources(parameters, period, NO_WAGES)
    inputs = dict.fromkeys(sources, np.zeros(person.count))
    if recalculate:
        # FA 2004 s.227 uses income after the person's actual allowances.
        return calculated_tax(
            person,
            period,
            inputs,
            step_7_charges,
            keep_reliefs=True,
            assess=partial(calculated_income_tax, recalculate=recalculate),
        )
    return calculated_income_tax(
        person,
        period,
        inputs,
        step_7_charges,
        recalculate,
    )


def entered_charges_without_pay(benunit, period, parameters, members):
    """The part of an entered charge that would be due without the pay, and what
    to add to the tax on the pay for the rest of it.

    An entered charge stays the same when the pay is left out, so the comparison
    alone would put all of it outside the tax on the pay. Work the charges out
    with and without the pay instead. An entered charge above the calculated one
    keeps the excess, which the pay does not explain, outside the tax on the pay.
    One below it is due without the pay up to the amount calculated without it.

    A calculated annual charge can also change when removing wages creates
    an election. Compare it on the same basis as an entered charge.
    """
    person = benunit.members
    names = (
        *STEP_7_CHARGES,
        *parameters(period).gov.hmrc.income_tax.step_7_additional_tax,
    )
    if (
        all(supplied_tax_input(person, name, period) is None for name in names)
        and not (person("personal_pension_contributions_tax", period) > 0).any()
    ):
        return None

    def total(values):
        return benunit.sum(np.asarray(values, dtype=float) * members)

    charges = total(step_7_charges(person, period))
    with_pay = total(calculated_income_tax(person, period, {}, step_7_charges, names))
    without_pay = total(_charges_without_pay(person, period, parameters, names))
    due_without_pay = max_(
        0,
        where(
            with_pay >= without_pay,
            min_(charges, without_pay + max_(0, charges - with_pay)),
            # Leaving out the pay raises the charges.
            without_pay + charges - with_pay,
        ),
    )
    # A supplied assessment without earnings already says what is due then.
    if any(
        supplied_tax_input(person, name, period) is not None
        for name in (NO_WAGES, NO_EARNINGS)
    ):
        return due_without_pay, np.zeros_like(charges)
    inherited = total(_charges_without_pay(person, period, parameters))
    return due_without_pay, inherited - due_without_pay


def _holding_reliefs_matters(
    person,
    period,
    parameters,
    claims,
    counted,
    members,
    tagged,
    held,
    pension_disregard,
):
    """Whose tax on other counted income changes because the reliefs are held,
    with or without the pension share that is left out."""
    changed = np.zeros(person.count, dtype=bool)
    benunit = person.simulation.populations["benunit"]
    for assessment, those in pensioner_assessments(
        benunit, period, parameters, members
    ):
        for selected, receipts, price in (
            (claims & those & tagged, counted, calculated_tax),
            (claims & those & ~tagged, {}, calculated_income_tax),
        ):
            if not selected.any():
                continue
            inputs = pensioner_income_tax_inputs(
                person, period, parameters, receipts, assessment, {}
            )
            free = price(person, period, inputs)
            # Half a penny, so that 32-bit rounding is no change.
            changed |= benunit.project(selected) & (np.abs(held - free) > 0.005)
            shared = selected & benunit.any(members & (pension_disregard > 0))
            if not shared.any():
                continue
            # Only without the share can another election become worthwhile.
            pension = {
                "private_pension_income": person("private_pension_income", period)
                - pension_disregard
            }
            free = price(person, period, {**inputs, **pension})
            kept = pensioner_income_tax_inputs(
                person,
                period,
                parameters,
                receipts,
                assessment,
                ctr_reliefs(person, period),
            )
            less = calculated_tax(
                person, period, {**kept, **pension}, keep_reliefs=True, assess=price
            )
            changed |= benunit.project(shared) & (np.abs(less - free) > 0.005)
    return benunit.any(changed & members)


def _has_pay_beside_uncounted_income(benunit, period, parameters):
    """The pensioner claims with wages and income that the scheme leaves out."""
    person = benunit.members
    members = person("is_council_tax_reduction_applicant_or_partner", period)
    uncounted = np.logical_or.reduce(
        [
            person(name, period) != 0
            for name in (*PENSIONER_UNCOUNTED_INCOME, "part_2_capital_income")
        ]
    )
    return (
        benunit("council_tax_reduction_pensioner", period)
        & benunit.any(members & has_wages(person, period, parameters))
        & benunit.any(members & uncounted)
    )


def tax_on_pay_and_counted_income(benunit, period, parameters):
    """The applicant's and partner's tax with only the uncounted income left
    out: pay stays, and so do the reliefs they have. Without Step 7 charges, and
    without a trade, which bears notional tax in the deduction instead.

    The deduction adds the tax on pay, taken with the uncounted income there, to
    the tax on the rest, taken with neither. An allowance or a reduction that
    the uncounted income uses up in the first part is then missing from both, so
    the sum can be more than the tax on the income that counts. It can also be
    less, where a couple's Marriage Allowance would change without the pay.

    Where holding the reliefs changes the tax on the rest, or would once a
    share of a private pension is left out, the deduction is this amount, and
    the part of a Step 7 charge that the pay brings in.
    Elsewhere the two parts follow the decision that pay is the top slice of a
    person's income, uncounted income included, as in the other means tests.
    There, and without pay or uncounted income, the limit is infinite.

    Tax supplied above the calculated tax counts as tax on the pay, as in
    ``employment_tax_change``, and so does a supplied assessment of the tax
    without earnings that is below the calculated one.
    """
    applies = _has_pay_beside_uncounted_income(benunit, period, parameters)
    if not applies.any():
        return np.full(benunit.count, np.inf)

    def limits(people, amounts):
        units = people.simulation.populations["benunit"]
        return units.project(_limit_beside_pay(units, period, parameters, **amounts))

    counted, pension_disregard = ctr_part_2_income(benunit, period)
    limit = in_households_of(
        benunit.members,
        benunit.project(applies),
        "council_tax_reduction_pay",
        limits,
        {
            "pension_disregard": pension_disregard,
            "held": benunit.members(
                "council_tax_reduction_tax_with_held_reliefs", period
            ),
            **counted,
        },
    )
    return where(applies, benunit.value_from_first_person(limit), np.inf)


def _limit_beside_pay(benunit, period, parameters, pension_disregard, held, **counted):
    """``tax_on_pay_and_counted_income`` for the households in ``benunit``."""
    person = benunit.members
    members = person("is_council_tax_reduction_applicant_or_partner", period)
    limit = np.full(benunit.count, np.inf)
    applies = _has_pay_beside_uncounted_income(benunit, period, parameters)
    tagged = benunit.any(members & (person("part_2_capital_income", period) > 0))
    applies = applies & _holding_reliefs_matters(
        person,
        period,
        parameters,
        applies,
        counted,
        members,
        tagged,
        held,
        pension_disregard,
    )
    if not applies.any():
        return limit

    def total(values):
        return benunit.sum(values * members)

    tax = total(person(PRE_CHARGE_TAX, period))
    excess = 0
    if any(
        supplied_tax_input(person, name, period) is not None
        for name in (NO_WAGES, NO_EARNINGS)
    ):
        no_pay = dict.fromkeys(
            earnings_sources(parameters, period, NO_WAGES), np.zeros(person.count)
        )
        excess = max_(
            0,
            total(
                calculated_income_tax(person, period, no_pay)
                - assessed_tax(person, period, parameters, NO_WAGES)
            ),
        )
    for selected, receipts, price in (
        (applies & tagged, counted, calculated_tax),
        (applies & ~tagged, {}, calculated_income_tax),
    ):
        if not selected.any():
            continue
        # With no assessment to replace, the unchanged calculation already
        # keeps every intermediate input, including any entered reliefs.
        if price is calculated_income_tax and all(
            supplied_tax_input(person, name, period) is None
            for name in (PRE_CHARGE_TAX, NO_WAGES, NO_EARNINGS)
        ):
            whole, without_charges = tax_and_available_amount(person, period)
        else:
            whole, without_charges = price(person, period, {}, tax_and_available_amount)
        inputs = pensioner_income_tax_inputs(
            person, period, parameters, receipts, None, ctr_reliefs(person, period)
        )
        # The schemes take notional tax off a trade, not the tax it bears.
        profit = person("self_employment_income", period)
        trades = benunit.project(benunit.any(members & (profit != 0)))
        inputs["self_employment_income"] = where(trades, 0, profit)
        if (pension_disregard > 0).any():
            inputs["private_pension_income"] = (
                person("private_pension_income", period) - pension_disregard
            )
        # Only a change in the reliefs calls for another assessment with
        # pay restored. Keep the whole household for a couple's elections.
        with_pay = in_households_of(
            person,
            benunit.project(selected),
            "council_tax_reduction_pay_limit",
            lambda people, amounts: calculated_tax(
                people, period, amounts, keep_reliefs=True, assess=price
            ),
            inputs,
        )
        kept = min_(with_pay, without_charges)
        limit = where(
            selected, total(kept) + excess + max_(0, tax - total(whole)), limit
        )
    return limit


def tax_less_charges_left_out(
    benunit, period, parameters, members, tax, deduction, entered=None, limit=np.inf
):
    """The applicant's and partner's tax, less the Step 7 charges that the
    pensioner deduction leaves out.

    The tax on pay includes any part of a charge that the pay brings in. The
    deduction leaves out the charge they would pay without the pay, up to the
    charge they do pay. ``entered`` is that charge where one is an input.

    ``limit`` (see ``tax_on_pay_and_counted_income``) has no charges in it. It
    goes up by the part of the charges that the pay brings in.
    """
    person = benunit.members
    charges = max_(0, benunit.sum(step_7_charges(person, period) * members))
    without_charges = min_(tax - charges, limit)
    if not ((charges > 0) & (deduction > without_charges)).any():
        return max_(0, without_charges)
    without_pay = entered
    if (
        entered is None
        and all(
            supplied_tax_input(person, name, period) is None
            for name in (PRE_CHARGE_TAX, NO_WAGES, NO_EARNINGS)
        )
        and has_wages(person, period, parameters).any()
    ):
        # The tax on pay already priced these inputs on the parent.
        without_pay = benunit.sum(
            _charges_without_pay(person, period, parameters) * members
        )
    elif entered is None:
        # Elsewhere the deduction is within the limit with or without them.
        concerned = benunit.project((charges > 0) & (deduction > without_charges))
        due = in_households_of(
            person,
            concerned,
            "council_tax_reduction_charges",
            lambda those, _: _charges_without_pay(those, period, parameters),
            {},
        )
        without_pay = benunit.sum(due * members)
    left_out = min_(charges, max_(0, without_pay))
    return max_(0, min_(tax - left_out, limit + charges - left_out))


def pensioner_income_tax_inputs(
    person, period, parameters, counted, assessment, reliefs
):
    """Keep the same receipts and reliefs when pricing the pension disregard.

    Without ``reliefs``, they are worked out again. Without an ``assessment``,
    the earnings stay."""
    excluded = (
        (earnings_sources(parameters, period, assessment) if assessment else [])
        + PENSIONER_UNCOUNTED_INCOME
        + STEP_7_CHARGES
    )
    inputs = dict.fromkeys(excluded, np.zeros(person.count))
    inputs.update(retained_receipts(person, period, counted))
    if counted:
        # Only the trust share can be excluded. Keep the rest in its
        # original tax base, where the trading allowance can still apply.
        inputs["miscellaneous_income"] = (
            person("legacy_benefits_miscellaneous_income", period)
            + counted["miscellaneous_income"]
        )
    inputs.update(reliefs)
    return inputs


def _comparison_rows(person, period, parameters, members):
    benunit = person.simulation.populations["benunit"]
    sources = PENSIONER_UNCOUNTED_INCOME + STEP_7_CHARGES + ["part_2_capital_income"]
    has_source = members & np.logical_or.reduce(
        [person(variable, period) != 0 for variable in sources]
    )
    # Removing another member's earnings can also move a Step 7
    # charge onto the applicant. Compare the whole benefit unit.
    wages = has_wages(person, period, parameters)
    trade = person("self_employment_income", period) != 0
    earns = wages | trade
    reprice = benunit.project(benunit.any(has_source | (~members & earns)))
    pensioner = benunit.project(benunit("council_tax_reduction_pensioner", period))
    reprice = reprice | pensioner & benunit.project(
        benunit.any(members & trade) & ~benunit.any(wages)
    )
    tagged = pensioner & benunit.project(
        benunit.any(members & (person("part_2_capital_income", period) > 0))
    )
    return reprice, pensioner, tagged


HELD = "council_tax_reduction_tax_with_held_reliefs"
OTHER = "council_tax_reduction_income_tax_on_other_counted_income"


class council_tax_reduction_tax_with_held_reliefs(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Tax on other counted income before the pensioner tax ceiling"
    documentation = (
        "Tax without earnings or excluded income, holding reliefs at their "
        "actual values. The comparison beside pay needs this amount "
        "before the ceiling or any adjustment for a supplied assessment. A trade "
        "of somebody else in the home stays in. It is nil where a pensioner's "
        "scheme leaves nothing out and the couple have no trade."
    )
    reference = [
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/31",
    ]

    def formula(person, period, parameters):
        return other_income_taxes(person, period, parameters, HELD)


class council_tax_reduction_income_tax_on_other_counted_income(Variable):
    value_type = float
    entity = Person
    label = "Income tax on the other income a pensioner Council Tax Reduction counts"
    documentation = (
        "The person's income tax before the winter fuel payment charge if "
        "nobody had wages or trade. When the applicant and partner have "
        "wages but no trade, start from the same assessment without wages "
        "used to calculate the tax on those wages. In each case "
        "deduct the difference between calculated taxes with and without "
        "the excluded sources from the assessment for those same earnings. "
        "The excluded sources include Carer's Allowance Supplement, the "
        "Scottish Carer Supplement, benefits in kind, "
        "savings interest, other investment income, dividends and the profits "
        "of a property business (property_income), with the finance-cost "
        "reduction that goes with them. On the pensioner general route, the "
        "formula retains the counted share of each Part 2 receipt in its "
        "original source above £10,000 of combined Part 2 capital. It keeps "
        "miscellaneous income outside Part 2 at any capital value. It excludes "
        "any separate disregard from those shares in matching order, then "
        "from the tagged pension. England Sch 1 para 17(13), Wales Sch 1 "
        "para 11(13) and Scotland reg 31(12) require tax on income taken "
        "into account to be disregarded. They leave the order open. By "
        "convention counted receipts use each source's allowances first. "
        "The model allocates known gross rent and shared expenses in "
        "proportion to retained property profit. "
        "The benefit unit's tax deduction removes "
        "tax on a disregarded private-pension share separately. Leaving out "
        "income preserves the actual Personal Allowance, Marriage Allowance, "
        "Married Couple's Allowance and the total income that tapers the "
        "Pension Tax Allowance. Under the CPS reforms it also keeps the Personal "
        "Allowance passed between spouses and their choice to split income. "
        "The savings allowance still follows the income "
        "that is left. Nor can the tax on the rest exceed the tax without "
        "those earnings, so a finance-cost reduction that goes with the "
        "property income does not raise it. The formula "
        "leaves out the Step 7 charges of ITA 2007 s. 23 that "
        "income_tax_charges holds, the High Income Child Benefit Charge and "
        "the pension annual allowance charge: through the first, HMRC "
        "recovers Child Benefit, which the pensioner schemes do not count, "
        "and the second falls on pension contributions, so the formula "
        "treats neither as tax payable on income taken into account. This is "
        "the tax on the rest of the income the pensioner schemes count, with "
        "the uncounted income above it. The formula adds the tax that a Gift Aid "
        "shortfall brings back on counted income, wages included, by "
        "withdrawing allowances (ITA 2007 s. 423). Each partner's share can be "
        "negative. "
        "The deduction floors their sum at zero."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/27",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/31",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3/paragraph/21",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3/paragraph/22",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/4/part/2",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/37",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/22",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/23",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/part/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4/paragraph/23",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/part/2",
    ]

    def formula(person, period, parameters):
        return other_income_taxes(person, period, parameters, OTHER)


def other_income_taxes(person, period, parameters, requested):
    """Price the two outputs together, whichever is requested first."""
    simulation = person.simulation
    benunit = simulation.populations["benunit"]
    members = person("is_council_tax_reduction_applicant_or_partner", period)
    reprice, pensioner, tagged = _comparison_rows(person, period, parameters, members)
    receipts, _ = ctr_part_2_income(benunit, period)
    shared = _has_pay_beside_uncounted_income(benunit, period, parameters).any()
    supplied = simulation.get_array(HELD, period) if shared else None
    held = person.empty_array()
    result = person.empty_array()
    for assessment, claims in pensioner_assessments(
        benunit, period, parameters, members
    ):
        rows = benunit.project(claims)
        base = assessed_tax(person, period, parameters, assessment)
        result = where(rows, base, result)
        if (rows & reprice & pensioner).any():
            # Rebuild dependent tax bases on both sides for Part 2 receipts.
            # Other claims keep any supplied income components.
            for selected, counted, price in (
                (tagged, receipts, calculated_tax),
                (pensioner & ~tagged, {}, calculated_income_tax),
            ):
                chosen = rows & reprice & selected
                if not chosen.any():
                    continue
                amounts = dict(counted) if supplied is None else {"held": supplied}
                earnings = dict.fromkeys(
                    earnings_sources(parameters, period, assessment),
                    np.zeros(person.count),
                )
                cached = person_variable_with_inputs(
                    simulation,
                    period,
                    earnings,
                    tax_and_available_amount,
                    recalculate=TAX_BASES_AND_LIABILITY
                    if price is calculated_tax
                    else (PRE_CHARGE_TAX,),
                    only_if_priced=True,
                )
                excluded, uncapped = in_households_of(
                    person,
                    chosen,
                    "council_tax_reduction_other_tax",
                    tax_on_uncounted_income,
                    amounts,
                    period,
                    parameters,
                    assessment,
                    price,
                    cached=cached,
                )
                held = where(chosen, uncapped, held)
                result = where(chosen, base - excluded, result)
        others = rows & reprice & ~pensioner
        if others.any():
            calculated = all(
                supplied_tax_input(person, name, period) is None
                for name in (PRE_CHARGE_TAX, NO_WAGES, NO_EARNINGS)
            )
            excluded = in_households_of(
                person,
                others,
                "council_tax_reduction_ordinary_tax",
                ordinary_excluded_tax,
                {"base": base} if calculated else {},
                period,
                parameters,
                assessment,
            )
            result = where(others, base - excluded, result)
    result += tax_on_counted_income_from_withdrawn_allowance(person, period, parameters)
    # Store the companion as a calculation so Core invalidates it with the
    # other results and never replaces a supplied value or carries it forward.
    companion = OTHER if requested == HELD else HELD
    if simulation.get_array(companion, period) is None:
        simulation.get_holder(companion).put_in_cache(
            result if requested == HELD else held,
            period,
            simulation.branch_name,
            derived=True,
        )
    return held if requested == HELD else result
