import numpy as np
from policyengine_core.model_api import add

from policyengine_uk.utils.pensions import (
    pension_contributions_relief_amount,
    relevant_uk_earnings,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input

CPS_FULL_TRANSFER = "cps_uses_full_personal_allowance_transfer"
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
# These formulas can read back through the list being summed. A supplied
# whole array is safe to read and can still be masked for covered spouses.
STATUTORY_TAX_DEPENDENCIES = {
    "makes_marriage_allowance_election",
    "marriage_allowance",
    "marriage_allowance_if_income_conditions_met",
    "marriage_allowance_reduction_at_stake",
    "marriage_allowance_relinquished",
    "marriage_allowance_tax_reduction",
    "marriage_allowance_tax_reduction_limit",
    "meets_marriage_allowance_income_conditions",
}
STATUTORY_LIST_INPUTS_REQUIRED = {
    "adjusted_net_income_components": STATUTORY_TAX_DEPENDENCIES,
    "pensions_programs": STATUTORY_TAX_DEPENDENCIES,
    "taxable_self_employment_income_deductions": STATUTORY_TAX_DEPENDENCIES,
    "earned_taxable_income_exclusions": {
        "marriage_allowance_tax_reduction",
        "marriage_allowance_tax_reduction_limit",
        "meets_marriage_allowance_income_conditions",
    },
    "step_5_tax_components": {
        "marriage_allowance_tax_reduction",
        "marriage_allowance_tax_reduction_limit",
    },
    "step_6_tax_reductions": {"marriage_allowance_tax_reduction_limit"},
}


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


def has_cps_full_transfer(person, period):
    return (
        CPS_FULL_TRANSFER in person.simulation.tax_benefit_system.variables
        and person(CPS_FULL_TRANSFER, period).any()
    )


def listed_statutory_marriage_allowance_value(person, period, name, list_name):
    """Read a statutory term of a sum, refusing potentially recursive formulas."""
    if name in STATUTORY_LIST_INPUTS_REQUIRED.get(list_name, ()):
        amount = person.simulation.get_array(name, period)
        if amount is None or not is_supplied_input(person, name, period, amount):
            raise ValueError(
                f"CPS full Personal Allowance transfer requires a supplied {name} "
                f"when it is listed in {list_name}; its formula can read the list."
            )
    return statutory_marriage_allowance_value(person, name, period)


def add_with_statutory_marriage_allowance(person, period, names, list_name):
    """Sum listed amounts while masking statutory Marriage Allowance terms."""
    statutory = STATUTORY_MARRIAGE_ALLOWANCE_VARIABLES.intersection(names)
    if statutory and has_cps_full_transfer(person, period):
        return sum(
            listed_statutory_marriage_allowance_value(person, period, name, list_name)
            if name in statutory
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


def non_pension_reliefs_at_step_3(person, period):
    # The model also deducts covenanted payments through allowances.
    return step_2_reliefs(person, period) + person("covenanted_payments", period)


def employee_pension_relief(person, period, parameters):
    """Employee pension relief included in the model's allowances."""
    pension = np.maximum(0, person("pension_contributions_relief", period))
    employee = person("employee_pension_contributions", period)
    net_pay = np.clip(person("net_pay_pension_relief", period), 0, pension)
    if np.any((employee > net_pay) & (pension > net_pay)):
        # The Step 1 variable caps relief at taxable employment income.
        # Employee contributions can receive more relief at Step 2, up to
        # relevant UK earnings. Pass zero for contributions relieved at source.
        hmrc = parameters(period).gov.hmrc
        relievable = pension_contributions_relief_amount(
            employee,
            relevant_uk_earnings(person, period, hmrc),
            0,
            person("age", period),
            hmrc,
        )
        net_pay = np.maximum(net_pay, relievable)
    # Respect the pension relief actually in allowances, even if it was supplied.
    return np.minimum(net_pay, pension)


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
