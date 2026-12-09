import numpy as np
from policyengine_core.errors import CycleError
from policyengine_core.model_api import add, max_

from policyengine_uk.utils.pensions import (
    pension_contributions_relief_amount,
    relevant_uk_earnings,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.variables.gov.hmrc.income_tax.allowances import (
    marriage_allowance_transferable_amount as statutory_transfer,
)

CPS_FULL_TRANSFER = "cps_uses_full_personal_allowance_transfer"
CPS_EFFECTIVE_ALLOWANCES = "cps_effective_allowances"
CPS_SPLIT_ELECTION = "cps_elects_to_split_income"
STATUTORY_MARRIAGE_ALLOWANCE_VARIABLES = frozenset(
    {
        "is_marriage_allowance_spouse",
        "makes_marriage_allowance_election",
        "marriage_allowance",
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


def personal_allowance_before_election(person, period, parameters, *, ani=None):
    """The tapered s. 35 allowance, before any transfer."""
    allowance = parameters(period).gov.hmrc.income_tax.allowances.personal_allowance
    if ani is None:
        ani = person("adjusted_net_income", period)
    excess = max_(0, ani - allowance.maximum_ANI)
    reduction = excess * allowance.reduction_rate
    return max_(0, np.ceil(allowance.amount - reduction))


def _unpooled_adjusted_net_income(person, period):
    """Read individual ANI for the baseline allowance taper."""
    variables = person.simulation.tax_benefit_system.variables
    if CPS_SPLIT_ELECTION not in variables:
        return person("adjusted_net_income", period)
    ani = supplied_input(person, "adjusted_net_income", period)
    if ani is not None:
        return ani
    net_income = supplied_input(person, "net_income", period)
    if net_income is None:
        net_income = person("unadjusted_net_income", period)
    # Apply the baseline s. 58 deductions in their original order.
    return (
        net_income
        - person("gift_aid_grossed_up", period)
        - person("pension_contributions_relief", period)
    )


def _supplied_statutory_marriage_allowance_cut(person, period, covered):
    simulation = person.simulation

    def read_input(name):
        # Only inspect stored values. The statutory election can depend on tax.
        value = simulation.get_array(name, period)
        if value is not None and is_supplied_input(person, name, period, value):
            return value
        return None

    # A supplied Personal Allowance bypasses the formula that takes the debit.
    if read_input("personal_allowance") is not None:
        return 0
    relinquished = read_input("marriage_allowance_relinquished")
    system = simulation.tax_benefit_system
    if relinquished is not None:
        relinquished = np.where(covered, relinquished, 0)
    else:
        election = read_input("makes_marriage_allowance_election")
        if election is None or not (covered & election).any():
            return 0
        name = "marriage_allowance_transferable_amount"
        transferable = read_input(name)
        if transferable is None:
            # Read the baseline formula: the CPS version is nil on covered rows.
            formula = statutory_transfer.marriage_allowance_transferable_amount.formula
            transferable = formula(person, period, system.parameters)
            transferable = np.asarray(transferable, dtype=system.variables[name].dtype)
        donors = covered & election & person("is_marriage_allowance_spouse", period)
        relinquished = np.where(donors, transferable, 0)
    if not relinquished.any():
        return 0
    ani = _unpooled_adjusted_net_income(person, period)
    own_allowance = personal_allowance_before_election(
        person, period, system.parameters, ani=ani
    )
    return np.minimum(relinquished, own_allowance)


def effective_income_tax_allowances(person, period, *, split=False):
    """Apply CPS changes to the allowance aggregate used for tax.

    A supplied total is the baseline's final aggregate. For covered donors,
    restore the baseline debit established by a supplied relinquished amount
    or election, capped at the own allowance before pooling and election.
    Restoration is zero without either establishing input or with a supplied
    Personal Allowance. Apply the signed transfer once to a supplied total.
    A calculated total already includes it.
    Apply the Step 2 adjustment once when reading the split base.
    """
    base = person("allowances", period)
    variables = person.simulation.tax_benefit_system.variables
    if CPS_FULL_TRANSFER in variables and is_supplied_input(
        person, "allowances", period, base
    ):
        covered = person(CPS_FULL_TRANSFER, period)
        if covered.any():
            cut = _supplied_statutory_marriage_allowance_cut(person, period, covered)
            transfer = person("cps_personal_allowance_transfer", period)
            base = np.where(covered, base + cut + transfer, base)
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
    allowances = ["personal_allowance", "blind_persons_allowance"]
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


def step_2_reliefs(person, period):
    # Trade loss relief is already deducted in net income.
    return add(person, period, ["charitable_investment_gifts", "other_deductions"])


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
    Scottish callers extend all subsequent limits. The scale is never mutated.
    https://www.legislation.gov.uk/ukpga/2007/3/section/414
    """
    tax = scale.calc(income)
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
