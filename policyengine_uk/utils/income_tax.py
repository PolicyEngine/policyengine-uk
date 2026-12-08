import numpy as np
from policyengine_core.model_api import add

CPS_FULL_TRANSFER = "cps_uses_full_personal_allowance_transfer"


def income_tax_base_name(person, name):
    """Use the pooled base when the marriage-neutral reform supplies it."""
    pooled_name = f"cps_pooled_{name}"
    if pooled_name in person.simulation.tax_benefit_system.variables:
        return pooled_name
    return name


def income_tax_base(person, name, period):
    return person(income_tax_base_name(person, name), period)


def statutory_marriage_allowance_value(person, name, period):
    """Read a statutory amount where the CPS full transfer leaves it in force."""
    amount = person(name, period)
    if CPS_FULL_TRANSFER in person.simulation.tax_benefit_system.variables:
        return np.where(
            person(CPS_FULL_TRANSFER, period), np.zeros_like(amount), amount
        )
    return amount


def add_with_statutory_marriage_allowance(person, period, names, statutory_name):
    """Sum listed amounts while masking the statutory Marriage Allowance term."""
    if (
        statutory_name in names
        and CPS_FULL_TRANSFER in person.simulation.tax_benefit_system.variables
    ):
        return sum(
            statutory_marriage_allowance_value(person, name, period)
            if name == statutory_name
            else add(person, period, [name])
            for name in names
        )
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


def step_3_income(person, period):
    """Income against which the Personal Allowance is set at ITA 2007 Step 3."""
    # Net income already accounts for trade loss relief. Net pay comes off
    # employment income, while Gift Aid and relief at source do not reduce
    # the income against which the Personal Allowance is set.
    return np.maximum(
        0,
        person("net_income", period)
        - person("net_pay_pension_relief", period)
        - step_2_reliefs(person, period),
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
