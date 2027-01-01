from types import SimpleNamespace

import numpy as np
from policyengine_core.errors import CycleError
from policyengine_core.model_api import add, max_
from policyengine_core.parameters import get_parameter
from policyengine_core.periods import instant

from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.pensions import (
    pension_contributions_relief_amount,
    relevant_uk_earnings,
)
from policyengine_uk.utils.single_precision import (
    STEPS,
    ExactPounds,
    exact_amount_if_unique,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.utils.unrelated_inputs import people_not_given
from policyengine_uk.variables.gov.hmrc.income_tax.allowances import (
    cps_baseline_marriage_allowance_debit as baseline_debit_input,
)

CPS_FULL_TRANSFER = "cps_uses_full_personal_allowance_transfer"
CPS_EFFECTIVE_ALLOWANCES = "cps_effective_allowances"
CPS_RESTORED_STATUTORY_DEBIT = "cps_restored_statutory_debit"
# Half a float32 step for values from £131,072 to £262,144.
SOURCE_ALLOWANCE_ROUNDING = 2.0**-7
CPS_SPLIT_ELECTION = "cps_elects_to_split_income"
ALLOWANCES = "allowances"
STATUTORY_MARRIAGE_ALLOWANCE = "marriage_allowance"
STATUTORY_MARRIAGE_ALLOWANCE_VARIABLES = frozenset(
    {
        "is_marriage_allowance_spouse",
        "makes_marriage_allowance_election",
        STATUTORY_MARRIAGE_ALLOWANCE,
        "marriage_allowance_appropriate_percentage",
        "marriage_allowance_if_income_conditions_met",
        "marriage_allowance_reduction_at_stake",
        "marriage_allowance_relinquished",
        "marriage_allowance_tax_reduction",
        "marriage_allowance_tax_reduction_limit",
        "marriage_allowance_transferable_amount",
        "meets_marriage_allowance_income_conditions",
        "would_claim_marriage_allowance",
    }
)


def income_tax_base_name(person, name):
    """Resolve the income tax base under the installed CPS options."""
    variables = person.simulation.tax_benefit_system.variables
    pooled_name = f"cps_pooled_{name}"
    if pooled_name in variables:
        return pooled_name
    if name == "allowances" and CPS_EFFECTIVE_ALLOWANCES in variables:
        return CPS_EFFECTIVE_ALLOWANCES
    return name


def income_tax_base(person, name, period):
    return person(income_tax_base_name(person, name), period)


def personal_allowance_amount(person, period, gov):
    """Section 35(1) amount before taper or Marriage Allowance."""
    ordinary = gov.hmrc.income_tax.allowances.personal_allowance.amount
    pensioner = gov.contrib.conservatives.pensioner_personal_allowance
    if pensioner <= ordinary:
        return ordinary
    return np.where(person("is_SP_age", period), pensioner, ordinary)


def personal_allowance_before_election(
    person, period, parameters, *, ani=None, amount=None
):
    """The tapered s. 35 or s. 37 allowance, before any transfer."""
    gov = parameters(period).gov
    allowance = gov.hmrc.income_tax.allowances.personal_allowance
    if amount is None:
        amount = personal_allowance_amount(person, period, gov)
    if ani is None:
        # Imported here because that module imports this one.
        from policyengine_uk.utils.income_tax_allocation import (
            adjusted_net_income_and_whether_exact,
        )

        ani, exact = adjusted_net_income_and_whether_exact(
            person, period, parameters(period).gov.hmrc.income_tax
        )
    else:
        exact = False
    # The allowance falls by whole pounds (s. 35(3)), so income held a float32
    # step under £50,770, say, can miss a pound of the reduction. Read income
    # within a step of a whole penny as that penny unless reconstructed
    # exactly (a gross dividend can be a ninth of a penny below a step).
    held = np.asarray(ani, dtype=np.float64)
    pence = np.round(held, 2)
    step = np.spacing(np.abs(held).astype(np.float32)).astype(np.float64)
    ani = np.where(exact, held, np.where(np.abs(held - pence) <= step, pence, held))
    excess = max_(0, ani - allowance.maximum_ANI)
    reduction = excess * allowance.reduction_rate
    standard = max_(0, np.ceil(amount - reduction))
    if period.start.year == 2015 and allowance.older_amount:
        # ITA 2007 s. 37(2) tapers the higher amount down to the s. 35
        # allowance. Only the latter has the whole-pound rounding rule.
        excess = max_(0, ani - allowance.older_income_limit)
        older = allowance.older_amount - excess * allowance.reduction_rate
        eligible = birth_day(person, period) < allowance.older_birth_cutoff
        return np.where(eligible, max_(standard, older), standard)
    return standard


def supplied_tax_input(person, name, period):
    """Read a supplied tax input without triggering a formula calculation."""
    # A calculated aggregate, Personal Allowance or election may need tax
    # comparisons itself. Only inspect values supplied for this period.
    value = person.simulation.get_array(name, period)
    if value is not None and is_supplied_input(person, name, period, value):
        return value
    return None


def _covered_supplied_allowances(person, period):
    if supplied_tax_input(person, ALLOWANCES, period) is not None:
        return _given_allowances(person, period, cps_full_transfer_mask(person, period))
    return None


def _given_allowances(person, period, covered):
    """The covered people whose household was given ``allowances``. The others'
    own transfer is worked out apart, so it is not checked against a total."""
    others = people_not_given(person.simulation, "allowances", period)
    if covered is None or others is None:
        return covered
    return covered & ~others


def cps_debit_for_comparison(person, period):
    """Read the validated debit before setting any counterfactual inputs."""
    if CPS_RESTORED_STATUTORY_DEBIT in person.simulation.tax_benefit_system.variables:
        covered = _covered_supplied_allowances(person, period)
        if covered is not None and covered.any():
            return person(CPS_RESTORED_STATUTORY_DEBIT, period)
    return None


def validated_cps_baseline_marriage_allowance_debit(person, period):
    """Resolve the debit in the caller's inputs before comparing alternatives."""
    zero = np.zeros(person.count, dtype=np.float32)
    covered = _covered_supplied_allowances(person, period)
    if covered is None or not covered.any():
        return zero
    debit_name = "cps_baseline_marriage_allowance_debit"
    missing_debit = baseline_debit_input.MISSING_BASELINE_DEBIT
    debit = supplied_input(person, debit_name, period)
    if debit is None:
        debit = np.full_like(zero, missing_debit)

    # A supplied Personal Allowance bypasses the debit formula for all rows.
    if supplied_tax_input(person, "personal_allowance", period) is not None:
        if (covered & (debit > 0)).any():
            raise ValueError(
                f"{debit_name} must be zero for covered rows of supplied "
                "allowances when personal_allowance is supplied."
            )
        return zero

    evidence = "marriage_allowance_relinquished"
    relinquished = supplied_tax_input(person, evidence, period)
    if relinquished is None:
        evidence = "makes_marriage_allowance_election"
        election = supplied_tax_input(person, evidence, period)
        relinquished = zero
        if election is not None and (covered & election).any():
            transferable = supplied_tax_input(
                person, "marriage_allowance_transferable_amount", period
            )
            if transferable is None:
                from policyengine_uk.variables.gov.hmrc.income_tax.allowances import (
                    marriage_allowance_transferable_amount as statutory_transfer,
                )

                # The statutory formula includes the fixed 2015–16 amount.
                # The CPS replacement is nil on the covered rows.
                formula = (
                    statutory_transfer.marriage_allowance_transferable_amount.formula
                )
                parameters = person.simulation.tax_benefit_system.parameters
                transferable = np.float32(formula(person, period, parameters))
            donors = covered & election & person("is_marriage_allowance_spouse", period)
            relinquished = np.where(donors, transferable, 0)

    required = covered & (relinquished > 0)
    if (covered & ~required & (debit > 0)).any():
        raise ValueError(
            f"{debit_name} is positive on a covered row of supplied allowances "
            "with no established relinquished amount."
        )
    missing = required & (debit < 0)
    if missing.any():
        count = np.count_nonzero(missing)
        rows = "row" if count == 1 else "rows"
        raise ValueError(
            f"Supplied allowances and {evidence} establish a possible statutory "
            f"debit for {count} covered {rows} missing {debit_name} (a negative "
            "value, including the default -1, marks a missing row). "
            "Supply the debit from the calculation that produced the allowances "
            "total, with an explicit 0 where that calculation took no debit."
        )
    supplied_debits = debit[required]
    if not np.isfinite(supplied_debits).all():
        raise ValueError(f"{debit_name} must be finite.")

    bound = relinquished[required].astype(np.float64)
    # The source stores its Personal Allowance after the election as float32,
    # so a captured debit can exceed the relinquished amount by half a float32
    # step at the scale of that allowance. Allow for any source allowance
    # below £262,144, where half a step is £0.0078125, plus rounding at the
    # scale of the relinquishment itself. A penny over £1,260 still raises.
    tolerance = SOURCE_ALLOWANCE_ROUNDING + np.finfo(np.float32).eps * bound
    if (supplied_debits > bound + tolerance).any():
        raise ValueError(f"{debit_name} exceeds the established relinquished amount.")
    return np.where(required, debit, zero)


def effective_income_tax_allowances(person, period, *, split=False):
    """Apply CPS changes to the allowance aggregate used for tax.

    A supplied total is the baseline's final aggregate. For covered donors,
    restore the validated statutory debit from the calculation that produced
    that total. Apply the signed transfer once to a supplied total. A
    calculated total already includes it. Reject a supplied donor total
    that cannot cover the transfer even after the original debit is restored.
    Apply the Step 2 adjustment once when reading the split base.
    """
    base = person("allowances", period)
    variables = person.simulation.tax_benefit_system.variables
    if CPS_FULL_TRANSFER in variables and is_supplied_input(
        person, "allowances", period, base
    ):
        covered = _given_allowances(person, period, person(CPS_FULL_TRANSFER, period))
        if covered.any():
            cut = person(CPS_RESTORED_STATUTORY_DEBIT, period)
            transfer = person("cps_personal_allowance_transfer", period)
            available = base + cut
            # The unused amount comes from current income. A total held
            # from a different scenario may no longer cover it. Clipping
            # only the donor would increase the couple's total allowances.
            shortfall = covered & (transfer < 0) & (available < -transfer)
            if shortfall.any():
                # The Marriage Allowance election weighs copies of each
                # household, which keep its people's identifiers.
                count = len(np.unique(np.asarray(person.ids)[shortfall]))
                rows = "row" if count == 1 else "rows"
                raise ValueError(
                    "The CPS transfer exceeds the donor's supplied allowances "
                    f"on {count} covered {rows} after restoring the original "
                    "Marriage Allowance debit. "
                    "Recalculate allowances or supply a total and debit "
                    "consistent with the current transfer."
                )
            base = np.where(covered, available + transfer, base)
    if split:
        return base + person("cps_split_allowance_adjustment", period)
    return base


def has_supplied_income_base(person, period):
    return any(
        supplied_input(person, name, period) is not None
        for name in ("adjusted_net_income", "net_income")
    )


def cps_income_split_choice(person, period):
    """Read the effective choice for the two spouses in each benefit unit."""
    elects = person(CPS_SPLIT_ELECTION, period)
    if not is_supplied_input(person, CPS_SPLIT_ELECTION, period, elects):
        return elects
    if has_supplied_income_base(person, period):
        return np.zeros_like(elects)
    eligible = elects & person("meets_ma_neutral_tax_conditions", period)
    return eligible & (person.benunit.sum(eligible) == 2)


def cps_full_transfer_mask(person, period):
    """Return the covered-person mask when the CPS transfer is installed."""
    if CPS_FULL_TRANSFER not in person.simulation.tax_benefit_system.variables:
        return None
    return person(CPS_FULL_TRANSFER, period)


def has_cps_full_transfer(person, period):
    covered = cps_full_transfer_mask(person, period)
    return covered is not None and covered.any()


def statutory_marriage_allowance_value(person, name, period):
    """Read a statutory amount where the CPS full transfer leaves it in force."""
    covered = cps_full_transfer_mask(person, period)
    if covered is None:
        return person(name, period)
    if covered.all():
        variable = person.simulation.tax_benefit_system.variables[name]
        return np.zeros_like(covered, dtype=variable.dtype)
    amount = person(name, period)
    return np.where(covered, np.zeros_like(amount), amount)


def listed_statutory_marriage_allowance_value(person, period, name, list_name):
    """Read a listed term using the actual evaluation order and cached inputs."""
    try:
        return statutory_marriage_allowance_value(person, name, period)
    except CycleError as error:
        raise ValueError(
            f"Calculating {name} in {list_name} creates a dependency cycle "
            "under CPS full Personal Allowance transfer. Supply the listed "
            "amount or resolve the dependency with an upstream input."
        ) from error


def _adds_up_for_person(variable, period):
    """Whether a person's variable is only the sum of the ones it lists."""
    return (
        bool(variable.adds)
        and not variable.subtracts
        and variable.entity.key == "person"
        and variable.get_formula(period) is None
    )


def exact_total(person, period, name):
    """The stored total ``name``, as the pennies its parts add up to.

    Core adds a variable's ``adds`` in 32 bits, so whole pennies can come out a
    few 32-bit steps from their total. An amount further from it was worked out
    another way, and an amount that was entered is its own total: both stay as
    stored."""
    stored = person(name, period)
    if isinstance(stored, ExactPounds):
        return stored
    system = person.simulation.tax_benefit_system
    variables = system.variables
    variable = variables[name]
    parts = variable.adds or ()
    if isinstance(parts, str):
        parts = get_parameter(system.parameters, parts)(period.start)
    if (
        not all(part in variables for part in parts)
        or variable.get_formula(period) is not None
        or is_supplied_input(person, name, period, stored)
    ):
        return stored
    # A part can be a total of its own.
    total = sum(
        exact_amount_if_unique(
            exact_total(person, period, part)
            if _adds_up_for_person(variables[part], period)
            else add(person, period, [part])
        )
        for part in parts
    )
    # The step at zero is subnormal, which numpy reports as an underflow, and an
    # infinite amount has none.
    with np.errstate(invalid="ignore", under="ignore"):
        near = np.abs(total - stored) <= STEPS * np.spacing(np.abs(stored))
    return np.where(near, total, stored)


def add_exact_with_statutory_marriage_allowance(person, period, names, list_name):
    """The same sum, added in 64 bits from the amounts the stored 32-bit
    numbers stand for, so that whole pennies add up to whole pennies. A reform
    can list a yes-or-no variable, which Core's sum treats in its own way, so
    a list with one keeps that sum."""
    variables = person.simulation.tax_benefit_system.variables
    amounts = [
        exact_total(person, period, name)
        if name not in STATUTORY_MARRIAGE_ALLOWANCE_VARIABLES
        and name in variables
        and _adds_up_for_person(variables[name], period)
        else add_with_statutory_marriage_allowance(person, period, [name], list_name)
        for name in names
    ]
    if any(np.asarray(amount).dtype == bool for amount in amounts):
        return add_with_statutory_marriage_allowance(person, period, names, list_name)
    return sum(exact_amount_if_unique(amount) for amount in amounts)


def add_with_statutory_marriage_allowance(person, period, names, list_name):
    """Sum listed amounts while masking statutory Marriage Allowance terms."""
    statutory = STATUTORY_MARRIAGE_ALLOWANCE_VARIABLES.intersection(names)
    if statutory and has_cps_full_transfer(person, period):
        # Match Core's add, including the dtype of the first term and the
        # promotion rules for each successive pair of arrays.
        total = None
        for name in names:
            if name in statutory:
                amount = listed_statutory_marriage_allowance_value(
                    person, period, name, list_name
                )
            else:
                amount = add(person, period, [name])
            total = amount if total is None else total + amount
        return total
    return add(person, period, names) if names else 0


def personal_reliefs_for_income_tax(
    person, period, *, include_marriage_allowance=False
):
    """Read personal and blind person's allowances with the signed CPS transfer.

    A notional tax may also count the statutory receipt where it remains in
    force. The signed CPS amount includes the receipt and the donor's deduction.
    """
    allowances = [
        "personal_allowance",
        "blind_persons_allowance",
        "blind_persons_allowance_from_claim",
    ]
    transfer = "cps_personal_allowance_transfer"
    if transfer not in person.simulation.tax_benefit_system.variables:
        if include_marriage_allowance:
            allowances.append("marriage_allowance")
        return add(person, period, allowances)
    reliefs = add(person, period, allowances) + person(transfer, period)
    if include_marriage_allowance:
        reliefs = reliefs + statutory_marriage_allowance_value(
            person, "marriage_allowance", period
        )
    return reliefs


# The Step 2 reliefs (ITA 2007 s. 23) still held in net income. Trade loss relief
# is already deducted there.
STEP_2_RELIEFS = ("charitable_investment_gifts", "other_deductions")


def step_2_reliefs(person, period):
    return add(person, period, list(STEP_2_RELIEFS))


def non_pension_reliefs_at_step_3(person, period):
    # The model also deducts covenanted payments through allowances.
    return step_2_reliefs(person, period) + person("covenanted_payments", period)


def employee_pension_relief(person, period, parameters):
    """Employee pension relief included in the model's allowances."""
    relief = person("pension_contributions_relief", period)
    pension = np.maximum(0, relief)
    employee = person("employee_pension_contributions", period)
    # Known net-pay relief is part of the employee share, even when the
    # underlying contribution or earnings inputs cannot account for it.
    employee_relief = np.clip(person("net_pay_pension_relief", period), 0, pension)
    possible_employee_relief = np.minimum(pension, np.maximum(0, employee))
    supplied_total = is_supplied_input(
        person, "pension_contributions_relief", period, relief
    )
    if supplied_total:
        personal = np.maximum(0, person("personal_pension_contributions", period))
        # Contribution amounts can determine the employee share even when
        # the gross earnings used by the calculated relief are unavailable.
        # Any unaccounted balance of the supplied total stays non-employee.
        minimum_employee = np.maximum(0, pension - personal)
        employee_relief = np.maximum(
            employee_relief, np.minimum(minimum_employee, possible_employee_relief)
        )
    if np.any(possible_employee_relief > employee_relief):
        # The Step 1 variable caps relief at taxable employment income.
        # Employee contributions can receive more relief at Step 2, up to
        # relevant UK earnings. Pass zero for contributions relieved at source.
        hmrc = parameters(period).gov.hmrc
        age = person("age", period)

        def relievable(earnings):
            return pension_contributions_relief_amount(employee, earnings, 0, age, hmrc)

        if supplied_total:
            name = "taxable_self_employment_income"
            profit = person.simulation.get_array(name, period)
            if profit is not None and is_supplied_input(person, name, period, profit):
                # Supplied taxable profit is after losses, so it establishes
                # an earnings floor before reconstructing profit before losses.
                earnings = person("taxable_employment_income", period) + profit
                employee_relief = np.maximum(employee_relief, relievable(earnings))
        if np.any(possible_employee_relief > employee_relief):
            earnings = relevant_uk_earnings(person, period, hmrc)
            employee_relief = np.maximum(employee_relief, relievable(earnings))
    return np.minimum(employee_relief, pension)


def reliefs_before_personal_allowance(person, period, parameters):
    """Reliefs still held in net income that use up none of the allowance."""
    return employee_pension_relief(
        person, period, parameters
    ) + non_pension_reliefs_at_step_3(person, period)


def step_3_income(person, period, parameters):
    """Income against which the Personal Allowance is set at ITA 2007 Step 3."""
    # Net income already accounts for trade loss relief. Gift Aid and relief
    # at source leave the income against which the allowance is set unchanged.
    return np.maximum(
        0,
        person("net_income", period)
        - reliefs_before_personal_allowance(person, period, parameters),
    )


def net_income_from_adjusted_net_income(person, period, adjusted_net_income):
    """Restore the model's pre-allowance base from supplied s.58 ANI."""
    return (
        adjusted_net_income
        + person("gift_aid_grossed_up", period)
        + person("pension_contributions_relief", period)
    )


def calc_income_tax_with_gift_aid(
    scale, income, gross_gift, first_extended_threshold=1, last_extended_threshold=3
):
    """Apply ITA 2007 s.414(2)(b) to a per-person marginal-rate schedule.

    Moving a threshold t to t + G removes the rate step on the overlap
    with [t, t + G]. Summing those steps remains exact even when a gift
    spans several bands. Starting at index 2 leaves the Scottish starter
    band's upper limit unchanged. The default stop extends only the UK
    basic and higher limits, excluding the model's optional extra bracket.
    Scottish callers extend all subsequent limits. Pass None for gross_gift
    to apply the scale without extensions. The scale is never mutated.
    https://www.legislation.gov.uk/ukpga/2007/3/section/414
    """
    tax = scale.calc(income)
    if gross_gift is None:
        return tax
    for index in range(
        first_extended_threshold, min(last_extended_threshold, len(scale.thresholds))
    ):
        overlap = np.clip(income - scale.thresholds[index], 0, gross_gift)
        tax = tax - (scale.rates[index] - scale.rates[index - 1]) * overlap
    return tax


def first_extended_scottish_threshold(scale):
    # The three-rate schedule before 2018 has no starter rate. Later
    # schedules have starter, basic, intermediate and higher rates.
    return 1 if len(scale.thresholds) == 3 else 2


# The main rates of 2015-16 and 2016-17.
ENACTED_MAIN_RATES = {"basic": 0.2, "higher": 0.4, "additional": 0.45}
# Where the UK scale's extra bracket starts unless a reform uses it.
UNUSED_EXTRA_BRACKET = 10_000_000


def savings_income_rates(rates, year):
    """ITA 2007 s. 10 applied UK rates to savings even in Scotland (s. 11A).

    FA 2016 s. 6 introduced separate rates from 2017-18. Leave periods
    before the UK scale starts in 2015 on their existing parameter path.
    A reform that sets a savings rate itself keeps that rate, unless it sets
    the enacted 20%, 40% or 45%, which looks like an unchanged rate.

    Savings have three bands. Where a reform uses the extra bracket of the UK
    scale, the three can't follow it, so they keep the savings rates.
    """
    if year not in (2015, 2016):
        return rates.savings
    if len(rates.uk.thresholds) > 3 and rates.uk.thresholds[3] < UNUSED_EXTRA_BRACKET:
        return rates.savings
    chosen = {}
    for name, uk_rate in zip(ENACTED_MAIN_RATES, rates.uk.rates):
        savings_rate = getattr(rates.savings, name)
        reformed = savings_rate != ENACTED_MAIN_RATES[name]
        chosen[name] = savings_rate if reformed else uk_rate
    return SimpleNamespace(**chosen)


def starting_rate_limit_used_by_relief_at_source(person, period):
    """How much of the starting rate limit for savings relief at source hides.

    The model takes a personal pension contribution off non-savings income,
    which gives basic rate relief on it. In law the relief is given at source
    (FA 2004 s. 192(1)) and that income stays in place. A qualifying claim
    can raise rate limits (s. 192(4)–(4B)) but never the starting rate limit
    for savings (ITA 2007 s. 12(3)). So the non-savings income left after
    allowances sits higher in law than in the model, by up to the
    contribution, and uses up that much more of the limit. A net pay
    contribution does come off employment income (s. 193(2)), so it counts
    first and hides nothing. The formula sets allowances against non-savings
    income first; a share that moves some of them to savings or dividends
    raises both positions by the same amount.
    """
    relief = np.asarray(person("pension_contributions_relief", period), np.float64)
    at_source = np.clip(person("personal_pension_contributions", period), 0, relief)
    if not (at_source > 0).any():
        return np.zeros(person.count)

    def base(name):
        return np.asarray(income_tax_base(person, name, period), dtype=np.float64)

    loss_relief = base("trade_loss_relief_against_general_income")
    allowances = base("allowances")
    savings = np.maximum(0, base("taxable_savings_interest_income"))
    dividends = np.maximum(0, base("taxable_dividend_income"))
    non_savings = np.maximum(
        0,
        base("net_income") + loss_relief - savings - dividends,
    )
    # As the allocation holds pension relief on non-savings income.
    held = np.clip(relief, 0, np.minimum(np.maximum(0, allowances), non_savings))
    held_at_source = np.maximum(0, held - (relief - at_source))
    left = non_savings - (loss_relief + allowances)
    in_law = np.maximum(0, left + held_at_source)
    hidden = in_law - np.maximum(0, left)

    income_tax = person.simulation.tax_benefit_system.parameters(
        instant(period)
    ).gov.hmrc.income_tax
    rates = income_tax.rates
    extra_band = 0
    scale = rates.scotland.rates
    scottish = uses_scottish_income_tax(person, period)
    on_uk_limits = uses_scottish_rates_on_uk_limits(person, period)
    if on_uk_limits.any():
        scale = scottish_rates_on_uk_limits(person, period, rates)
        scottish = on_uk_limits
    basic_rate = rates.uk.rates[0]
    savings_rate = savings_income_rates(rates, period.start.year).basic
    if len(scale.rates) > 1 and scale.rates[0] < basic_rate and savings_rate > 0:
        # The Scottish starter slice saves only 19% through the deduction.
        # Give the missing percentage point through the savings band, which is
        # worth the savings rate (24% from 2027-28), up to the interest
        # available. Only the restored band can be removed,
        # even when the contribution exceeds the whole £5,000 limit.
        remaining = np.maximum(0, left)
        starter_slice = np.minimum(
            hidden, np.maximum(0, scale.thresholds[1] - remaining)
        )
        missing = starter_slice * (basic_rate - scale.rates[0])
        restored = np.maximum(0, rates.savings_starter_rate.allowance - remaining)
        adjusted = np.maximum(0, np.minimum(hidden, restored) - missing / savings_rate)
        # Round towards relief at the model's float32 precision so a
        # rounded-up tax charge cannot eat into the starter-rate credit.
        adjusted = np.nextafter(adjusted.astype(np.float32), np.float32(0))
        applies = scottish & (missing > 0)
        hidden = np.where(applies, adjusted, hidden)
        # Once taxed interest runs out, extra band can release allowances
        # against dividends at less than basic rate too.
        extra_band = np.where(applies, missing / savings_rate, 0)

    # Only the excess over taxable wages, pension, rent and taxed interest
    # risks giving relief at a lower dividend rate (#3346). The savings
    # allowance sits above the unused starting band (ITA 2007 ss. 12–12B).
    # In 2015-16 the tax credit covers the basic rate on dividends.
    starter = rates.savings_starter_rate
    unused = np.maximum(0, starter.allowance - in_law * starter.phase_out)
    taxed_interest = np.maximum(0, savings - unused - base("savings_allowance"))
    dividend_shortfall = (dividends > income_tax.allowances.dividend_allowance) & (
        at_source + extra_band > in_law + taxed_interest
    )
    return np.where(dividend_shortfall, 0, hidden)


def starting_rate_limit(person, period, income_tax):
    """The starting rate limit for savings, in the model's income positions."""
    starting_rate = income_tax.rates.savings_starter_rate
    hidden = starting_rate_limit_used_by_relief_at_source(person, period)
    return np.maximum(0, starting_rate.allowance - hidden * starting_rate.phase_out)


def taxable_savings_income_in_band(
    person,
    period,
    income_tax,
    band_lower: np.ndarray | float,
    band_upper: np.ndarray | float,
) -> np.ndarray:
    """Allocate savings after the union of starting-rate and nil-rate slices.

    ITA 2007 s.12A places the savings nil rate above the starting-rate limit.
    For custom phase-out reforms, stack the nil slice after the actual
    starting-rate slice as well, preserving the full savings allowance.
    This stacking is a model convention for hypothetical reforms; s.12
    does not specify a phase-out. A higher reformed limit can still leave
    a taxable gap, and each relief is subtracted only once.
    https://www.legislation.gov.uk/ukpga/2007/3/section/12
    https://www.legislation.gov.uk/ukpga/2007/3/section/12A
    https://www.legislation.gov.uk/ukpga/2007/3/section/16
    """
    other_income = person("non_savings_taxable_income", period)
    savings_income = np.maximum(
        0,
        income_tax_base(person, "taxable_savings_interest_income", period)
        - person("received_allowances_savings_income", period),
    )
    savings_end = other_income + savings_income
    band_start = np.maximum(other_income, band_lower)
    band_end = np.minimum(savings_end, band_upper)
    starting_end = other_income + person("savings_starter_rate_income", period)
    starting_in_band = np.maximum(0, np.minimum(band_end, starting_end) - band_start)
    nil_start = np.maximum(
        np.maximum(other_income, starting_rate_limit(person, period, income_tax)),
        starting_end,
    )
    nil_end = np.minimum(savings_end, nil_start + person("savings_allowance", period))
    nil_in_band = np.maximum(
        0,
        np.minimum(band_end, nil_end)
        - np.maximum(band_start, np.maximum(nil_start, starting_end)),
    )
    return np.maximum(
        0, np.maximum(0, band_end - band_start) - starting_in_band - nil_in_band
    )


def scottish_property_tax_scale(scotland):
    """From 2027-28, apply property rate additions on the main Scottish limits."""
    scale = scotland.rates
    p = scotland.property_rate_addition
    additions = (p.starter, p.basic, p.intermediate, p.higher, p.advanced, p.top)
    if not any(additions):
        return scale
    property_scale = scale.copy()
    property_scale.rates = [
        rate + addition for rate, addition in zip(scale.rates, additions, strict=True)
    ]
    return property_scale


def _scottish_brackets_2016_17(person, period):
    """The rate of each Scottish bracket in force in 2016-17, by its index.

    Read each rate from its own bracket. The scale at an instant sorts its
    brackets by the Scottish limits, which had no effect in that year.
    """
    brackets = person.simulation.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.scotland.rates.brackets
    return {
        index: bracket.rate(period.start)
        for index, bracket in enumerate(brackets)
        if bracket.threshold(period.start) is not None
        and bracket.rate(period.start) is not None
    }


def scottish_limits_apply(person, period):
    """Whether the Scottish scale applies with its own limits in the year.

    It does from 2017-18. For 2016-17 it does only where a reform adds or
    removes a Scottish band: the UK limits have no place for such a band, so
    the reform's own bands apply. The starter, intermediate and top brackets
    (0, 2 and 5) came later.
    """
    if period.start.year != 2016:
        return period.start.year > 2016
    return set(_scottish_brackets_2016_17(person, period)) != {1, 3, 4}


def uses_scottish_income_tax(person, period):
    """Whether the Scottish rates and limits both apply to the person's income.

    The Scottish Parliament first set its own limits for 2017-18. In 2016-17
    it set rates only (``uses_scottish_rates_on_uk_limits``). In 2015-16 there
    was no Scottish rate (SI 2015/2000 art. 3). The Scottish scale returns its
    2017-18 values for earlier years, so test the year here.
    https://www.legislation.gov.uk/ukpga/2007/3/section/11A/2016-04-06
    https://www.legislation.gov.uk/uksi/2015/2000/article/3/made
    """
    if not scottish_limits_apply(person, period):
        return person.filled_array(False)
    return person("pays_scottish_income_tax", period)


def uses_scottish_rates_on_uk_limits(person, period):
    """Whether the person pays Scottish rates within the UK limits: 2016-17.

    The Scottish Parliament set one Scottish rate, 10%, which replaced the 10
    points taken off each UK rate (ITA 2007 s. 6A), and s. 11A(1)-(3) charged
    the result on income that would otherwise bear each UK rate. So a Scottish
    taxpayer paid 20%, 40% and 45% on the UK limits.
    https://www.legislation.gov.uk/ukpga/2007/3/section/6A/2016-04-06
    https://www.legislation.gov.uk/ukpga/2007/3/section/11A/2016-04-06
    """
    if period.start.year != 2016 or scottish_limits_apply(person, period):
        return person.filled_array(False)
    return person("pays_scottish_income_tax", period)


# The Scottish basic, higher and additional rates of 2016-17 as enacted: the UK
# rates less 10 points, plus the 10% Scottish rate.
SCOTTISH_RATES_2016_17 = (0.2, 0.4, 0.45)


def scottish_rate_changes_2016_17(person, period):
    """How many points a reform adds to each Scottish rate of 2016-17: basic,
    higher and additional.

    ITA 2007 s. 6A worked out each Scottish rate from the UK rate, so a change
    in a UK rate reaches Scottish taxpayers as well. The Scottish parameters
    hold the resulting rates, 20%, 40% and 45%. A reform of one of them stands
    for the points it adds to the rate that s. 6A gives. Read this only where
    ``uses_scottish_rates_on_uk_limits`` holds for someone.
    """
    rates = _scottish_brackets_2016_17(person, period)
    return tuple(
        rates[index] - enacted
        for index, enacted in zip((1, 3, 4), SCOTTISH_RATES_2016_17)
    )


def scottish_rates_on_uk_limits(person, period, rates):
    """The Scottish basic, higher and additional rates on the UK limits.

    The additional rate's change also applies to the model's optional extra
    bracket, as the Welsh one does. Read this only for 2016-17.
    """
    changes = scottish_rate_changes_2016_17(person, period)
    if not any(changes):
        return rates.uk
    scale = rates.uk.copy()
    scale.rates = [
        rate + changes[min(index, 2)] for index, rate in enumerate(rates.uk.rates)
    ]
    return scale


def uk_or_scottish_basic_rate(person, period, rates):
    """The basic rate, or for a Scottish taxpayer the Scottish basic rate.

    There was no Scottish rate before 2016-17. In 2016-17 it follows the UK
    rate (``scottish_rates_on_uk_limits``). From 2017-18 it is the second
    bracket of the Scottish scale, after the starter rate. Read it from the
    parameter tree, which keeps the null starter bracket of 2017-18 in place.

    Where a reform removes that bracket, the law has no Scottish basic rate to
    give. The band that then stands in its place counts: the lowest one left, or
    the second from 2018-19, when Scotland has a starter rate. If no band is left,
    the UK basic rate counts.

    Always give one float64 rate a person. The benefit formulas multiply it by
    float32 amounts, and a plain number would leave the product in float32. A
    person's result would then depend on whether the simulation also holds a
    Scottish taxpayer.
    """
    uk_rate = rates.uk.rates[0]
    scottish = person("pays_scottish_income_tax", period)
    if period.start.year < 2016 or not scottish.any():
        return np.full(scottish.shape, uk_rate, dtype=np.float64)
    if not scottish_limits_apply(person, period):
        scottish_rate = scottish_rates_on_uk_limits(person, period, rates).rates[0]
    else:
        scottish_scale = person.simulation.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.scotland.rates
        basic = scottish_scale.brackets[1]
        scottish_rate = basic.rate(period.start)
        if scottish_rate is None or basic.threshold(period.start) is None:
            in_force = rates.scotland.rates.rates
            place = 1 if period.start.year >= 2018 else 0
            scottish_rate = (
                in_force[min(place, len(in_force) - 1)] if in_force else uk_rate
            )
    return np.where(scottish, scottish_rate, uk_rate)


def uses_welsh_income_tax(person, period):
    """Apply the annual Welsh declaration from the first Welsh tax year.

    An explicit Scottish counterfactual takes precedence over a Welsh
    declaration, including a conflicting pair of supplied declarations.
    """
    if period.start.year < 2019:
        return person.filled_array(False)
    return person("pays_welsh_income_tax", period) & ~person(
        "pays_scottish_income_tax", period
    )


def welsh_income_tax_scale(rates):
    """Welsh main rates on reserved UK limits, without mutating the UK scale.

    ITA 2007 ss. 6B and 11B reduce each UK rate by the statutory amount
    and add the corresponding Welsh component. The additional component
    also applies to the model's optional additional-rate tail.
    """
    wales = rates.wales
    adjustments = (
        wales.basic - wales.uk_rate_reduction,
        wales.higher - wales.uk_rate_reduction,
        wales.additional - wales.uk_rate_reduction,
    )
    if not any(adjustments):
        return rates.uk
    scale = rates.uk.copy()
    scale.rates = [
        rate + adjustments[min(index, 2)] for index, rate in enumerate(rates.uk.rates)
    ]
    return scale


def dividend_scale_after_tax_credit(rates):
    """The dividend scale less the dividend tax credit, on the grossed-up dividend.

    Before 2016-17 a dividend carried a tax credit of one-ninth. The rates
    applied to the dividend plus the credit (ITTOIA 2005 s. 398(1)), and the
    credit then came off the tax (s. 397(2)). One-ninth of the dividend is a
    tenth of the grossed-up amount, and allowances set against the dividend
    reduce the credit in proportion (s. 397(3)). So the credit takes ten
    points off each rate, on whatever part of the dividend is taxed.

    The search for the share of allowances that gives the least tax prices
    dividends on this scale. The law takes tax reductions off before the credit
    (dividend_tax_credit_on_taxed_dividends), but neither can take the tax below
    nil, so the tax left is the same in either order.
    """
    credit = rates.dividend_tax_credit
    if not credit:
        return rates.dividends
    share_of_gross = credit / (1 + credit)
    scale = rates.dividends.copy()
    # Rounding keeps 10% less the credit at exactly nil.
    scale.rates = [round(rate - share_of_gross, 12) for rate in rates.dividends.rates]
    return scale


def dividend_tax_credit_on_taxed_dividends(person, period):
    """The dividend tax credit that can come off the tax, nil from 2016-17.

    Before then it is one-ninth of the dividend, a tenth of the dividend and
    credit together, and falls in proportion to the allowances set against them
    (ITTOIA 2005 s. 397(1) and (3)).
    """
    # The period may be a year given as text, so take its first day either way.
    parameters = person.simulation.tax_benefit_system.parameters(instant(period))
    credit = parameters.gov.hmrc.income_tax.rates.dividend_tax_credit
    if not credit:
        return 0
    taxed = max_(
        0,
        income_tax_base(person, "taxable_dividend_income", period)
        - person("received_allowances_dividend_income", period),
    )
    return taxed * credit / (1 + credit)


def calc_main_income_tax(person, period, rates, income, gross_gift=None):
    """Tax at the person's main rates, extending limits only when given Gift Aid."""
    scottish = rates.scotland.rates
    welsh = welsh_income_tax_scale(rates)
    non_scottish_tax = calc_income_tax_with_gift_aid(rates.uk, income, gross_gift)
    if welsh is not rates.uk:
        non_scottish_tax = np.where(
            uses_welsh_income_tax(person, period),
            calc_income_tax_with_gift_aid(welsh, income, gross_gift),
            non_scottish_tax,
        )
    scottish_on_uk_limits = uses_scottish_rates_on_uk_limits(person, period)
    if scottish_on_uk_limits.any():
        non_scottish_tax = np.where(
            scottish_on_uk_limits,
            calc_income_tax_with_gift_aid(
                scottish_rates_on_uk_limits(person, period, rates),
                income,
                gross_gift,
            ),
            non_scottish_tax,
        )
    return np.where(
        uses_scottish_income_tax(person, period),
        calc_income_tax_with_gift_aid(
            scottish,
            income,
            gross_gift,
            first_extended_scottish_threshold(scottish),
            len(scottish.thresholds),
        ),
        non_scottish_tax,
    )
