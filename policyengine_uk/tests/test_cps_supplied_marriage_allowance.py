import pytest
from policyengine_core import periods
from policyengine_core.errors import CycleError

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
    EXPANDED,
    FULL_TRANSFER_ALL,
    changes,
    couple,
    households,
)
from policyengine_uk.utils.income_tax_allocation import _held_error, _inputs
from policyengine_uk.utils.income_tax_reductions import (
    tax_left_after_earlier_reductions,
)
from policyengine_uk.utils.stored_draws import calculation_in_flight

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
TRANSFERABLE = "marriage_allowance_transferable_amount"


def covered_and_uncovered(first=30_000, second=0, *, cps=True):
    return Simulation(
        situation=households(
            couple(YEAR, first, second, child_age=4),
            couple(YEAR, first, second, child_age=5),
        ),
        reform=changes(EXPANDED) if cps else None,
    )


def append_income_tax_entry(simulation, list_name, name):
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    listed = getattr(income_tax, list_name)
    listed.update(period=str(YEAR), value=[*listed(str(YEAR)), name])


def statutory_list_population(mixed):
    if mixed:
        return covered_and_uncovered()
    return Simulation(situation=couple(YEAR, 30_000), reform=changes(EXPANDED))


def test_supplied_statutory_reduction_does_not_stack_in_either_step_6_total():
    simulation = covered_and_uncovered()
    simulation.set_input("marriage_allowance_tax_reduction", YEAR, [252, 0, 0] * 2)

    # Covered: (30,000 - 2 x 12,570) x 20% = 972.
    # Uncovered: (30,000 - 12,570) x 20% - 252 = 3,234.
    for variable in ("income_tax", "uc_income_tax_on_earnings"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [972, 0, 0, 3_234, 0, 0]
        )


def test_supplied_statutory_reduction_does_not_cap_later_step_6_reliefs():
    simulation = covered_and_uncovered()
    simulation.set_input("marriage_allowance_tax_reduction", YEAR, [252, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.step_6_tax_reductions.update(
        period=str(YEAR),
        value=["marriage_allowance_tax_reduction", "property_finance_cost_relief"],
    )
    period = periods.period(YEAR)
    tax_left = tax_left_after_earlier_reductions(
        simulation.populations["person"],
        period,
        simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        "property_finance_cost_relief",
    )
    assert tax_left == pytest.approx([972, 0, 0, 3_234, 0, 0])


@pytest.mark.parametrize("supply_amount", [False, True])
def test_supplied_statutory_election_only_counts_for_uncovered_spouses(supply_amount):
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input(
        "makes_marriage_allowance_election", YEAR, [False, True, False] * 2
    )
    transferable = 1_500 if supply_amount else 1_260
    if supply_amount:
        simulation.set_input(
            "marriage_allowance_transferable_amount", YEAR, [0, transferable, 0] * 2
        )

    # CPS transfer is 12,570 - 12,000 = 570, leaving the donor tax-free
    # and the recipient paying (30,000 - 12,570 - 570) x 20% = 3,372.
    # The supplied statutory election only cuts the uncovered donor's
    # allowance and saves their spouse 20% of the statutory amount.
    assert simulation.calculate(
        "marriage_allowance_relinquished", YEAR
    ) == pytest.approx([0, 0, 0, 0, transferable, 0])
    assert simulation.calculate("marriage_allowance", YEAR) == pytest.approx(
        [0, 0, 0, transferable, 0, 0]
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_372, 0, 0, 3_486 - transferable * 0.2, (transferable - 570) * 0.2, 0]
    )


def test_supplied_statutory_relinquishment_only_cuts_uncovered_allowances():
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)
    simulation.set_input("marriage_allowance_relinquished", YEAR, [0, 1_260, 0] * 2)

    # The uncovered donor's £11,310 allowance leaves £690 at 20%.
    assert simulation.calculate("personal_allowance", YEAR) == pytest.approx(
        [12_570, 12_570, 12_570, 12_570, 11_310, 12_570]
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_372, 0, 0, 3_486, 138, 0]
    )


@pytest.mark.parametrize(
    "relinquished, recipient_tax, donor_tax",
    [(1_260, 3_234, 138), (500, 3_386, 0)],
    ids=("transferable", "less"),
)
def test_supplied_relinquishment_pays_only_the_uncovered_recipient(
    relinquished, recipient_tax, donor_tax
):
    """A supplied relinquished amount names the elector in place of the model.
    The uncovered partner receives the amount given up if they meet the
    income conditions.

    Both donors elect. The full transfer masks the covered donor's statutory
    election and relinquishment for tax, so their spouse still pays
    (30,000 − 12,570 − 570) × 20% = £3,372. The uncovered spouse receives the
    amount given up. Giving up £1,260 leaves the donor £11,310 of allowance
    and £690 taxed at 20%, £138, and saves the spouse £252, so they pay
    £3,234. Giving up £500 leaves the donor's £12,000 untaxed and saves the
    spouse £100, so they pay £3,386: the receipt is the amount given up, not
    the £1,260 transferable amount.
    """
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input(
        "marriage_allowance_relinquished", YEAR, [0, relinquished, 0] * 2
    )
    election = simulation.calculate("makes_marriage_allowance_election", YEAR)
    assert election.tolist() == [False, True, False] * 2
    assert simulation.calculate("marriage_allowance", YEAR) == pytest.approx(
        [0, 0, 0, relinquished, 0, 0]
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_372, 0, 0, recipient_tax, donor_tax, 0]
    )


@pytest.mark.parametrize(
    "name", ["marriage_allowance", "marriage_allowance_if_income_conditions_met"]
)
def test_supplied_statutory_receipt_only_reduces_uncovered_tax(name):
    simulation = covered_and_uncovered()
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)

    if name != "marriage_allowance":
        assert simulation.calculate("marriage_allowance", YEAR) == pytest.approx(
            [0, 0, 0, 1_260, 0, 0]
        )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [972, 0, 0, 3_234, 0, 0]
    )


@pytest.mark.parametrize(
    "name", ["marriage_allowance", "marriage_allowance_if_income_conditions_met"]
)
def test_supplied_receipt_does_not_stack_through_earned_income_exclusions(name):
    simulation = covered_and_uncovered()
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    exclusions = income_tax.earned_taxable_income_exclusions
    exclusions.update(period=str(YEAR), value=[*exclusions(str(YEAR)), name])

    # The custom exclusion rules still include the £1,260 for the
    # uncovered recipient, whose supplied receipt also saves £252 at Step 6.
    for variable in ("income_tax", "uc_income_tax_on_earnings"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [972, 0, 0, 2_982, 0, 0]
        )
    if name == "marriage_allowance_if_income_conditions_met":
        period = periods.period(YEAR)
        inputs = _inputs(
            simulation.populations["person"],
            period,
            simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        )
        assert inputs["earned_exclusions"] == pytest.approx([0, 0, 0, 1_260, 0, 0])


def test_supplied_statutory_limit_is_masked_in_both_step_6_sums_and_subtotal():
    simulation = covered_and_uncovered()
    name = "marriage_allowance_tax_reduction_limit"
    simulation.set_input(name, YEAR, [252, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.step_6_tax_reductions.update(
        period=str(YEAR), value=[name, "property_finance_cost_relief"]
    )
    for variable in ("income_tax", "uc_income_tax_on_earnings"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [972, 0, 0, 3_234, 0, 0]
        )
    period = periods.period(YEAR)
    tax_left = tax_left_after_earlier_reductions(
        simulation.populations["person"],
        period,
        simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        "property_finance_cost_relief",
    )
    assert tax_left == pytest.approx([972, 0, 0, 3_234, 0, 0])


@pytest.mark.parametrize(
    "list_name,variable,expected",
    [
        (
            "adjusted_net_income_components",
            "net_income_before_trade_loss_relief",
            [30_000, 0, 0, 31_260, 0, 0],
        ),
        ("step_5_tax_components", "income_tax_pre_charges", [972, 0, 0, 4_746, 0, 0]),
        ("step_7_additional_tax", "income_tax_charges", [0, 0, 0, 1_260, 0, 0]),
    ],
)
def test_supplied_statutory_amount_is_masked_in_other_tax_lists(
    list_name, variable, expected
):
    simulation = covered_and_uncovered()
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    listed = getattr(income_tax, list_name)
    listed.update(period=str(YEAR), value=[*listed(str(YEAR)), name])
    assert simulation.calculate(variable, YEAR) == pytest.approx(expected)


def test_cps_refuses_recursive_unsupplied_statutory_entry_in_allocation():
    simulation = covered_and_uncovered()
    simulation.set_input("uses_property_allowance", YEAR, [False] * 6)
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)
    name = "marriage_allowance_tax_reduction_limit"
    list_name = "earned_taxable_income_exclusions"
    append_income_tax_entry(simulation, list_name, name)
    period = periods.period(YEAR)
    with pytest.raises(ValueError, match=f"{name}.*{list_name}"):
        _inputs(
            simulation.populations["person"],
            period,
            simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        )


def test_cycle_error_leaves_simulation_reusable_with_supplied_step_5_tax():
    """With £1,000 Step 5 tax and no earlier reductions, the limit is £1,000.

    The covered rows mask the limit, leaving only the uncovered £1,000
    in the earned-income exclusions.
    """
    name = "marriage_allowance_tax_reduction_limit"
    list_name = "earned_taxable_income_exclusions"
    step_5 = "income_tax_pre_charges"
    period = periods.period(YEAR)

    def configured_simulation():
        simulation = covered_and_uncovered()
        simulation.set_input("uses_property_allowance", YEAR, [False] * 6)
        simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)
        append_income_tax_entry(simulation, list_name, name)
        return simulation

    def allocation_inputs(simulation):
        return _inputs(
            simulation.populations["person"],
            period,
            simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        )

    simulation = configured_simulation()
    with pytest.raises(ValueError, match=f"{name}.*{list_name}") as error:
        allocation_inputs(simulation)

    assert isinstance(error.value.__cause__, CycleError)
    assert not simulation.tracer.stack
    assert not calculation_in_flight()
    assert simulation.get_array(name, YEAR) is None
    assert simulation.get_array(step_5, YEAR) is None

    fresh = configured_simulation()
    for run in (simulation, fresh):
        run.set_input(step_5, YEAR, [1_000, 0, 0] * 2)

    actual = allocation_inputs(simulation)["earned_exclusions"].tolist()
    expected = allocation_inputs(fresh)["earned_exclusions"].tolist()
    assert actual == expected == [0, 0, 0, 1_000, 0, 0]


def test_statutory_limit_in_allocation_uses_supplied_step_5_tax():
    """Supplied Step 5 tax cuts the cycle in the earned-income exclusions.

    Earlier reductions are nil, so the uncovered £1,000 is the limit. The
    covered £1,000 is masked in the allocation.
    """
    name = "marriage_allowance_tax_reduction_limit"
    for cps in (True, False):
        simulation = covered_and_uncovered(cps=cps)
        simulation.set_input("uses_property_allowance", YEAR, [False] * 6)
        simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)
        simulation.set_input("income_tax_pre_charges", YEAR, [1_000, 0, 0] * 2)
        append_income_tax_entry(simulation, "earned_taxable_income_exclusions", name)
        period = periods.period(YEAR)
        inputs = _inputs(
            simulation.populations["person"],
            period,
            simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        )
        assert inputs["earned_exclusions"] == pytest.approx(
            [0 if cps else 1_000, 0, 0, 1_000, 0, 0]
        )


def test_all_covered_allocation_skips_an_unused_statutory_limit():
    """The limit is masked for both spouses, so £4,860 is taxed at 20%."""
    simulation = Simulation(
        situation=couple(YEAR, 30_000, child_age=None),
        reform=changes(FULL_TRANSFER_ALL),
    )
    append_income_tax_entry(
        simulation,
        "earned_taxable_income_exclusions",
        "marriage_allowance_tax_reduction_limit",
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx([972, 0])


@pytest.mark.parametrize("mixed", [False, True], ids=["covered", "mixed"])
def test_nonrecursive_step_6_limit_after_reduction_is_calculated(mixed):
    """The appended limit only sums the prefix before the actual reduction.

    Covered: (30,000 - 2 x 12,570) x 20% = 972, with a zero masked limit.
    Uncovered: (30,000 - 12,570) x 20% = 3,486. The listed limit is 3,486
    and Step 6 is capped at that amount, so the uncovered tax is nil.
    """
    name = "marriage_allowance_tax_reduction_limit"
    simulation = statutory_list_population(mixed)
    append_income_tax_entry(simulation, "step_6_tax_reductions", name)
    tax = simulation.calculate("income_tax", YEAR)
    reductions = simulation.calculate("income_tax_reductions", YEAR)
    assert tax[:3] == pytest.approx([972, 0, 0])
    assert reductions[:3] == pytest.approx([0, 0, 0])
    if mixed:
        baseline = covered_and_uncovered(cps=False)
        append_income_tax_entry(baseline, "step_6_tax_reductions", name)
        assert tax[3:] == pytest.approx([0, 0, 0])
        assert reductions[3:] == pytest.approx([3_486, 0, 0])
        assert tax[3:].tolist() == baseline.calculate("income_tax", YEAR)[3:].tolist()
        assert (
            reductions[3:].tolist()
            == baseline.calculate("income_tax_reductions", YEAR)[3:].tolist()
        )


@pytest.mark.parametrize("mixed", [False, True], ids=["covered", "mixed"])
def test_unsupplied_conditional_receipt_with_supplied_election_is_calculated(mixed):
    """Supplied false elections cut the receipt's income dependencies.

    Both earners keep £30,000 before trade loss relief. Covered tax is
    (30,000 - 2 x 12,570) x 20% = 972. Uncovered tax is
    (30,000 - 12,570) x 20% = 3,486 with no election.
    """
    name = "marriage_allowance_if_income_conditions_met"
    simulation = statutory_list_population(mixed)
    count = 6 if mixed else 3
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * count)
    append_income_tax_entry(simulation, "adjusted_net_income_components", name)
    income = simulation.calculate("net_income_before_trade_loss_relief", YEAR)
    receipt = simulation.calculate(name, YEAR)
    tax = simulation.calculate("income_tax", YEAR)
    assert receipt == pytest.approx([0] * count)
    assert income == pytest.approx([30_000, 0, 0] * (count // 3))
    assert tax[:3] == pytest.approx([972, 0, 0])
    if mixed:
        baseline = covered_and_uncovered(cps=False)
        baseline.set_input("makes_marriage_allowance_election", YEAR, [False] * count)
        append_income_tax_entry(baseline, "adjusted_net_income_components", name)
        assert tax[3:] == pytest.approx([3_486, 0, 0])
        for variable, result in (
            ("net_income_before_trade_loss_relief", income),
            (name, receipt),
            ("income_tax", tax),
        ):
            baseline_values = baseline.calculate(variable, YEAR)
            assert result[3:].tolist() == baseline_values[3:].tolist()


def test_supplied_statutory_amount_is_masked_in_trading_deductions():
    simulation = covered_and_uncovered(first=0)
    simulation.set_input("self_employment_income", YEAR, [30_000, 0, 0] * 2)
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.bases.taxable_self_employment_income_deductions.update(
        period=str(YEAR), value=[name]
    )
    for variable in ("taxable_self_employment_income", "total_income_charged_to_tax"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [30_000, 0, 0, 28_740, 0, 0]
        )
    bound, _ = held_precision(simulation, "taxable_self_employment_income")
    assert bound == pytest.approx([0] * 6, abs=1e-9)


def test_supplied_statutory_amount_is_masked_in_winter_fuel_charge_exemption():
    simulation = covered_and_uncovered(first=40_000)
    simulation.set_input("winter_fuel_payment", YEAR, [200, 0, 0] * 2)
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.charges.winter_fuel_payment.relevant_benefits.update(
        period=str(YEAR), value=[name]
    )
    assert simulation.calculate("winter_fuel_payment_charge", YEAR) == pytest.approx(
        [200, 0, 0, 0, 0, 0]
    )


def test_supplied_statutory_amount_is_masked_in_pension_relief():
    simulation = covered_and_uncovered()
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    pensions = simulation.tax_benefit_system.parameters.gov.hmrc.pensions
    listed = pensions.pensions_programs
    listed.update(period=str(YEAR), value=[*listed(str(YEAR)), name])
    assert simulation.calculate("pension_contributions_relief", YEAR) == pytest.approx(
        [0, 0, 0, 1_260, 0, 0]
    )
    bound, _ = held_precision(simulation, "pension_contributions")
    assert bound == pytest.approx([0] * 6, abs=1e-9)


def masked_rate_test_population(
    *, mixed=True, cps=True, masked_amount=0, name="marriage_allowance_relinquished"
):
    """List a statutory Marriage Allowance field among the ANI components.

    A supplied relinquished amount bypasses the modelled election, so tests
    of the uncovered award list the transferable amount instead. The
    partner's £1,260 offer adds £1,260 of income the cut still shelters.
    """
    uncovered = couple(
        YEAR,
        {
            "uses_property_allowance": False,
            "taxable_employment_income": 40_200,
            "savings_interest_income": 9_000,
            "dividend_income": 1_570,
        },
        child_age=None,
    )
    units = [uncovered]
    values = [0, 1_260] if name == TRANSFERABLE else [0, 0]
    if mixed:
        units.append(
            couple(
                YEAR,
                {"employment_income": 30_000, "taxable_employment_income": 30_000},
            )
        )
        values.extend([masked_amount, 0, 0])
    simulation = Simulation(
        situation=households(*units), reform=changes(EXPANDED) if cps else None
    )
    simulation.set_input(name, YEAR, values)
    append_income_tax_entry(simulation, "adjusted_net_income_components", name)
    return simulation


def held_precision(simulation, name="net_income"):
    period = periods.period(YEAR)
    income_tax = simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax
    person = simulation.populations["person"]
    known = {}
    bound = _held_error(person, period, income_tax, name, known)
    return bound, known


@pytest.mark.parametrize("amount", [0, 131_072], ids=["zero", "large-masked-entry"])
def test_custom_masked_zero_preserves_uncovered_rate_test_precision(amount):
    """The uncovered £50,770 sums £40,200, £9,000, £1,570 and zero exactly.

    The covered statutory entry contributes zero error even at £131,072,
    where the raw entry would have an infinite bound.
    """
    simulation = masked_rate_test_population(masked_amount=amount)
    assert simulation.calculate(
        "cps_uses_full_personal_allowance_transfer", YEAR
    ).tolist() == [False, False, True, True, False]
    assert simulation.calculate("net_income", YEAR) == pytest.approx(
        [50_770, 0, 30_000, 0, 0]
    )
    bound, known = held_precision(simulation)
    assert bound == pytest.approx([0] * 5, abs=1e-9)
    assert known["net_income_before_trade_loss_relief"] == pytest.approx(
        [0] * 5, abs=1e-9
    )
    period = periods.period(YEAR)
    inputs = _inputs(
        simulation.populations["person"],
        period,
        simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
    )
    assert not inputs["can_hide_an_excess"][0]


def test_custom_masked_zero_preserves_uncovered_statutory_award():
    """The partner's £1,260 offer saves £252 at 20%.

    Set £2,500 of the allowance against pay, £8,500 against savings and
    £1,570 against dividends. The remaining £500 of savings is taxed at nil
    and £37,700 of pay at 20% is £7,540, leaving £7,288 after the reduction.
    """
    simulation = masked_rate_test_population(name=TRANSFERABLE)
    election = simulation.calculate("makes_marriage_allowance_election", YEAR)
    reduction = simulation.calculate("marriage_allowance_tax_reduction", YEAR)
    tax = simulation.calculate("income_tax", YEAR)
    assert tax[2] == pytest.approx(972, abs=0.01)
    assert election[1]
    assert reduction[0] == pytest.approx(252, abs=0.01)
    assert tax[0] == pytest.approx(7_288, abs=0.01)


def test_uncovered_award_does_not_depend_on_a_covered_unit_elsewhere():
    """The uncovered recipient keeps a zero bound, £252 award and £7,288 tax."""

    def recipient_results(simulation):
        bound, _ = held_precision(simulation)
        award = simulation.calculate("marriage_allowance_tax_reduction", YEAR)
        tax = simulation.calculate("income_tax", YEAR)
        return bound[0], award[0], tax[0]

    mixed = recipient_results(masked_rate_test_population(name=TRANSFERABLE))
    off = recipient_results(masked_rate_test_population(cps=False, name=TRANSFERABLE))
    alone = recipient_results(
        masked_rate_test_population(mixed=False, name=TRANSFERABLE)
    )
    assert off == pytest.approx((0, 252, 7_288), abs=0.01)
    assert mixed == alone == off


def test_custom_boolean_prefix_preserves_uncovered_list_arithmetic():
    """Core holds True + True + £30,000 as £30,001.

    The float64 reference sums £30,002, leaving a £1 bound. The uncovered
    earner pays (£30,001 − £12,570) × 20% = £3,486.20 in all three populations.
    """
    prefix = ("is_marriage_allowance_spouse", "would_claim_marriage_allowance")
    before_loss = "net_income_before_trade_loss_relief"

    def build(*, mixed=True, cps=True):
        earnings = {"employment_income": 30_000, "taxable_employment_income": 30_000}
        units = [couple(YEAR, earnings, child_age=None)]
        spouses = [True, True]
        if mixed:
            units.append(couple(YEAR, earnings))
            spouses.extend([True, True, False])
        simulation = Simulation(
            situation=households(*units), reform=changes(EXPANDED) if cps else None
        )
        for name in prefix:
            simulation.set_input(name, YEAR, spouses)
        simulation.set_input(
            "makes_marriage_allowance_election", YEAR, [False] * len(spouses)
        )
        income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
        listed = income_tax.adjusted_net_income_components
        listed.update(period=str(YEAR), value=[*prefix, *listed(str(YEAR))])
        return simulation

    def results(simulation):
        income = simulation.calculate(before_loss, YEAR)
        bound, _ = held_precision(simulation, before_loss)
        tax = simulation.calculate("income_tax", YEAR)
        return income[0], bound[0], tax[0]

    mixed = build()
    assert mixed.calculate(
        "cps_uses_full_personal_allowance_transfer", YEAR
    ).tolist() == [False, False, True, True, False]
    off = results(build(cps=False))
    assert off[:2] == (30_001, 1)
    assert off[2] == pytest.approx(3_486.20, abs=0.001)
    assert results(mixed) == results(build(mixed=False)) == off


def test_supplied_statutory_amounts_do_not_enter_cps_allowance_allocation():
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input(
        "marriage_allowance_transferable_amount", YEAR, [0, 1_260, 0] * 2
    )
    simulation.set_input("marriage_allowance_reduction_at_stake", YEAR, [252, 0, 0] * 2)

    period = periods.period(YEAR)
    inputs = _inputs(
        simulation.populations["person"],
        period,
        simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
    )
    assert inputs["marriage_allowance_reduction"] == pytest.approx([0, 0, 0, 252, 0, 0])
    assert inputs["marriage_allowance_candidate"].tolist() == [
        False,
        False,
        False,
        True,
        False,
        False,
    ]


def test_statutory_counterfactuals_mask_supplied_transferable_amounts(monkeypatch):
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input("uses_property_allowance", YEAR, [False] * 6)
    simulation.set_input(
        "marriage_allowance_transferable_amount", YEAR, [0, 1_260, 0] * 2
    )
    relinquished = "marriage_allowance_relinquished"
    conditional_receipt = "marriage_allowance_if_income_conditions_met"
    # One branch holds everyone once for each case: the first spouse electing,
    # the second and no election.
    nothing = [0] * 6
    expected = {
        # The second-listed spouse elects in the second case, and the first has
        # nothing to give up. A case proposes a receipt only to the elector's
        # spouse, so the uncovered couple's child gets none.
        relinquished: nothing + [0, 0, 0, 0, 1_260, 0] + nothing,
        conditional_receipt: nothing + [0, 0, 0, 1_260, 0, 0] + nothing,
    }
    seen = []
    set_input = type(simulation).set_input

    def inspect_stored_amount(self, variable_name, period, value):
        set_input(self, variable_name, period, value)
        if self.branch_name == "marriage_allowance_cases" and (
            variable_name in expected
        ):
            stored = self.get_array(variable_name, period).tolist()
            assert stored == expected[variable_name]
            seen.append(variable_name)

    monkeypatch.setattr(type(simulation), "set_input", inspect_stored_amount)
    assert simulation.calculate("makes_marriage_allowance_election", YEAR).tolist() == [
        False,
        False,
        False,
        False,
        True,
        False,
    ]
    assert seen == [relinquished, conditional_receipt]


def test_cps_off_election_counterfactual_keeps_the_childs_tax(monkeypatch):
    situation = couple(YEAR, 30_000, child_age=17)
    situation["people"]["child"]["employment_income"] = {YEAR: 20_000}
    simulation = Simulation(situation=situation)
    simulation.set_input("uses_property_allowance", YEAR, [False] * 3)
    calculate = type(simulation).calculate
    receiving_tax = []

    def inspect_tax(self, variable_name=None, period=None, *args, **kwargs):
        value = calculate(self, variable_name, period, *args, **kwargs)
        if (
            self.branch_name == "marriage_allowance_cases"
            and variable_name == "income_tax_before_winter_fuel_payment_charge"
        ):
            # The second spouse elects in the second of the three copies.
            _, second_elects, _ = value.reshape(3, -1)
            receiving_tax.append(second_elects[2])
        return value

    monkeypatch.setattr(type(simulation), "calculate", inspect_tax)
    assert simulation.calculate("makes_marriage_allowance_election", YEAR).tolist() == [
        False,
        True,
        False,
    ]
    # The counterfactual proposes no receipt to the child, so their
    # tax there is their own (20,000 - 12,570) x 20% = 1,486.
    assert receiving_tax == pytest.approx([1_486])
    assert simulation.calculate("income_tax", YEAR) == pytest.approx([3_234, 0, 1_486])


@pytest.mark.parametrize(
    "name,amount",
    [("marriage_allowance", 1_260), ("marriage_allowance_tax_reduction", 252)],
)
@pytest.mark.parametrize("all_zero", [False, True])
def test_cps_off_supplied_statutory_awards_apply_to_the_whole_array(
    name, amount, all_zero
):
    simulation = Simulation(
        situation=households(
            couple(YEAR, 30_000, child_age=None),
            couple(YEAR, 30_000, child_age=None),
        )
    )
    simulation.set_input(name, YEAR, [0 if all_zero else amount, 0, 0, 0])
    assert (
        simulation.calculate("makes_marriage_allowance_election", YEAR).tolist()
        == [False] * 4
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_486 if all_zero else 3_234, 0, 3_486, 0]
    )


def test_cps_off_supplied_elections_apply_to_the_whole_array():
    simulation = Simulation(
        situation=households(
            couple(YEAR, 30_000, child_age=None),
            couple(YEAR, 30_000, child_age=None),
        )
    )
    simulation.set_input(
        "makes_marriage_allowance_election", YEAR, [False, True, False, False]
    )
    assert simulation.calculate("marriage_allowance", YEAR).tolist() == [1_260, 0, 0, 0]
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_234, 0, 3_486, 0]
    )
