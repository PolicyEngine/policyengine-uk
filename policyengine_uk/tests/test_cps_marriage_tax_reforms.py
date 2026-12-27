import numpy as np
import pytest
from policyengine_core import periods

from policyengine_uk import Simulation
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    create_expanded_ma_reform,
    create_marriage_tax_reform,
    create_marriage_neutral_income_tax_reform,
)
from policyengine_uk.utils.income_tax import (
    employee_pension_relief,
    personal_allowance_before_election,
)
from policyengine_uk.utils.supplied_inputs import (
    is_model_value,
    is_supplied_input,
    supplied_input,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.uses_property_allowance import (
    ceiling_bounds_the_charge,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEARS = (2025, 2026)
CPS = "gov.contrib.cps.marriage_tax_reforms"
SPAN = "2025-01-01.2026-12-31"
BASELINE_DEBIT = "cps_baseline_marriage_allowance_debit"
RESTORED_DEBIT = "cps_restored_statutory_debit"
PERSONAL_ALLOWANCE_AMOUNT = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
EXPANDED = {
    "expanded_ma.ma_rate": 1,
    "expanded_ma.remove_income_condition": True,
    "expanded_ma.max_child_age": 5,
}
FULL_TRANSFER_ALL = {**EXPANDED, "expanded_ma.max_child_age": 0}
NEUTRAL = {
    "marriage_neutral_it.neutralise_income_tax": True,
    "marriage_neutral_it.max_child_age": 5,
}
SUPPLIED_EMPLOYEE_PENSION = {
    "taxable_self_employment_income": 15_000,
    "employee_pension_contributions": 10_000,
    "pension_contributions_relief": 10_000,
    "personal_pension_contributions": 0,
}
SUPPLIED_NET_PAY = {
    "net_pay_pension_relief": 10_000,
    "pension_contributions_relief": 10_000,
}
SUPPLIED_RELIEF_AT_SOURCE = {
    "employee_pension_contributions": 2_000,
    "personal_pension_contributions": 3_600,
    "pension_contributions_relief": 3_600,
}


def couple(
    year, first, second=0, *, child_age=4, married=True, region="LONDON", freeze=True
):
    def inputs(values):
        if isinstance(values, (int, float)):
            values = {"employment_income": values}
        return {name: {year: value} for name, value in {"age": 40, **values}.items()}

    people = {"first": inputs(first), "second": inputs(second)}
    if child_age is not None:
        people["child"] = {"age": {year: child_age}}
    members = list(people)
    household = {"members": members, "region": {year: region}}
    benunit = {"members": members, "is_married": {year: married}}
    if freeze:
        household["household_benefits"] = {year: 0}
        benunit["child_benefit"] = {year: 0}
    return {
        "people": people,
        "benunits": {"couple": benunit},
        "households": {"home": household},
    }


def changes(settings):
    return {f"{CPS}.{name}": {SPAN: value} for name, value in settings.items()}


@pytest.mark.parametrize("year", YEARS)
def test_full_transfer_deducts_unused_allowance_from_taxable_income(year):
    situation = couple(year, 60_000)
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=changes(EXPANDED))

    assert reformed.calculate("income_tax", year) == pytest.approx([6_972, 0, 0])
    assert reformed.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [12_570, 0, 0]
    )
    assert reformed.calculate("marriage_allowance", year).tolist() == [0, 0, 0]
    assert reformed.calculate("marriage_allowance_tax_reduction", year).tolist() == [
        0,
        0,
        0,
    ]
    assert reformed.calculate("allowances", year) == pytest.approx([25_140, 0, 12_570])
    assert reformed.calculate("household_net_income", year) - baseline.calculate(
        "household_net_income", year
    ) == pytest.approx([4_460], abs=0.01)


@pytest.mark.parametrize(
    "earnings,allowances,transfer,tax",
    [
        (30_000, [12_570, 10_000], 10_000, 1_486),
        (30_000, [12_570, 0], 0, 3_486),
        (12_000, [0, 10_000], 10_000, 400),
    ],
    ids=("donor-allowance", "zero-donor-allowance", "zero-recipient-allowance"),
)
def test_full_transfer_uses_supplied_allowances(earnings, allowances, transfer, tax):
    year = 2026
    simulation = Simulation(
        situation=couple(year, earnings, child_age=None),
        reform=changes(FULL_TRANSFER_ALL),
    )
    simulation.set_input("personal_allowance", year, allowances)
    assert simulation.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [transfer, 0]
    )
    assert simulation.calculate("income_tax", year) == pytest.approx([tax, 0])


def test_full_transfer_applies_to_supplied_pre_reform_aggregate_allowances():
    """Both aggregates leave £4,860 taxable at 20% after one £12,570 receipt."""
    year = 2026
    situation = couple(year, 30_000)
    calculated = Simulation(situation=situation, reform=changes(EXPANDED))
    supplied = Simulation(situation=situation, reform=changes(EXPANDED))
    supplied.set_input("allowances", year, [12_570] * 3)
    assert calculated.calculate("income_tax", year) == pytest.approx([972, 0, 0])
    assert supplied.calculate("income_tax", year) == pytest.approx([972, 0, 0])
    for simulation in (calculated, supplied):
        assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [
            12_570,
            0,
            0,
        ]
        assert simulation.calculate("cps_effective_allowances", year).tolist() == [
            25_140,
            0,
            12_570,
        ]


def baseline_election_aggregate(situation, year):
    baseline = Simulation(situation=situation)
    aggregate = baseline.calculate("allowances", year)
    relinquished = baseline.calculate("marriage_allowance_relinquished", year)
    election = baseline.calculate("makes_marriage_allowance_election", year)
    # Giving up £1,260 costs the £5,000 earner nothing and saves £252.
    assert aggregate[:3].tolist() == [12_570, 11_310, 12_570]
    assert relinquished[:3].tolist() == [0, 1_260, 0]
    assert election[:3].tolist() == [False, True, False]
    debit = baseline_marriage_allowance_debit(baseline, year)
    return aggregate, relinquished, election, debit


def test_full_transfer_replaces_statutory_cut_in_supplied_baseline_aggregate():
    """£11,310 + £1,260 − £7,570 leaves the donor £5,000 and no tax.

    The recipient has £12,570 + £7,570 and pays £9,860 × 20% = £1,972.
    The uncovered donor keeps the £1,260 cut and the recipient saves £252.
    """
    year = 2026
    situation = households(
        couple(year, 30_000, 5_000), couple(year, 30_000, 5_000, child_age=5)
    )
    aggregate, relinquished, election, debit = baseline_election_aggregate(
        situation, year
    )
    calculated = Simulation(situation=situation, reform=changes(EXPANDED))
    supplied = Simulation(situation=situation, reform=changes(EXPANDED))
    supplied.set_input("allowances", year, aggregate)
    supplied.set_input(BASELINE_DEBIT, year, debit)
    assert debit.tolist() == [0, 1_260, 0, 0, 1_260, 0]
    for simulation in (calculated, supplied):
        simulation.set_input("marriage_allowance_relinquished", year, relinquished)
        simulation.set_input("makes_marriage_allowance_election", year, election)
        assert simulation.calculate("cps_effective_allowances", year).tolist() == [
            20_140,
            5_000,
            12_570,
            12_570,
            11_310,
            12_570,
        ]
        assert simulation.calculate("income_tax", year) == pytest.approx(
            [1_972, 0, 0, 3_234, 0, 0]
        )
    assert restored_statutory_debit(supplied, year, aggregate).tolist() == [
        0,
        1_260,
        0,
        0,
        0,
        0,
    ]


@pytest.mark.parametrize("transferable", [None, 1_000], ids=["statutory", "supplied"])
def test_full_transfer_replaces_statutory_cut_established_by_supplied_election(
    transferable,
):
    """Add back the election's £1,260 or £1,000 cut before giving £7,570.

    The donor retains £5,000 and the recipient pays £9,860 × 20% = £1,972.
    """
    year = 2026
    situation = couple(year, 30_000, 5_000)
    baseline = Simulation(situation=situation)
    simulation = Simulation(situation=situation, reform=changes(EXPANDED))
    if transferable is not None:
        for variant in (baseline, simulation):
            variant.set_input(
                "marriage_allowance_transferable_amount", year, [transferable] * 3
            )
    election = baseline.calculate("makes_marriage_allowance_election", year)
    aggregate = baseline.calculate("allowances", year)
    assert election.tolist() == [False, True, False]
    assert aggregate.tolist() == [12_570, 12_570 - (transferable or 1_260), 12_570]
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input("makes_marriage_allowance_election", year, election)
    debit = baseline_marriage_allowance_debit(baseline, year)
    assert debit.tolist() == [0, transferable or 1_260, 0]
    simulation.set_input(BASELINE_DEBIT, year, debit)
    np.testing.assert_array_equal(
        restored_statutory_debit(simulation, year, aggregate), debit
    )
    assert simulation.calculate("cps_effective_allowances", year).tolist() == [
        20_140,
        5_000,
        12_570,
    ]
    assert simulation.calculate("income_tax", year) == pytest.approx([1_972, 0, 0])


def baseline_marriage_allowance_debit(baseline, year):
    person = baseline.populations["person"]
    period = periods.period(year)
    own = baseline.calculate("personal_allowance", period)
    if supplied_input(person, "personal_allowance", period) is not None:
        return np.zeros_like(own)
    return (
        personal_allowance_before_election(
            person, period, baseline.tax_benefit_system.parameters
        )
        - own
    )


def round_trip_baseline_aggregate(situation, year, inputs, *, settings=EXPANDED):
    baseline = Simulation(situation=situation)
    simulation = Simulation(situation=situation, reform=changes(settings))
    for variant in (baseline, simulation):
        for name, value in inputs.items():
            variant.set_input(name, year, value)
    aggregate = baseline.calculate("allowances", year)
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input(
        BASELINE_DEBIT, year, baseline_marriage_allowance_debit(baseline, year)
    )
    return simulation, aggregate


def restored_statutory_debit(simulation, year, aggregate):
    effective = simulation.calculate("cps_effective_allowances", year)
    transfer = simulation.calculate("cps_personal_allowance_transfer", year)
    return effective - aggregate - transfer


@pytest.mark.parametrize(
    "name,evidence",
    [
        ("makes_marriage_allowance_election", [True, False, False]),
        ("marriage_allowance_relinquished", [1_260, 0, 0]),
    ],
    ids=("election", "relinquished"),
)
def test_full_transfer_restores_only_actual_tapered_statutory_cut(name, evidence):
    """£12,570 − (£124,000 − £100,000) / 2 leaves £570 before election.

    The £1,260 relinquishment floors the donor's allowance at zero, so
    the debit is £570. Neither spouse has spare allowance. After restoration,
    tax is £37,700 × 20% + (£124,000 − £570 − £37,700) × 40% = £41,832.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 124_000, 30_000), year, {name: evidence}
    )
    assert aggregate.tolist() == [0, 12_570, 12_570]
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == [570, 0, 0]
    assert simulation.calculate("income_tax", year)[0] == pytest.approx(41_832)


@pytest.mark.parametrize(
    "name,evidence,own_allowance,donor_tax",
    [
        ("makes_marriage_allowance_election", [False, True, False], 12_570, 1_486),
        ("marriage_allowance_relinquished", [0, 1_260, 0], 12_570, 1_486),
        ("makes_marriage_allowance_election", [False, True, False], 0, 4_000),
    ],
    ids=("election", "relinquished", "explicit-zero"),
)
def test_full_transfer_does_not_restore_absent_cut_with_supplied_personal_allowance(
    name, evidence, own_allowance, donor_tax
):
    """The supplied whole array bypasses the allowance formula, so the debit is £0.

    The £20,000 donor pays (£20,000 − £12,570) × 20% = £1,486 with a
    £12,570 allowance, or £20,000 × 20% = £4,000 with an explicit zero.
    Neither spouse has spare allowance in either case.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 30_000, 20_000),
        year,
        {name: evidence, "personal_allowance": [own_allowance] * 3},
    )
    assert aggregate.tolist() == [own_allowance] * 3
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == [0] * 3
    assert simulation.calculate("income_tax", year)[1] == pytest.approx(donor_tax)


def test_full_transfer_clips_supplied_transferable_amount_to_own_allowance():
    """The £20,000 election floors the donor's £12,570 allowance at £0.

    The actual debit is £12,570. There is no spare allowance to transfer,
    so the donor pays (£20,000 − £12,570) × 20% = £1,486.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 30_000, 20_000),
        year,
        {
            "makes_marriage_allowance_election": [False, True, False],
            "marriage_allowance_transferable_amount": [20_000] * 3,
        },
    )
    assert aggregate.tolist() == [12_570, 0, 12_570]
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == [
        0,
        12_570,
        0,
    ]
    assert simulation.calculate("income_tax", year)[1] == pytest.approx(1_486)


@pytest.mark.parametrize(
    "name,income",
    [
        ("adjusted_net_income", 124_000),
        ("adjusted_net_income", 130_000),
        ("net_income", 124_000),
    ],
    ids=("supplied-ani", "supplied-ani-zero-floor", "supplied-net-income"),
)
def test_full_transfer_cut_uses_supplied_baseline_income(name, income):
    """Income of £124,000 or £130,000 could imply £570 or £0 of source debit.

    The £1,260 relinquishment is above both amounts and requires the actual
    debit even when the supplied income would give the same result.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(year, 90_000, 20_000),
        reform=changes({**EXPANDED, **NEUTRAL}),
    )
    simulation.set_input(name, year, [income, 20_000, 0])
    if name == "adjusted_net_income":
        simulation.set_input("net_income", year, [90_000, 20_000, 0])
    simulation.set_input("marriage_allowance_relinquished", year, [1_260, 0, 0])
    simulation.set_input("allowances", year, [0, 12_570, 12_570])
    with pytest.raises(ValueError, match=BASELINE_DEBIT) as error:
        simulation.calculate("cps_effective_allowances", year)
    assert "allowances" in str(error.value)
    assert "marriage_allowance_relinquished" in str(error.value)
    assert "1 covered row" in str(error.value)
    assert "explicit 0" in str(error.value)


@pytest.mark.parametrize(
    "income,debit", [(124_000, 570), (130_000, 0)], ids=("partial", "zero-floor")
)
def test_full_transfer_restores_captured_debit_with_supplied_ani(income, debit):
    """At £124,000 ANI, £12,570 − £24,000 / 2 leaves a £570 debit.

    At £130,000 ANI, £12,570 − £30,000 / 2 falls below zero, so the debit
    is £0. A supplied ANI takes precedence over £90,000 of net income.
    """
    year = 2026
    inputs = {
        "adjusted_net_income": [income, 20_000, 0],
        "net_income": [90_000, 20_000, 0],
        "marriage_allowance_relinquished": [1_260, 0, 0],
    }
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 90_000, 20_000),
        year,
        inputs,
        settings={**EXPANDED, **NEUTRAL},
    )
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        False,
        False,
        False,
    ]
    assert simulation.calculate("adjusted_net_income", year).tolist() == [
        income,
        20_000,
        0,
    ]
    assert aggregate.tolist() == [0, 12_570, 12_570]
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == [
        debit,
        0,
        0,
    ]


def test_baseline_debit_survives_input_dataframe_round_trip():
    """£12,570 − £24,000 / 2 leaves £570 for the £1,260 cut to consume.

    Restoring £570 leaves £123,430 taxable. Tax is £37,700 × 20%
    + (£123,430 − £37,700) × 40% = £41,832.
    """
    year = 2026
    reform = changes(EXPANDED)
    simulation = Simulation(situation=couple(year, 124_000, 30_000), reform=reform)
    simulation.set_input("allowances", year, [0, 12_570, 12_570])
    simulation.set_input("marriage_allowance_relinquished", year, [1_260, 0, 0])
    missing = simulation.tax_benefit_system.get_variable(BASELINE_DEBIT).default_value
    provenance = [570, 0, missing]
    simulation.set_input(BASELINE_DEBIT, year, provenance)
    frame = simulation.to_input_dataframe()
    np.testing.assert_array_equal(frame[f"{BASELINE_DEBIT}__{year}"], provenance)
    # A situation sets no identifier inputs, and the loader needs them.
    frame[f"person_id__{year}"] = [1, 2, 3]
    frame[f"person_benunit_id__{year}"] = [1, 1, 1]
    frame[f"person_household_id__{year}"] = [1, 1, 1]

    reloaded = Simulation(dataset=frame, reform=reform)
    for variant in (simulation, reloaded):
        np.testing.assert_array_equal(
            variant.get_array(BASELINE_DEBIT, year), provenance
        )
        assert variant.calculate(RESTORED_DEBIT, year).tolist() == [570, 0, 0]
        assert variant.calculate("income_tax", year)[0] == pytest.approx(41_832)


def test_baseline_debit_requires_each_covered_donor_row():
    """Each £124,000 donor has £12,570 − £24,000 / 2 = £570 to restore.

    A debit supplied on the first donor's row leaves the second missing.
    With both rows supplied, each pays £37,700 × 20% + £85,730 × 40%
    = £41,832 after restoring £570.
    """
    year = 2026
    situation = households(couple(year, 124_000, 30_000), couple(year, 124_000, 30_000))
    situation["people"]["first_0"][BASELINE_DEBIT] = {year: 570}
    simulation = Simulation(situation=situation, reform=changes(EXPANDED))
    simulation.set_input("allowances", year, [0, 12_570, 12_570] * 2)
    simulation.set_input("marriage_allowance_relinquished", year, [1_260, 0, 0] * 2)
    missing = simulation.tax_benefit_system.get_variable(BASELINE_DEBIT).default_value
    assert simulation.get_array(BASELINE_DEBIT, year).tolist() == [
        570,
        missing,
        missing,
        missing,
        missing,
        missing,
    ]
    with pytest.raises(ValueError, match=BASELINE_DEBIT) as error:
        simulation.calculate(RESTORED_DEBIT, year)
    assert "1 covered row" in str(error.value)
    simulation.set_input(BASELINE_DEBIT, year, [570, missing, missing] * 2)
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [570, 0, 0] * 2
    assert simulation.calculate("income_tax", year)[[0, 3]] == pytest.approx(
        [41_832, 41_832]
    )


@pytest.mark.parametrize(
    "evidence,values",
    [
        ("makes_marriage_allowance_election", [False, False, False, True, False]),
        ("marriage_allowance_relinquished", [0, 0, 0, 1_260, 0]),
    ],
    ids=("election", "relinquished"),
)
def test_baseline_debit_ignores_uncovered_rows_and_false_elections(evidence, values):
    """Only covered spouses with something relinquished need a debit.

    The full transfer covers the first couple, who have a four-year-old, and
    the supplied evidence gives their donor nothing to relinquish, so £0 is
    restored with no debit. It does not cover the childless second couple,
    so their £1,260 and the stray £570 debit beside it are ignored.
    """
    year = 2026
    situation = households(
        couple(year, 30_000, 20_000), couple(year, 30_000, 20_000, child_age=None)
    )
    simulation = Simulation(situation=situation, reform=changes(EXPANDED))
    simulation.set_input("allowances", year, [12_570] * 5)
    simulation.set_input(evidence, year, values)
    simulation.set_input(BASELINE_DEBIT, year, [-1, -1, -1, 570, -1])
    covered = simulation.calculate("cps_uses_full_personal_allowance_transfer", year)
    assert covered.tolist() == [True, True, False, False, False]
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [0] * 5


def test_baseline_debit_changes_nothing_with_cps_off():
    """Only the CPS full transfer reads the debit input.

    With the reform off, supplying £570 beside a captured total and a £1,260
    relinquishment leaves every allowance and tax unchanged. The input is
    registered in the baseline so that a DataFrame reload keeps it.
    """
    year = 2026
    situation = couple(year, 124_000, 30_000)
    plain = Simulation(situation=situation)
    with_debit = Simulation(situation=situation)
    for variant in (plain, with_debit):
        variant.set_input("allowances", year, [0, 12_570, 12_570])
        variant.set_input("marriage_allowance_relinquished", year, [1_260, 0, 0])
    with_debit.set_input(BASELINE_DEBIT, year, [570, 0, 0])
    assert BASELINE_DEBIT in plain.tax_benefit_system.variables
    assert RESTORED_DEBIT not in plain.tax_benefit_system.variables
    for name in (
        "personal_allowance",
        "allowances",
        "marriage_allowance",
        "uses_property_allowance",
        "income_tax",
    ):
        np.testing.assert_array_equal(
            with_debit.calculate(name, year), plain.calculate(name, year)
        )


def test_baseline_debit_with_changed_personal_allowance_parameters():
    """At £124,000 ANI the source's tapered allowance is £12,570 − £12,000.

    The CPS standard allowance of £13,070 would leave £1,070. The source's
    £570 debit leaves £123,430 taxable, so the donor pays £7,540 + £34,292.
    """
    year = 2026
    situation = couple(year, 124_000, 30_000)
    baseline = Simulation(situation=situation)
    reform = {
        **changes(EXPANDED),
        PERSONAL_ALLOWANCE_AMOUNT: {SPAN: 13_070},
    }
    simulation = Simulation(situation=situation, reform=reform)
    for variant in (baseline, simulation):
        variant.set_input("adjusted_net_income", year, [124_000, 30_000, 0])
        variant.set_input("marriage_allowance_relinquished", year, [1_260, 0, 0])
    aggregate = baseline.calculate("allowances", year)
    assert aggregate.tolist() == [0, 12_570, 12_570]
    simulation.set_input("allowances", year, aggregate)
    with pytest.raises(ValueError, match=BASELINE_DEBIT):
        simulation.calculate("cps_effective_allowances", year)
    debit = baseline_marriage_allowance_debit(baseline, year)
    assert debit.tolist() == [570, 0, 0]
    simulation.set_input(BASELINE_DEBIT, year, debit)
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [570, 0, 0]
    assert simulation.calculate("income_tax", year)[0] == pytest.approx(41_832)


def test_baseline_debit_with_changed_adjusted_net_income():
    """The source leaves £12,570 − £24,000 / 2 = £570 to cut at £124,000 ANI.

    The CPS ANI of £123,000 would leave £1,070. A supplied ANI also sets net
    income (net_income.py), so taxable income is £123,000 less the restored
    source's £570, and tax is £7,540 + (£122,430 − £37,700) × 40% = £41,432.
    Restoring £1,070 instead would give £41,232.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 124_000, 30_000),
        year,
        {
            "adjusted_net_income": [124_000, 30_000, 0],
            "marriage_allowance_relinquished": [1_260, 0, 0],
        },
    )
    simulation.set_input("adjusted_net_income", year, [123_000, 30_000, 0])
    assert aggregate.tolist() == [0, 12_570, 12_570]
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == [570, 0, 0]
    assert simulation.calculate("income_tax", year)[0] == pytest.approx(41_432)


def test_full_transfer_cut_uses_2015_fixed_transferable_amount():
    """The fixed £1,060 election leaves £15,000 − £1,060 = £13,940.

    Neither spouse has unused allowance. Restoring £1,060 takes the
    supplied £13,940 total back to £15,000.
    """
    year = 2015
    historical_span = "2015-01-01.2015-12-31"
    situation = couple(year, 20_000, 30_000)
    policy = {PERSONAL_ALLOWANCE_AMOUNT: {historical_span: 15_000}}
    reform = {
        **policy,
        **{
            f"{CPS}.{name}": {SPAN: value, historical_span: value}
            for name, value in EXPANDED.items()
        },
    }
    baseline = Simulation(situation=situation, reform=policy)
    simulation = Simulation(situation=situation, reform=reform)
    for variant in (baseline, simulation):
        variant.set_input(
            "makes_marriage_allowance_election", year, [True, False, False]
        )
    aggregate = baseline.calculate("allowances", year)
    assert aggregate.tolist() == [13_940, 15_000, 15_000]
    debit = baseline_marriage_allowance_debit(baseline, year)
    assert debit.tolist() == [1_060, 0, 0]
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input(BASELINE_DEBIT, year, debit)
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [1_060, 0, 0]
    assert simulation.calculate("cps_effective_allowances", year).tolist() == [
        15_000,
        15_000,
        15_000,
    ]


def test_fractional_baseline_debit_accepts_source_rounding():
    """£12,570 less the float32 £1,000.030029296875 stores £11,569.9697265625.

    Subtraction from the pre-election £12,570 captures £1,000.0302734375.
    Restoring it takes the donor's total back to £12,570.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 20_000, 30_000),
        year,
        {"marriage_allowance_relinquished": [1_000.03, 0, 0]},
    )
    assert aggregate.tolist() == [11_569.9697265625, 12_570, 12_570]
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [
        1_000.0302734375,
        0,
        0,
    ]
    assert simulation.calculate("cps_effective_allowances", year).tolist() == [
        12_570,
        12_570,
        12_570,
    ]


def test_fractional_baseline_debit_accepts_source_rounding_with_larger_allowance():
    """A £20,000 allowance less £1,000.05 stores as £18,999.94921875.

    float32 holds the £1,000.05 relinquishment as £1,000.04998779296875, so
    the captured debit of £1,000.05078125 exceeds it by £0.00079345703125,
    less than half a float32 step at £18,999 (£0.0009765625). Neither spouse
    has unused allowance, and restoring the debit takes the donor's total back
    to £20,000.
    """
    year = 2026
    situation = couple(year, 30_000, 40_000)
    policy = {PERSONAL_ALLOWANCE_AMOUNT: {SPAN: 20_000}}
    baseline = Simulation(situation=situation, reform=policy)
    simulation = Simulation(situation=situation, reform={**policy, **changes(EXPANDED)})
    for variant in (baseline, simulation):
        variant.set_input("marriage_allowance_relinquished", year, [1_000.05, 0, 0])
    aggregate = baseline.calculate("allowances", year)
    assert aggregate.tolist() == [18_999.94921875, 20_000, 20_000]
    debit = baseline_marriage_allowance_debit(baseline, year)
    assert debit.tolist() == [1_000.05078125, 0, 0]
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input(BASELINE_DEBIT, year, debit)
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [
        1_000.05078125,
        0,
        0,
    ]
    assert simulation.calculate("cps_effective_allowances", year).tolist() == [
        20_000,
        20_000,
        20_000,
    ]


@pytest.mark.parametrize(
    "source_evidence,values",
    [
        ("marriage_allowance_relinquished", [1_500, 0, 0]),
        ("marriage_allowance_transferable_amount", [1_500, 1_500, 1_500]),
    ],
    ids=("relinquished", "transferable"),
)
def test_baseline_debit_uses_source_transferable_amount_when_policy_differs(
    source_evidence, values
):
    """A £15,000 source allowance makes the statutory transfer £1,500.

    The CPS simulation keeps the £12,570 allowance, whose statutory transfer
    is £1,260. An election alone therefore bounds the debit at £1,260 and
    rejects the source's £1,500. Supplying the source's relinquished or
    transferable amount accepts it.
    """
    year = 2026
    situation = couple(year, 20_000, 30_000)
    baseline = Simulation(
        situation=situation, reform={PERSONAL_ALLOWANCE_AMOUNT: {SPAN: 15_000}}
    )
    election = [True, False, False]
    baseline.set_input("makes_marriage_allowance_election", year, election)
    relinquished = baseline.calculate("marriage_allowance_relinquished", year)
    assert relinquished.tolist() == [1_500, 0, 0]
    aggregate = baseline.calculate("allowances", year)
    assert aggregate.tolist() == [13_500, 15_000, 15_000]
    debit = baseline_marriage_allowance_debit(baseline, year)
    assert debit.tolist() == [1_500, 0, 0]

    def target():
        simulation = Simulation(situation=situation, reform=changes(EXPANDED))
        simulation.set_input("allowances", year, aggregate)
        simulation.set_input("makes_marriage_allowance_election", year, election)
        simulation.set_input(BASELINE_DEBIT, year, debit)
        return simulation

    with pytest.raises(ValueError, match="exceeds the established relinquished"):
        target().calculate(RESTORED_DEBIT, year)
    simulation = target()
    simulation.set_input(source_evidence, year, values)
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [1_500, 0, 0]


@pytest.mark.parametrize(
    "relinquished,debit,message",
    [
        (None, None, "makes_marriage_allowance_election"),
        (1_260, [-1, 0, 0], f"missing {BASELINE_DEBIT}"),
        (1_260, [np.inf, 0, 0], "must be finite"),
        (1_260, [1_260.01, 0, 0], "exceeds the established relinquished amount"),
        (None, [570, 0, 0], "no established relinquished amount"),
        (1_260, [570, 1, 0], "no established relinquished amount"),
    ],
    ids=(
        "missing",
        "negative",
        "nonfinite",
        "over-relinquished",
        "positive-without-evidence",
        "positive-on-zero-relinquishment-row",
    ),
)
def test_baseline_debit_validation(relinquished, debit, message):
    """A £1,260 election can restore the £570 that a £124,000 donor lost.

    The supplied debit must be finite, at least £0 and at most £1,260.
    A spouse with no established relinquishment has £0 to restore.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(year, 124_000, 30_000), reform=changes(EXPANDED)
    )
    simulation.set_input("allowances", year, [0, 12_570, 12_570])
    if relinquished is not None:
        simulation.set_input(
            "marriage_allowance_relinquished", year, [relinquished, 0, 0]
        )
    if debit is None:
        simulation.set_input(
            "makes_marriage_allowance_election", year, [True, False, False]
        )
    else:
        simulation.set_input(BASELINE_DEBIT, year, debit)
    with pytest.raises(ValueError, match=message):
        simulation.calculate("cps_effective_allowances", year)
    expected = [570, 0, 0] if relinquished is not None or debit is None else [0] * 3
    simulation.set_input(BASELINE_DEBIT, year, expected)
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == expected


def test_baseline_debit_rejects_personal_allowance_supplied_after_the_fact():
    """The £1,260 cut took the donor's £570 to £0 in the source total.

    Supplying £570 of own Personal Allowance afterwards leaves the £0
    total intact, so it cannot be reconciled with a claimed £570 debit.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 124_000, 30_000),
        year,
        {"marriage_allowance_relinquished": [1_260, 0, 0]},
    )
    assert aggregate.tolist() == [0, 12_570, 12_570]
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [570, 0, 0]
    simulation.set_input("personal_allowance", year, [570, 12_570, 12_570])
    with pytest.raises(ValueError, match="personal_allowance is supplied"):
        simulation.calculate("cps_effective_allowances", year)


def test_baseline_debit_bypasses_the_whole_supplied_personal_allowance_array():
    """A £570 allowance on one row supplies £0 on each omitted row.

    Both source allowances bypass the £1,260 statutory cut. Restoring £0
    keeps £570 for the first donor and £0 for the second donor.
    """
    year = 2026
    situation = couple(year, 124_000, 30_000)
    situation["people"]["first"]["personal_allowance"] = {year: 570}
    simulation, aggregate = round_trip_baseline_aggregate(
        situation, year, {"marriage_allowance_relinquished": [1_260, 1_260, 0]}
    )
    assert aggregate.tolist() == [570, 0, 0]
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == [0, 0, 0]


@pytest.mark.parametrize(
    "donor_allowance,relinquished",
    [(12_570, None), (11_310, None), (12_570, 0)],
    ids=["undebited", "debited", "explicit-zero"],
)
def test_supplied_aggregate_without_supplied_cut_uses_signed_transfer_only(
    donor_allowance,
    relinquished,
):
    """£7,570 goes to the recipient, who pays (£30,000 − £20,140) × 20%.

    The donor keeps £5,000 or £3,740 and pays 20% of any uncovered income.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(year, 30_000, 5_000), reform=changes(EXPANDED)
    )
    simulation.set_input("allowances", year, [12_570, donor_allowance, 12_570])
    if relinquished is not None:
        simulation.set_input(
            "marriage_allowance_relinquished", year, [0, relinquished, 0]
        )
        simulation.set_input(
            "makes_marriage_allowance_election", year, [False, True, False]
        )
    assert simulation.calculate("cps_effective_allowances", year).tolist() == [
        20_140,
        donor_allowance - 7_570,
        12_570,
    ]
    assert restored_statutory_debit(
        simulation, year, [12_570, donor_allowance, 12_570]
    ).tolist() == [0, 0, 0]
    assert simulation.calculate("income_tax", year) == pytest.approx(
        [1_972, (12_570 - donor_allowance) * 0.20, 0]
    )


def test_full_transfer_preserves_an_explicit_zero_recipient_total():
    """Only the £12,570 receipt reduces the recipient's £30,000 of earnings."""
    year = 2026
    simulation = Simulation(situation=couple(year, 30_000), reform=changes(EXPANDED))
    simulation.set_input("allowances", year, [0, 12_570, 12_570])
    assert simulation.calculate("income_tax", year) == pytest.approx([3_486, 0, 0])
    assert simulation.calculate("allowances", year).tolist() == [0, 12_570, 12_570]
    assert simulation.calculate("cps_personal_allowance_transfer", year).tolist() == [
        12_570,
        -12_570,
        0,
    ]
    assert simulation.calculate("cps_effective_allowances", year).tolist() == [
        12_570,
        0,
        12_570,
    ]


@pytest.mark.parametrize(
    "donors, message",
    [
        ([0], "on 1 covered row after"),
        ([12_569.99], "on 1 covered row after"),
        ([0, 12_570, 12_569.99], "on 2 covered rows after"),
    ],
    ids=("zero", "penny-short", "two-of-three"),
)
def test_full_transfer_rejects_an_insufficient_supplied_donor_total(donors, message):
    year = 2026
    families = households(*(couple(year, 30_000) for _ in donors))
    simulation = Simulation(situation=families, reform=changes(EXPANDED))
    totals = [amount for donor in donors for amount in (12_570, donor, 12_570)]
    simulation.set_input("allowances", year, totals)
    with pytest.raises(ValueError, match=message):
        simulation.calculate("cps_effective_allowances", year)


def test_held_total_cannot_cover_a_new_transfer_after_a_pay_cut():
    """The original £570 debit cannot cover the new £7,570 transfer."""
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(year, 124_000, 60_000),
        year,
        {"marriage_allowance_relinquished": [1_260, 0, 0]},
    )
    simulation.set_input("employment_income", year, [5_000, 60_000, 0])
    assert aggregate.tolist() == [0, 12_570, 12_570]
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [570, 0, 0]
    assert simulation.calculate("cps_personal_allowance_transfer", year).tolist() == [
        -7_570,
        7_570,
        0,
    ]
    with pytest.raises(ValueError, match="Recalculate allowances"):
        simulation.calculate("income_tax", year)


def test_higher_allowance_can_exhaust_a_supplied_total_without_a_debit():
    year = 2026
    reform = {**changes(EXPANDED), PERSONAL_ALLOWANCE_AMOUNT: {SPAN: 13_070}}
    simulation = Simulation(situation=couple(year, 30_000), reform=reform)
    simulation.set_input("allowances", year, [12_570] * 3)
    assert simulation.calculate(RESTORED_DEBIT, year).tolist() == [0, 0, 0]
    with pytest.raises(ValueError, match="transfer exceeds the donor's supplied"):
        simulation.calculate("income_tax", year)


def test_full_transfer_applies_to_supplied_aggregate_allowances_in_a_mixed_population():
    """£972 covered; the uncovered couple keeps the baseline's treatment.

    A supplied allowances total is one the cut cannot lower, so the model
    makes no statutory election for the uncovered couple, with or without
    the reform, and the £30,000 earner pays (30,000 − 12,570) × 20% = £3,486.
    """
    year = 2026
    situation = households(
        couple(year, 30_000),
        couple(year, 30_000, 12_000, child_age=5),
    )
    reformed = Simulation(situation=situation, reform=changes(EXPANDED))
    baseline = Simulation(situation=situation)
    for simulation in (reformed, baseline):
        simulation.set_input("allowances", year, [12_570] * 6)

    assert reformed.calculate("income_tax", year) == pytest.approx(
        [972, 0, 0, 3_486, 0, 0]
    )
    assert not reformed.calculate("makes_marriage_allowance_election", year).any()
    assert reformed.calculate("cps_full_marriage_allowance", year).tolist() == [
        12_570,
        0,
        0,
        0,
        0,
        0,
    ]
    for name in (
        "income_tax",
        "marriage_allowance_tax_reduction",
        "makes_marriage_allowance_election",
    ):
        np.testing.assert_array_equal(
            reformed.calculate(name, year)[3:], baseline.calculate(name, year)[3:]
        )


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize(
    "first,second,transfer,tax",
    [(30_000, 12_569.50, 0.50, 3_485.90), (125_140, 0, 12_570, 37_488)],
)
def test_full_transfer_preserves_the_unused_amount_after_taper(
    year, first, second, transfer, tax
):
    reformed = Simulation(
        situation=couple(year, first, second), reform=changes(EXPANDED)
    )
    assert reformed.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [transfer, 0, 0]
    )
    assert reformed.calculate("income_tax", year) == pytest.approx(
        [tax, 0, 0], abs=0.01
    )


@pytest.mark.parametrize("year", YEARS)
def test_two_spouses_who_need_no_allowance_keep_their_own_allowances(year):
    reformed = Simulation(situation=couple(year, 0, 0), reform=changes(EXPANDED))
    assert np.all(reformed.calculate("cps_full_marriage_allowance", year) == 0)
    assert np.all(reformed.calculate("marriage_allowance", year) == 0)
    assert reformed.calculate("allowances", year).tolist() == [12_570, 12_570, 12_570]
    assert np.all(reformed.calculate("income_tax", year) == 0)


@pytest.mark.parametrize(
    "first,second,transfer,own_allowance,recipient_allowances,recipient_tax",
    [
        # CPS p. 25: (60,000 - 12,570 - 12,570) x 20% = 6,972.
        # The paper transposes two digits in its printed 6,792.
        (60_000, 0, 12_570, 12_570, 25_140, 6_972),
        # Spare PA = 12,570 - 5,000 = 7,570. Taxable income = 60,000 -
        # 12,570 - 7,570 = 39,860. Tax = 37,700 x 20% + 2,160 x 40% = 8,404.
        (60_000, 5_000, 7_570, 12_570, 20_140, 8_404),
        # CPS p. 27: the earner's own PA is zero, but the received 12,570
        # is not tapered. Taxable income = 150,000 - 12,570 = 137,430.
        # Tax = 37,700 x 20% + 87,440 x 40% + 12,290 x 45% = 48,046.50.
        (150_000, 0, 12_570, 0, 12_570, 48_046.50),
    ],
)
def test_full_transfer_for_all_married_couples(
    first, second, transfer, own_allowance, recipient_allowances, recipient_tax
):
    year = 2026
    simulation = Simulation(
        situation=couple(year, first, second, child_age=None),
        reform=changes(FULL_TRANSFER_ALL),
    )
    assert simulation.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [transfer, 0]
    )
    assert simulation.calculate(
        "cps_personal_allowance_transfer", year
    ) == pytest.approx([transfer, -transfer])
    assert simulation.calculate("personal_allowance", year) == pytest.approx(
        [own_allowance, 12_570]
    )
    assert simulation.calculate("allowances", year) == pytest.approx(
        [recipient_allowances, second]
    )
    assert simulation.calculate("income_tax", year) == pytest.approx(
        [recipient_tax, 0], abs=0.01
    )


@pytest.mark.parametrize(
    "deduction",
    [
        "employee_pension_contributions",
        "charitable_investment_gifts",
        "covenanted_payments",
        "other_deductions",
    ],
)
def test_full_transfer_uses_the_donors_income_at_step_3(deduction):
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            60_000,
            {"employment_income": 15_000, deduction: 5_000},
            child_age=None,
        ),
        reform=changes(FULL_TRANSFER_ALL),
    )
    # The donor uses £15,000 - £5,000 = £10,000 of PA and gives up £2,570.
    # The recipient owes £37,700 x 20% + £7,160 x 40% = £10,404.
    assert simulation.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [2_570, 0]
    )
    assert simulation.calculate("income_tax", year) == pytest.approx([10_404, 0])


def test_full_transfer_includes_employee_pension_relief_beyond_wages():
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            60_000,
            {
                "employment_income": 5_000,
                "self_employment_income": 15_000,
                "taxable_self_employment_income": 15_000,
                "employee_pension_contributions": 10_000,
            },
            child_age=None,
        ),
        reform=changes(FULL_TRANSFER_ALL),
    )
    assert simulation.calculate("net_pay_pension_relief", year).tolist() == [0, 5_000]
    assert simulation.calculate("pension_contributions_relief", year).tolist() == [
        0,
        10_000,
    ]
    assert simulation.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [2_570, 0]
    )
    assert simulation.calculate("income_tax", year) == pytest.approx([10_404, 0])


@pytest.mark.parametrize("pay_name", ("employment_income", "taxable_employment_income"))
def test_full_transfer_uses_supplied_employee_relief_with_supplied_taxable_profit(
    pay_name,
):
    """The donor uses £20,000 − £10,000 = £10,000 of their allowance.

    The £2,570 transfer leaves the recipient with £44,860 taxable income.
    Their tax is £37,700 × 20% + £7,160 × 40% = £10,404.
    """
    year = 2026
    situation = households(
        couple(
            year,
            {pay_name: 60_000},
            {**SUPPLIED_EMPLOYEE_PENSION, pay_name: 5_000},
        ),
        couple(
            year,
            {pay_name: 30_000},
            {
                "taxable_property_income": 14_000,
                "employee_pension_contributions": 2_000,
                "personal_pension_contributions": 3_600,
                "pension_contributions_relief": 3_600,
            },
            child_age=5,
        ),
    )
    simulation = Simulation(situation=situation, reform=changes(EXPANDED))
    baseline = Simulation(situation=situation)

    assert simulation.calculate("pension_contributions_relief", year)[:3].tolist() == [
        0,
        10_000,
        0,
    ]
    assert simulation.calculate("net_pay_pension_relief", year)[:3].tolist() == [
        0,
        5_000,
        0,
    ]
    assert simulation.calculate("net_income", year)[:3].tolist() == [60_000, 20_000, 0]
    for name, expected in (
        ("cps_full_marriage_allowance", [2_570, 0, 0]),
        ("cps_personal_allowance_transfer", [2_570, -2_570, 0]),
        ("allowances", [15_140, 20_000, 12_570]),
        ("income_tax", [10_404, 0, 0]),
    ):
        actual = simulation.calculate(name, year)
        assert actual[:3] == pytest.approx(expected)
        if name.startswith("cps_"):
            assert actual[3:].tolist() == [0, 0, 0]
        else:
            np.testing.assert_array_equal(
                actual[3:], baseline.calculate(name, year)[3:]
            )


def test_full_transfer_does_not_depend_on_supplying_gross_trading_income():
    """The same £15,000 of taxable profit and £10,000 of relief give the
    same £2,570 transfer and £10,404 tax with or without gross trading income.
    """
    year = 2026
    donor = {**SUPPLIED_EMPLOYEE_PENSION, "employment_income": 5_000}
    with_gross = Simulation(
        situation=couple(year, 60_000, {**donor, "self_employment_income": 15_000}),
        reform=changes(EXPANDED),
    )
    taxable_only = Simulation(
        situation=couple(year, 60_000, donor),
        reform=changes(EXPANDED),
    )
    for name, expected in (
        ("cps_full_marriage_allowance", [2_570, 0, 0]),
        ("income_tax", [10_404, 0, 0]),
    ):
        assert with_gross.calculate(name, year) == pytest.approx(expected)
        assert taxable_only.calculate(name, year) == pytest.approx(expected)


def test_full_transfer_uses_taxable_profit_to_classify_supplied_mixed_pension_relief():
    """£20,000 of known earnings can relieve all £10,000 of net pay.

    Employee relief could account for £9,000 to £10,000 of the supplied
    £12,000. The known earnings support £10,000, leaving £2,000 at source.
    The donor uses £20,000 − £10,000 of their £12,570 Personal Allowance.
    The £2,570 transfer leaves £44,860 taxable and £10,404 of recipient tax.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            60_000,
            {
                **SUPPLIED_EMPLOYEE_PENSION,
                "employment_income": 5_000,
                "pension_contributions_relief": 12_000,
                "personal_pension_contributions": 3_000,
            },
        ),
        reform=changes(EXPANDED),
    )
    assert simulation.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [2_570, 0, 0]
    )
    assert simulation.calculate("income_tax", year) == pytest.approx([10_404, 0, 0])


@pytest.mark.parametrize("taxable_earnings", (False, True))
@pytest.mark.parametrize(
    "net_pay,total,employee,personal,expected",
    [
        (False, False, False, False, (0, 0)),
        (False, False, False, True, (0, 0)),
        (False, False, True, False, (0, 2_000)),
        (False, False, True, True, (0, 2_000)),
        (False, True, False, False, (0, 0)),
        (False, True, False, True, (0, 0)),
        (False, True, True, False, (7_000, 7_000)),
        (False, True, True, True, (2_000, 7_000)),
        (True, False, False, False, (0, 0)),
        (True, False, False, True, (3_600, 3_600)),
        (True, False, True, False, (0, 2_000)),
        (True, False, True, True, (3_600, 3_600)),
        (True, True, False, False, (6_000, 6_000)),
        (True, True, False, True, (6_000, 6_000)),
        (True, True, True, False, (7_000, 7_000)),
        (True, True, True, True, (6_000, 7_000)),
    ],
)
def test_employee_pension_relief_with_supplied_and_calculated_inputs(
    net_pay, total, employee, personal, expected, taxable_earnings
):
    """Check input provenance with omitted earnings and taxable-only earnings.

    The £2,000 of taxable pay counts in both paths. The £5,000 of supplied
    taxable profit supports splitting a supplied total (£7,000), while the
    total's own formula uses gross profit before losses (zero here). A known
    £6,000 net-pay amount survives up to the relief actually in allowances.
    With no known net pay or earnings, £10,000 of employee contributions can
    account for £7,000 less the £5,000 of personal contributions, if supplied.
    """
    year = 2026
    inputs = {
        name: value
        for supplied, name, value in (
            (net_pay, "net_pay_pension_relief", 6_000),
            (total, "pension_contributions_relief", 7_000),
            (employee, "employee_pension_contributions", 10_000),
            (personal, "personal_pension_contributions", 5_000),
            (taxable_earnings, "taxable_employment_income", 2_000),
            (taxable_earnings, "taxable_self_employment_income", 5_000),
        )
        if supplied
    }
    simulation = Simulation(situation=couple(year, inputs), reform=changes(EXPANDED))
    relief = employee_pension_relief(
        simulation.populations["person"],
        periods.period(year),
        simulation.tax_benefit_system.parameters,
    )
    assert relief == pytest.approx([expected[taxable_earnings], 0, 0])


def test_full_transfer_preserves_supplied_net_pay_relief_without_contributions():
    """£20,000 less £10,000 of net pay leaves £2,570 of unused allowance.

    The recipient has £60,000 − £15,140 = £44,860 taxable. Tax is
    £37,700 × 20% + £7,160 × 40% = £10,404.
    """
    year = 2026
    donor = {"employment_income": 20_000, **SUPPLIED_NET_PAY}
    simulation = Simulation(
        situation=couple(year, 60_000, donor), reform=changes(EXPANDED)
    )
    for name, expected in (
        ("cps_full_marriage_allowance", [2_570, 0, 0]),
        ("cps_personal_allowance_transfer", [2_570, -2_570, 0]),
        ("allowances", [15_140, 20_000, 12_570]),
        ("income_tax", [10_404, 0, 0]),
    ):
        assert simulation.calculate(name, year) == pytest.approx(expected)


def test_full_transfer_clips_supplied_net_pay_relief_to_supplied_total():
    """£20,000 less £8,000 of capped relief leaves £570 to transfer.

    The recipient has £60,000 − £13,140 = £46,860 taxable, so tax is
    £37,700 × 20% + £9,160 × 40% = £11,204.
    """
    year = 2026
    donor = {
        "employment_income": 20_000,
        **SUPPLIED_NET_PAY,
        "pension_contributions_relief": 8_000,
    }
    simulation = Simulation(
        situation=couple(year, 60_000, donor), reform=changes(EXPANDED)
    )
    for name, expected in (
        ("cps_full_marriage_allowance", [570, 0, 0]),
        ("allowances", [13_140, 20_000, 12_570]),
        ("income_tax", [11_204, 0, 0]),
    ):
        assert simulation.calculate(name, year) == pytest.approx(expected)


def test_full_transfer_keeps_supplied_basic_amount_relief_at_source():
    """With no earnings, all £3,600 of relief is at source.

    £14,000 of property income uses the full £12,570 allowance at Step 3,
    so there is nothing to transfer. Treating £2,000 as employee relief
    would leave £570 available to transfer.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            60_000,
            {
                "taxable_property_income": 14_000,
                **SUPPLIED_RELIEF_AT_SOURCE,
            },
        ),
        reform=changes(EXPANDED),
    )
    assert simulation.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [0, 0, 0]
    )
    assert simulation.calculate("income_tax", year) == pytest.approx([11_432, 0, 0])


def test_full_transfer_uses_the_supplied_pension_relief_in_allowances():
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            60_000,
            {
                "employment_income": 15_000,
                "employee_pension_contributions": 5_000,
                "pension_contributions_relief": 0,
            },
            child_age=None,
        ),
        reform=changes(FULL_TRANSFER_ALL),
    )
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [0, 0]
    assert simulation.calculate("income_tax", year) == pytest.approx([11_432, 486])


@pytest.mark.parametrize(
    "deduction", ["employee_pension_contributions", "other_deductions"]
)
def test_full_transfer_checks_the_recipients_income_at_step_3(deduction):
    year = 2026
    simulation = Simulation(
        situation=couple(
            year, {"employment_income": 15_000, deduction: 5_000}, child_age=None
        ),
        reform=changes(FULL_TRANSFER_ALL),
    )
    # £15,000 less £5,000 fits within the recipient's own £12,570 PA.
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [0, 0]
    assert simulation.calculate("income_tax", year).tolist() == [0, 0]


@pytest.mark.parametrize("contribution", ["gift_aid", "personal_pension_contributions"])
def test_full_transfer_excludes_band_adjustments_from_step_3(contribution):
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            60_000,
            {"employment_income": 15_000, contribution: 5_000},
            child_age=None,
        ),
        reform=changes(FULL_TRANSFER_ALL),
    )
    # The donor still needs the full £12,570 PA against £15,000 at Step 3.
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [0, 0]


def test_full_transfer_and_statutory_election_exclude_unmarried_couples():
    year = 2026
    simulation = Simulation(
        situation=couple(year, 30_000, married=False, child_age=None),
        reform=changes(FULL_TRANSFER_ALL),
    )
    # The earner is basic-rate, so the statutory rate test alone would allow
    # a transfer. Without marriage, neither mechanism gives relief:
    # (30,000 - 12,570) x 20% = 3,486.
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [0, 0]
    assert simulation.calculate("makes_marriage_allowance_election", year).tolist() == [
        False,
        False,
    ]
    assert simulation.calculate("marriage_allowance_tax_reduction", year).tolist() == [
        0,
        0,
    ]
    assert simulation.calculate("income_tax", year).tolist() == [3_486, 0]


def test_the_child_age_gate_preserves_the_statutory_election_and_allowance_cut():
    year = 2026
    simulation = Simulation(
        situation=households(
            couple(year, 30_000, child_age=4),
            couple(year, 30_000, 12_000, child_age=5),
        ),
        reform=changes(EXPANDED),
    )
    # The first couple receives the full CPS allowance: (30,000 -
    # 12,570 - 12,570) x 20% = 972. Exercise both mechanisms in the
    # same simulation so the statutory branches cannot double the relief.
    # A child aged 5 misses the under-5 gate. The statutory elector gives
    # up 1,260, so pays (12,000 - 11,310) x 20% = 138. Their spouse saves
    # 1,260 x 20% = 252, paying (30,000 - 12,570) x 20% - 252 = 3,234.
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [
        12_570,
        0,
        0,
        0,
        0,
        0,
    ]
    assert simulation.calculate("makes_marriage_allowance_election", year).tolist() == [
        False,
        False,
        False,
        False,
        True,
        False,
    ]
    assert simulation.calculate("personal_allowance", year).tolist() == [
        12_570,
        12_570,
        12_570,
        12_570,
        11_310,
        12_570,
    ]
    assert simulation.calculate("allowances", year).tolist() == [
        25_140,
        0,
        12_570,
        12_570,
        11_310,
        12_570,
    ]
    assert simulation.calculate("marriage_allowance", year).tolist() == [
        0,
        0,
        0,
        1_260,
        0,
        0,
    ]
    assert simulation.calculate("income_tax", year).tolist() == [
        972,
        0,
        0,
        3_234,
        138,
        0,
    ]


def test_full_transfer_disables_the_statutory_election_for_both_spouses():
    year = 2026
    situation = couple(year, 30_000, child_age=None)
    baseline = Simulation(situation=situation)
    simulation = Simulation(situation=situation, reform=changes(FULL_TRANSFER_ALL))
    # Without CPS the non-earner elects, saving 1,260 x 20% = 252.
    assert baseline.calculate("makes_marriage_allowance_election", year).tolist() == [
        False,
        True,
    ]
    # Under CPS there is no additional Step 6 tax reduction; the earner
    # pays only (30,000 - 12,570 - 12,570) x 20% = 972.
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [
        12_570,
        0,
    ]
    assert simulation.calculate("makes_marriage_allowance_election", year).tolist() == [
        False,
        False,
    ]
    for name in (
        "marriage_allowance",
        "marriage_allowance_relinquished",
        "marriage_allowance_transferable_amount",
        "marriage_allowance_tax_reduction",
        "marriage_allowance_reduction_at_stake",
    ):
        assert simulation.calculate(name, year).tolist() == [0, 0]
    assert simulation.calculate("income_tax", year).tolist() == [972, 0]


@pytest.mark.parametrize("year", YEARS)
def test_neutral_tax_preserves_trade_loss_relief_outside_the_age_limit(year):
    situation = couple(
        year, {"employment_income": 30_000, "trading_loss": 10_000}, child_age=None
    )
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=changes(NEUTRAL))
    for output in (
        "net_income",
        "marriage_allowance",
        "income_tax",
        "household_net_income",
    ):
        np.testing.assert_array_equal(
            reformed.calculate(output, year), baseline.calculate(output, year)
        )
    assert reformed.calculate("net_income", year).tolist() == [20_000, 0]
    assert reformed.calculate("income_tax", year).tolist() == [1_234, 0]


@pytest.mark.parametrize("year", YEARS)
def test_neutral_tax_pools_income_after_trade_loss_relief(year):
    situation = couple(
        year, {"employment_income": 60_000, "trading_loss": 10_000}, 20_000
    )
    reformed = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert reformed.calculate("net_income", year).tolist() == [35_000, 35_000, 0]
    assert reformed.calculate("income_tax", year).tolist() == [4_486, 4_486, 0]


@pytest.mark.parametrize("trading_loss", [0, 10_000])
def test_neutral_tax_pools_income_after_net_pay_pension_relief(trading_loss):
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            100_000,
            {
                "employment_income": 20_000,
                "employee_pension_contributions": 20_000,
                "trading_loss": trading_loss,
            },
        ),
        reform=changes(NEUTRAL),
    )
    # (£100,000 + £20,000 - £20,000) / 2 = £50,000 each. Any Step 2
    # loss is capped by the second spouse's £0 left after net pay.
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert simulation.calculate("adjusted_net_income", year).tolist() == [
        50_000,
        50_000,
        0,
    ]
    # The stored net income restores the contributor's £20,000 because
    # allowances deduct it. The allocation basis omits the Step 1 relief
    # from both net income and allowances.
    assert simulation.calculate("net_income", year).tolist() == [50_000, 70_000, 0]
    assert simulation.calculate(
        "cps_pooled_net_income_before_trade_loss_relief", year
    ).tolist() == [50_000, 50_000, 0]
    assert simulation.calculate(
        "cps_pooled_trade_loss_relief_against_general_income", year
    ).tolist() == [0, 0, 0]
    # (£50,000 - £12,570) x 20% = £7,486 each, £14,972 in total.
    assert simulation.calculate("income_tax", year) == pytest.approx([7_486, 7_486, 0])


@pytest.mark.parametrize(
    "first,donor,relief,allocation_base",
    [
        (
            100_000,
            {"employment_income": 20_000, "charitable_investment_gifts": 20_000},
            20_000,
            60_000,
        ),
        (
            100_000,
            {"employment_income": 20_000, "other_deductions": 20_000},
            20_000,
            60_000,
        ),
        (
            100_000,
            {"employment_income": 20_000, "covenanted_payments": 20_000},
            20_000,
            60_000,
        ),
        (
            100_000,
            {
                "employment_income": 20_000,
                "charitable_investment_gifts": 30_000,
                "trading_loss": 10_000,
            },
            30_000,
            60_000,
        ),
        (
            90_000,
            {
                "employment_income": 5_000,
                "self_employment_income": 15_000,
                "taxable_self_employment_income": 15_000,
                "employee_pension_contributions": 10_000,
            },
            10_000,
            52_500,
        ),
    ],
    ids=("gift", "other", "covenant", "gift-over-income-with-loss", "pension-excess"),
)
def test_neutral_tax_pools_income_after_step_2_deductions(
    first, donor, relief, allocation_base
):
    year = 2026
    # Each couple has £100,000 left after its usable Step 1 and Step 2 reliefs.
    simulation = Simulation(
        situation=couple(year, first, donor), reform=changes(NEUTRAL)
    )
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert simulation.calculate("adjusted_net_income", year).tolist() == [
        50_000,
        50_000,
        0,
    ]
    assert simulation.calculate("net_income", year).tolist() == [
        50_000,
        50_000 + relief,
        0,
    ]
    assert simulation.calculate(
        "cps_pooled_net_income_before_trade_loss_relief", year
    ).tolist() == [allocation_base, allocation_base, 0]
    assert simulation.calculate(
        "cps_pooled_trade_loss_relief_against_general_income", year
    ).tolist() == [0, 0, 0]
    assert simulation.calculate("income_tax", year) == pytest.approx([7_486, 7_486, 0])


@pytest.mark.parametrize(
    "source,year",
    [
        ("taxable_savings_interest_income", 2026),
        ("taxable_dividend_income", 2026),
        ("taxable_property_income", 2027),
    ],
)
def test_neutral_tax_allocates_a_step_2_relief_to_each_pooled_income_source(
    source, year
):
    simulation = Simulation(
        situation=couple(
            year, {source: 100_000, "charitable_investment_gifts": 100_000}
        ),
        reform=create_marriage_neutral_income_tax_reform(max_child_age=5),
    )
    # Compare the actual split even if a wrongly taxed split would lose the
    # election. The gift fully offsets the pooled amount from this source.
    simulation.set_input("cps_elects_to_split_income", year, [True, True, False])
    assert simulation.calculate(f"cps_pooled_{source}", year).tolist() == [
        50_000,
        50_000,
        0,
    ]
    assert simulation.calculate("adjusted_net_income", year).tolist() == [0, 0, 0]
    assert simulation.calculate("income_tax", year).tolist() == [0, 0, 0]


def test_neutral_tax_pools_supplied_employee_relief_with_supplied_taxable_profit():
    """The split shares (£90,000 + £20,000 − £10,000) / 2 = £50,000.

    Stored net income restores the donor's £10,000 of relief. All of it
    is employee relief, so allocation has no band extension for relief at
    source. Each spouse pays (£50,000 − £12,570) × 20% = £7,486.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(
            year, 90_000, {**SUPPLIED_EMPLOYEE_PENSION, "employment_income": 5_000}
        ),
        reform=changes(NEUTRAL),
    )
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    for name, expected in (
        ("adjusted_net_income", [50_000, 50_000, 0]),
        ("net_income", [50_000, 60_000, 0]),
        ("cps_pooled_pension_contributions_relief", [0, 0, 0]),
        ("income_tax", [7_486, 7_486, 0]),
    ):
        assert simulation.calculate(name, year) == pytest.approx(expected)


def test_neutral_tax_pools_supplied_net_pay_relief_without_contributions():
    """Pool (£90,000 + £20,000 − £10,000) / 2 = £50,000 per spouse.

    Stored net income restores the donor's £10,000 of net pay before ANI
    deducts it. Each spouse's tax is (£50,000 − £12,570) × 20% = £7,486.
    """
    year = 2026
    donor = {"employment_income": 20_000, **SUPPLIED_NET_PAY}
    simulation = Simulation(
        situation=couple(year, 90_000, donor), reform=changes(NEUTRAL)
    )
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    for name, expected in (
        ("adjusted_net_income", [50_000, 50_000, 0]),
        ("net_income", [50_000, 60_000, 0]),
        ("cps_pooled_pension_contributions_relief", [0, 0, 0]),
        ("income_tax", [7_486, 7_486, 0]),
    ):
        assert simulation.calculate(name, year) == pytest.approx(expected)


def test_neutral_tax_keeps_supplied_basic_amount_relief_at_source():
    """Pool (£90,000 + £14,000) / 2 = £52,000 before relief at source.

    The £3,600 of relief reduces only the contributor's ANI to £48,400.
    Their tax is (£48,400 − £12,570) × 20% = £7,166. The other spouse pays
    £37,700 × 20% + £1,730 × 40% = £8,232.
    """
    year = 2026
    donor = {"taxable_property_income": 14_000, **SUPPLIED_RELIEF_AT_SOURCE}
    simulation = Simulation(
        situation=couple(year, 90_000, donor), reform=changes(NEUTRAL)
    )
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    for name, expected in (
        ("adjusted_net_income", [52_000, 48_400, 0]),
        ("net_income", [52_000, 52_000, 0]),
        ("cps_pooled_pension_contributions_relief", [0, 3_600, 0]),
        ("income_tax", [8_232, 7_166, 0]),
    ):
        assert simulation.calculate(name, year) == pytest.approx(expected)


def test_neutral_tax_keeps_relief_at_source_with_the_contributor():
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            90_000,
            {
                "employment_income": 5_000,
                "self_employment_income": 15_000,
                "taxable_self_employment_income": 15_000,
                "employee_pension_contributions": 10_000,
                "personal_pension_contributions": 3_000,
            },
        ),
        reform=changes(NEUTRAL),
    )
    assert simulation.calculate("adjusted_net_income", year).tolist() == [
        50_000,
        47_000,
        0,
    ]
    assert simulation.calculate(
        "cps_pooled_pension_contributions_relief", year
    ).tolist() == [0, 3_000, 0]
    assert simulation.calculate("income_tax", year) == pytest.approx([7_486, 6_886, 0])


def test_neutral_tax_accepts_supplied_aggregate_allowances_without_step_2_adjustment():
    """£60,000 each less £12,570 gives £7,540 + £9,730 × 40% each."""
    year = 2026
    simulation = Simulation(
        situation=couple(year, 100_000, 20_000), reform=changes(NEUTRAL)
    )
    simulation.set_input("allowances", year, [12_570] * 3)
    assert simulation.calculate("income_tax", year) == pytest.approx([11_432] * 2 + [0])
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert simulation.calculate("cps_split_allowance_adjustment", year).tolist() == [
        0,
        0,
        0,
    ]
    assert simulation.calculate("cps_pooled_allowances", year).tolist() == [12_570] * 3


def test_neutral_tax_applies_step_2_adjustment_to_supplied_aggregate_allowances():
    """Sharing the £20,000 gift leaves £37,430 taxable at 20% each."""
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            100_000,
            {
                "employment_income": 20_000,
                "charitable_investment_gifts": 20_000,
            },
        ),
        reform=changes(NEUTRAL),
    )
    simulation.set_input("allowances", year, [12_570, 32_570, 12_570])
    assert simulation.calculate("income_tax", year) == pytest.approx([7_486, 7_486, 0])
    assert simulation.calculate("cps_split_allowance_adjustment", year).tolist() == [
        10_000,
        -10_000,
        0,
    ]
    assert simulation.calculate("cps_pooled_allowances", year).tolist() == [
        22_570,
        22_570,
        12_570,
    ]


def test_neutral_tax_keeps_uncovered_supplied_allowances_beside_a_covered_couple():
    """Covered £11,432 each, uncovered £7,540 plus 40% of £6,730/£9,730."""
    year = 2026
    situation = households(
        couple(year, 100_000, 20_000),
        couple(year, 60_000, 60_000, child_age=None),
    )
    reformed = Simulation(situation=situation, reform=changes(NEUTRAL))
    baseline = Simulation(situation=situation)
    aggregate = [12_570, 12_570, 12_570, 15_570, 12_570]
    for simulation in (reformed, baseline):
        simulation.set_input("allowances", year, aggregate)
    tax = reformed.calculate("income_tax", year)
    assert tax == pytest.approx([11_432, 11_432, 0, 10_232, 11_432])
    np.testing.assert_array_equal(tax[3:], baseline.calculate("income_tax", year)[3:])
    assert reformed.calculate("cps_pooled_allowances", year).tolist() == aggregate


@pytest.mark.parametrize(
    "supply_aggregate", (False, True), ids=("calculated", "supplied")
)
def test_split_applies_both_allowance_changes_once(supply_aggregate):
    """£10,000 each after the gift, with £2,570 of the donor's PA left to give."""
    year = 2026
    situation = households(
        couple(
            year,
            {"employment_income": 40_000, "charitable_investment_gifts": 20_000},
        ),
        couple(
            year,
            30_000,
            {"employment_income": 12_000, "personal_pension_contributions": 500},
            child_age=5,
        ),
    )
    simulation = Simulation(
        situation=situation, reform=changes({**EXPANDED, **NEUTRAL})
    )
    baseline = Simulation(situation=situation)
    for variant in (simulation, baseline):
        variant.set_input("personal_allowance", year, [5_000] + [12_570] * 5)
        if supply_aggregate:
            variant.set_input(
                "allowances", year, [25_000, 12_570, 12_570, 12_570, 13_070, 12_570]
            )
    # Split and separate tax both leave £2,430 taxable at 20%, so split wins
    # the tie. In the split the £20,000 gift is shared as £10,000 each.
    assert simulation.calculate("income_tax", year)[:3] == pytest.approx([486, 0, 0])
    assert simulation.calculate("cps_full_marriage_allowance", year)[:3].tolist() == [
        2_570,
        0,
        0,
    ]
    assert simulation.calculate("cps_pooled_allowances", year)[:3].tolist() == [
        17_570,
        20_000,
        12_570,
    ]
    for name in ("income_tax", "net_income", "adjusted_net_income"):
        np.testing.assert_array_equal(
            simulation.calculate(name, year)[3:], baseline.calculate(name, year)[3:]
        )
    for name in ("allowances", "pension_contributions_relief"):
        np.testing.assert_array_equal(
            simulation.calculate(f"cps_pooled_{name}", year)[3:],
            baseline.calculate(name, year)[3:],
        )


def test_split_replaces_statutory_cut_in_supplied_baseline_aggregate():
    """£17,500 each minus £12,570 after restoring the £1,260 donor cut.

    Neither spouse has unused allowance or Step 2 deductions. Each pays
    (£17,500 − £12,570) × 20% = £986, for a total of £1,972.
    """
    year = 2026
    situation = couple(year, 30_000, 5_000)
    aggregate, relinquished, _, debit = baseline_election_aggregate(situation, year)
    simulation = Simulation(
        situation=situation, reform=changes({**EXPANDED, **NEUTRAL})
    )
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input("marriage_allowance_relinquished", year, relinquished)
    assert debit.tolist() == [0, 1_260, 0]
    simulation.set_input(BASELINE_DEBIT, year, debit)
    simulation.set_input("cps_elects_to_split_income", year, [True, True, False])
    assert simulation.calculate("net_income", year).tolist() == [17_500, 17_500, 0]
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [0] * 3
    adjustment = simulation.calculate("cps_split_allowance_adjustment", year)
    assert adjustment.tolist() == [0] * 3
    assert simulation.calculate("cps_pooled_allowances", year).tolist() == [12_570] * 3
    np.testing.assert_array_equal(
        restored_statutory_debit(simulation, year, aggregate), debit
    )
    assert simulation.calculate("income_tax", year) == pytest.approx([986, 986, 0])


def test_full_transfer_restores_the_unpooled_tapered_cut_when_splitting():
    """£124,000 less the £2,000 gift leaves £122,000 adjusted net income.

    £12,570 − £22,000 / 2 = £1,570 before election. The £1,260 cut leaves
    £310, so the aggregate is £2,000 + £310 = £2,310. Each share is
    (£122,000 + £30,000) / 2 = £76,000. Restore the full £1,260 debit
    and share the gift equally. Neither spouse has spare allowance.
    Allowances become £2,000 + £1,570 − £1,000 = £2,570 for the donor and
    £12,570 + £1,000 = £13,570 for their spouse.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        couple(
            year,
            {"employment_income": 124_000, "charitable_investment_gifts": 2_000},
            30_000,
        ),
        year,
        {"makes_marriage_allowance_election": [True, False, False]},
        settings={**EXPANDED, **NEUTRAL},
    )
    simulation.set_input("cps_elects_to_split_income", year, [True, True, False])
    assert simulation.calculate("adjusted_net_income", year).tolist() == [
        76_000,
        76_000,
        0,
    ]
    assert aggregate.tolist() == [2_310, 12_570, 12_570]
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == [
        1_260,
        0,
        0,
    ]
    assert simulation.calculate("cps_pooled_allowances", year).tolist() == [
        2_570,
        13_570,
        12_570,
    ]


def test_split_deducts_investment_gift_once_before_taper():
    """Each gets (£200,000 + £40,000 − £20,000) / 2 before taper."""
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            200_000,
            {"employment_income": 40_000, "charitable_investment_gifts": 20_000},
        ),
        reform=changes(NEUTRAL),
    )
    assert simulation.calculate("adjusted_net_income", year)[:2].tolist() == [
        110_000,
        110_000,
    ]
    assert simulation.calculate("personal_allowance", year)[1] == 7_570
    # £37,700 at 20% and £64,730 at 40%.
    assert simulation.calculate("income_tax", year)[1] == pytest.approx(33_432)


def test_split_deducts_investment_gift_beside_dividends_in_2015():
    """Each gets (£120,000 + £40,000 + £8,000 − £5,000) / 2."""
    year = 2015
    simulation = Simulation(
        situation=couple(
            year,
            120_000,
            {
                "employment_income": 40_000,
                "dividend_income": 8_000,
                "charitable_investment_gifts": 5_000,
            },
        ),
        reform=changes(NEUTRAL),
    )
    assert simulation.calculate("adjusted_net_income", year)[:2].tolist() == [
        81_500,
        81_500,
    ]


def test_neutral_tax_tapers_the_own_allowance_on_the_pooled_income():
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            200_000,
            {"employment_income": 30_000, "charitable_investment_gifts": 30_000},
        ),
        reform=changes(NEUTRAL),
    )
    assert simulation.calculate("adjusted_net_income", year).tolist() == [
        100_000,
        100_000,
        0,
    ]
    assert simulation.calculate("personal_allowance", year).tolist() == [
        12_570,
        12_570,
        12_570,
    ]
    assert simulation.calculate("income_tax", year) == pytest.approx(
        [27_432, 27_432, 0]
    )


@pytest.mark.parametrize("year", YEARS)
def test_expanded_allowance_preserves_the_cohabitants_income_conditions(year):
    situation = couple(year, 60_000, married=False)
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=changes(EXPANDED))
    assert reformed.calculate("meets_expanded_ma_conditions", year).tolist() == [
        False,
        False,
        False,
    ]
    np.testing.assert_array_equal(
        reformed.calculate("meets_marriage_allowance_income_conditions", year),
        baseline.calculate("meets_marriage_allowance_income_conditions", year),
    )


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize(
    "factory,qualified,income",
    [
        (create_expanded_ma_reform, "meets_expanded_ma_conditions", [60_000, 0, 0]),
        (
            create_marriage_neutral_income_tax_reform,
            "meets_ma_neutral_tax_conditions",
            [30_000, 30_000, 0],
        ),
    ],
)
def test_the_optional_education_filter_uses_the_childs_current_enrolment(
    year, factory, qualified, income
):
    situation = couple(year, 60_000, child_age=17)
    student = situation["people"]["child"]
    student["highest_education"] = {year: "LOWER_SECONDARY"}
    student["current_education"] = {year: "UPPER_SECONDARY"}
    reform = factory(child_education_levels=["UPPER_SECONDARY"])
    reformed = Simulation(situation=situation, reform=reform)
    assert reformed.calculate(qualified, year).tolist() == [True, True, False]
    assert reformed.calculate("net_income", year).tolist() == income
    student["current_education"] = {year: "NOT_IN_EDUCATION"}
    reformed = Simulation(situation=situation, reform=reform)
    assert reformed.calculate(qualified, year).tolist() == [False, False, False]
    assert reformed.calculate("net_income", year).tolist() == [60_000, 0, 0]


@pytest.mark.parametrize(
    "max_child_age,enrolment,transfer,tax",
    [
        (None, "UPPER_SECONDARY", 12_570, 6_972),
        (16, "UPPER_SECONDARY", 0, 11_432),
        (19, "NOT_IN_EDUCATION", 12_570, 6_972),
    ],
    ids=["education-only", "age-excludes-enrolled", "age-includes-unenrolled"],
)
def test_full_transfer_follows_age_before_current_education(
    max_child_age, enrolment, transfer, tax
):
    year = 2026
    situation = couple(year, 60_000, child_age=17)
    situation["people"]["child"]["current_education"] = {year: enrolment}
    simulation = Simulation(situation=situation)
    simulation.apply_reform(changes(FULL_TRANSFER_ALL))
    simulation.apply_reform(
        create_expanded_ma_reform(
            max_child_age=max_child_age, child_education_levels=["UPPER_SECONDARY"]
        )
    )
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [
        transfer,
        0,
        0,
    ]
    assert simulation.calculate("income_tax", year).tolist() == [tax, 0, 0]


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize(
    "income,individual_tax",
    [
        ("savings_interest_income", (2_286, 2_286)),
        ("dividend_income", (1_481.375, 1_819.975)),
        ("property_income", (3_486, 3_486)),
    ],
)
def test_the_split_preserves_the_income_category(year, income, individual_tax):
    first = {income: 60_000}
    if income == "property_income":
        first["property_finance_costs"] = 10_000
    simulation = Simulation(situation=couple(year, first), reform=changes(NEUTRAL))
    tax = individual_tax[year - 2025]
    assert simulation.calculate("net_income", year).tolist() == [30_000, 30_000, 0]
    if income == "property_income":
        assert simulation.calculate(
            "taxable_property_income_after_allowances", year
        ) == pytest.approx([17_430, 17_430, 0])
        assert simulation.calculate(
            "property_finance_costs_relieved", year
        ).tolist() == [10_000, 0, 0]
        assert simulation.calculate("income_tax", year) == pytest.approx(
            [tax - 2_000, tax, 0], abs=0.01
        )
    elif income == "dividend_income":
        assert simulation.calculate("earned_taxable_income", year).tolist() == [0, 0, 0]
        # #1963 elects even when both spouses use their own PA: cutting
        # the first spouse's PA raises dividend tax by 1,260 x 8.75% or
        # 10.75%, less than the other spouse's £252 Step 6 saving.
        added_tax = 1_260 * (0.0875 if year == 2025 else 0.1075)
        assert simulation.calculate(
            "makes_marriage_allowance_election", year
        ).tolist() == [True, False, False]
        assert simulation.calculate("income_tax", year) == pytest.approx(
            [tax + added_tax, tax - 252, 0], abs=0.01
        )
    else:
        assert simulation.calculate("earned_taxable_income", year).tolist() == [0, 0, 0]
        assert simulation.calculate("income_tax", year) == pytest.approx(
            [tax, tax, 0], abs=0.01
        )


@pytest.mark.parametrize("year", YEARS)
def test_the_split_keeps_trade_loss_relief_in_the_savings_tax_base(year):
    situation = couple(
        year, {"savings_interest_income": 70_000, "trading_loss": 20_000}
    )
    simulation = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert simulation.calculate(
        "trade_loss_relief_against_general_income", year
    ).tolist() == [20_000, 0, 0]
    assert simulation.calculate("net_income", year).tolist() == [25_000, 25_000, 0]
    assert simulation.calculate("income_tax", year) == pytest.approx([1_286, 1_286, 0])


@pytest.mark.parametrize("year", YEARS)
def test_spouses_keep_separate_income_when_gift_aid_makes_it_cheaper(year):
    situation = couple(year, {"employment_income": 80_000, "gift_aid": 24_000}, 30_000)
    simulation = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        False,
        False,
        False,
    ]
    assert simulation.calculate("net_income", year).tolist() == [80_000, 30_000, 0]
    assert simulation.calculate("income_tax", year).tolist() == [13_486, 3_486, 0]

    simulation.set_input("gift_aid", year, [0, 0, 0])
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert simulation.calculate("net_income", year).tolist() == [55_000, 55_000, 0]
    assert simulation.calculate("income_tax", year).tolist() == [9_432, 9_432, 0]


def test_neutral_tax_does_not_depend_on_calculation_order():
    year = 2026
    situation = households(
        couple(year, {"dividend_income": 60_000}),
        couple(year, 30_000, 12_000, child_age=5),
    )
    household_first = Simulation(situation=situation, reform=changes(NEUTRAL))
    household_tax = household_first.calculate("income_tax", year, map_to="household")
    individual_tax = household_first.calculate("income_tax", year)

    individual_first = Simulation(situation=situation, reform=changes(NEUTRAL))
    # Ask for the inner statutory choice before the tax at either entity.
    individual_first.calculate("makes_marriage_allowance_election", year)
    np.testing.assert_array_equal(
        individual_first.calculate("income_tax", year), individual_tax
    )
    np.testing.assert_array_equal(
        individual_first.calculate("income_tax", year, map_to="household"),
        household_tax,
    )
    # With the split, each spouse gets £30,000 of dividends, and owes
    # (30,000 - 12,570 - 500) x 10.75% = 1,819.975 before the election.
    # The first-listed spouse gives up £1,260 of PA (tax +135.45),
    # and the second saves £252. Total = 3,523.40. Outside the CPS
    # age gate, the issue's statutory example costs 3,234 + 138 = 3,372.
    assert individual_tax == pytest.approx(
        [1_955.425, 1_567.975, 0, 3_234, 138, 0], abs=0.01
    )
    assert household_tax == pytest.approx([3_523.40, 3_372], abs=0.01)


def test_split_choice_survives_held_net_income_in_marriage_allowance_branches(
    monkeypatch,
):
    year = 2026
    simulation = Simulation(
        situation=couple(year, {"dividend_income": 60_000}),
        reform=changes(NEUTRAL),
    )
    get_branch = type(simulation).get_branch
    population_type = type(simulation.populations["person"])
    original_call = population_type.__call__
    made = []
    observed = set()

    def record_branch(self, name="branch", clone_system=False):
        branch = get_branch(self, name, clone_system)
        if self is simulation and name.startswith("marriage_allowance_"):
            made.append(branch)
        # The statutory branches should not run a fresh split choice.
        if any(self is ma_branch for ma_branch in made):
            assert not name.startswith(("cps_separate_income", "cps_split_income"))
        return branch

    def inspect_tax_position(person, variable, period=None, *args, **kwargs):
        result = original_call(person, variable, period, *args, **kwargs)
        if variable == "income_tax_before_winter_fuel_payment_charge" and any(
            person.simulation is branch for branch in made
        ):
            # Run these checks while the actual statutory branch is alive,
            # after tax has been calculated with its held inputs.
            period = periods.period(period)
            assert supplied_input(person, "net_income", period) is None
            assert supplied_input(person, "adjusted_net_income", period) is None
            assert person("net_income", period).tolist() == [30_000, 30_000, 0]
            assert person("cps_elects_to_split_income", period).tolist() == [
                True,
                True,
                False,
            ]
            assert person("cps_pooled_taxable_dividend_income", period).tolist() == [
                30_000,
                30_000,
                0,
            ]
            observed.add(person.simulation.branch_name)
        return result

    monkeypatch.setattr(type(simulation), "get_branch", record_branch)
    monkeypatch.setattr(population_type, "__call__", inspect_tax_position)
    # Both spouses have £30,000 of pooled dividends. Giving up £1,260
    # costs £135.45, less than the partner's £252 reduction, so the
    # first spouse elects and the split still lowers the couple's tax.
    assert simulation.calculate("makes_marriage_allowance_election", year).tolist() == [
        True,
        False,
        False,
    ]
    assert len(made) == 3
    assert observed == {branch.branch_name for branch in made}


def test_the_split_choice_respects_genuinely_supplied_net_income():
    year = 2026
    simulation = Simulation(situation=couple(year, 60_000), reform=changes(NEUTRAL))
    simulation.set_input("net_income", year, [60_000, 0, 0])
    # Unlike the model-held net_income in the statutory election branches,
    # a genuinely supplied net_income takes precedence over the CPS split.
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        False,
        False,
        False,
    ]
    # Basic and higher-rate tax on the £47,430 base: 37,700 x 20% +
    # 9,730 x 40% = 11,432; the earner cannot receive Marriage Allowance.
    assert simulation.calculate("income_tax", year).tolist() == [11_432, 0, 0]


@pytest.mark.parametrize("name", ("net_income", "adjusted_net_income"))
def test_supplied_final_income_keeps_all_split_bases_separate(name):
    """£60,000 less £12,570 costs £11,432 without pooling pre-loss income."""
    year = 2026
    situation = households(
        couple(year, 60_000),
        couple(year, 30_000, 12_000, child_age=5),
    )
    reformed = Simulation(situation=situation, reform=changes(NEUTRAL))
    baseline = Simulation(situation=situation)
    incomes = [60_000, 0, 0, 30_000, 12_000, 0]
    for simulation in (reformed, baseline):
        simulation.set_input(name, year, incomes)
    reformed.set_input(
        "cps_elects_to_split_income", year, [True, True, False, False, False, False]
    )
    assert (
        reformed.calculate(
            "cps_pooled_net_income_before_trade_loss_relief", year
        ).tolist()
        == incomes
    )
    tax = reformed.calculate("income_tax", year)
    assert tax == pytest.approx([11_432, 0, 0, 3_234, 138, 0])
    np.testing.assert_array_equal(tax, baseline.calculate("income_tax", year))


def test_supplied_split_choice_applies_only_to_eligible_spouse_pairs():
    """Covered pay pools to £60,000 each. Uncovered pay stays £60,000/£0."""
    year = 2026
    situation = households(
        couple(year, 100_000, 20_000),
        couple(year, 60_000, child_age=None),
    )
    reformed = Simulation(situation=situation, reform=changes(NEUTRAL))
    baseline = Simulation(situation=situation)
    reformed.set_input(
        "cps_elects_to_split_income", year, [True, True, False, True, True]
    )
    assert reformed.calculate("net_income", year).tolist() == [
        60_000,
        60_000,
        0,
        60_000,
        0,
    ]
    tax = reformed.calculate("income_tax", year)
    assert tax == pytest.approx([11_432, 11_432, 0, 11_432, 0])
    np.testing.assert_array_equal(tax[3:], baseline.calculate("income_tax", year)[3:])


def test_cps_comparison_branches_hold_the_split_choice_as_a_model_value(monkeypatch):
    year = 2026
    simulation = Simulation(situation=couple(year, 60_000), reform=changes(NEUTRAL))
    simulation_type = type(simulation)
    get_branch = simulation_type.get_branch
    calculate = simulation_type.calculate
    comparison_branches = {}
    statutory_branches = {}
    observed = set()

    def record_branch(self, name="branch", clone_system=False):
        branch = get_branch(self, name, clone_system)
        if self is simulation and name in ("cps_separate_income", "cps_split_income"):
            comparison_branches[branch] = name == "cps_split_income"
        elif self in comparison_branches and name.startswith("marriage_allowance_"):
            statutory_branches[branch] = self
        return branch

    def inspect_tax(self, variable_name=None, period=None, *args, **kwargs):
        if variable_name == "income_tax" and self in comparison_branches:
            check_split_choice(self, period, comparison_branches[self])
        if (
            variable_name == "income_tax_before_winter_fuel_payment_charge"
            and self in statutory_branches
        ):
            parent = statutory_branches[self]
            check_split_choice(self, period, comparison_branches[parent])
        return calculate(self, variable_name, period, *args, **kwargs)

    def check_split_choice(branch, period, elects):
        name = "cps_elects_to_split_income"
        period = periods.period(period)
        choice = calculate(branch, name, period)
        assert choice.tolist() == [elects, elects, False]
        assert not is_supplied_input(branch.populations["person"], name, period, choice)
        # A fixed model value, which a descendant of the branch keeps; a
        # calculated copy would pass the checks above and still be worked
        # out again there.
        assert is_model_value(branch, name, period, choice)
        observed.add(branch)

    monkeypatch.setattr(simulation_type, "get_branch", record_branch)
    monkeypatch.setattr(simulation_type, "calculate", inspect_tax)
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert len(comparison_branches) == 2
    assert set(statutory_branches.values()) == set(comparison_branches)
    assert observed == set(comparison_branches) | set(statutory_branches)


def test_the_split_choice_releases_its_branches(monkeypatch):
    year = 2026
    simulation = Simulation(situation=couple(year, 60_000), reform=changes(NEUTRAL))
    get_branch = type(simulation).get_branch
    made = []

    def record_branch(self, name="branch", clone_system=False):
        branch = get_branch(self, name, clone_system)
        if self is simulation and name.startswith(
            ("cps_separate_income", "cps_split_income")
        ):
            made.append(branch)
        return branch

    monkeypatch.setattr(type(simulation), "get_branch", record_branch)
    before = set(simulation.branches)
    # The split costs 2 x (30,000 - 12,570) x 20% = 6,972.
    assert simulation.calculate("income_tax", year).tolist() == [3_486, 3_486, 0]
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert len(made) == 2
    assert set(simulation.branches) == before
    for branch in made:
        assert not any(
            population._holders for population in branch.populations.values()
        )
        assert not branch._fast_cache
        assert not getattr(branch, "_model_values", {})
    assert simulation.get_array("net_income", year) is not None


def households(*situations):
    merged = {"people": {}, "benunits": {}, "households": {}}
    for index, situation in enumerate(situations):
        for entity, group in situation.items():
            for name, values in group.items():
                fields = values.copy()
                if "members" in fields:
                    fields["members"] = [
                        f"{member}_{index}" for member in fields["members"]
                    ]
                merged[entity][f"{name}_{index}"] = fields
    return merged


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("cap", (5, 12, 19))
def test_only_married_spouses_with_children_under_the_age_limit_gain(year, cap):
    cases = (
        (cap - 1, True),
        (cap, True),
        (cap + 1, True),
        (None, True),
        (cap - 1, False),
    )
    situation = households(
        *(
            couple(year, 60_000, child_age=age, married=married)
            for age, married in cases
        ),
        couple(year, 30_000, 30_000, child_age=cap - 1),
    )
    baseline = Simulation(situation=situation)
    expanded = Simulation(
        situation=situation,
        reform=changes({**EXPANDED, "expanded_ma.max_child_age": cap}),
    )
    neutral = Simulation(
        situation=situation,
        reform=changes({**NEUTRAL, "marriage_neutral_it.max_child_age": cap}),
    )
    assert expanded.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [12_570] + [0] * (len(situation["people"]) - 1)
    )
    for simulation, allowance, individual_tax, net_income in (
        (expanded, [0, 0, 0], [6_972, 0, 0], [60_000, 0, 0]),
        (neutral, [0, 0, 0], [3_486, 3_486, 0], [30_000, 30_000, 0]),
    ):
        for output, eligible_values in (
            ("marriage_allowance", allowance),
            ("income_tax", individual_tax),
            ("net_income", net_income),
        ):
            actual = simulation.calculate(output, year)
            assert actual[:3] == pytest.approx(eligible_values)
            np.testing.assert_array_equal(
                actual[3:], baseline.calculate(output, year)[3:]
            )
        net_delta = simulation.calculate(
            "household_net_income", year
        ) - baseline.calculate("household_net_income", year)
        assert net_delta == pytest.approx([4_460, 0, 0, 0, 0, 0], abs=0.01)


@pytest.mark.parametrize("year", YEARS)
def test_default_parameters_and_a_forced_inactive_gate_match_baseline(year):
    situations = tuple(
        couple(year, first, second, child_age=child)
        for first, second, child in (
            (60_000, 0, 4),
            (30_000, 12_569.50, None),
            ({"employment_income": 30_000, "dividend_income": 3_000}, 0, None),
        )
    )
    situation = households(*situations)
    baseline = Simulation(situation=situation)
    defaults = Simulation(
        situation=situation,
        reform=changes(
            {
                "expanded_ma.ma_rate": 0.1,
                "expanded_ma.remove_income_condition": False,
                "expanded_ma.max_child_age": 0,
                "marriage_neutral_it.neutralise_income_tax": False,
                "marriage_neutral_it.max_child_age": 0,
            }
        ),
    )
    assert (
        create_marriage_tax_reform(
            defaults.tax_benefit_system.parameters, periods.period(year)
        )
        is None
    )
    inactive_reforms = (
        create_expanded_ma_reform(max_child_age=0),
        create_marriage_neutral_income_tax_reform(max_child_age=0),
    )
    for simulation in (
        defaults,
        *(
            Simulation(situation=situation, reform=reform)
            for reform in inactive_reforms
        ),
    ):
        for output in (
            "net_income",
            "adjusted_net_income",
            "allowances",
            "received_allowances_savings_income",
            "received_allowances_dividend_income",
            "meets_marriage_allowance_income_conditions",
            "marriage_allowance",
            "marriage_allowance_reduction_at_stake",
            "marriage_allowance_tax_reduction",
            "income_tax",
            "household_net_income",
        ):
            np.testing.assert_array_equal(
                simulation.calculate(output, year), baseline.calculate(output, year)
            )


@pytest.mark.parametrize("year", YEARS)
def test_zero_parameter_age_limits_allow_childless_spouses(year):
    situation = couple(year, 60_000, child_age=None)
    for settings, cap, income in (
        (EXPANDED, "expanded_ma.max_child_age", [6_972, 0]),
        (NEUTRAL, "marriage_neutral_it.max_child_age", [3_486, 3_486]),
    ):
        simulation = Simulation(
            situation=situation, reform=changes({**settings, cap: 0})
        )
        assert simulation.calculate("income_tax", year).tolist() == income


@pytest.mark.parametrize("year", YEARS)
def test_the_factory_tuple_compares_tax_with_the_expanded_allowance_in_place(year):
    situation = households(*(couple(year, 60_000, child_age=age) for age in (4, 5, 12)))
    simulation = Simulation(situation=situation)
    simulation.apply_reform(
        changes({**EXPANDED, **NEUTRAL, "expanded_ma.max_child_age": 12})
    )
    reform = create_marriage_tax_reform(
        simulation.tax_benefit_system.parameters, periods.period(year)
    )
    assert isinstance(reform, tuple) and len(reform) == 2
    simulation.apply_reform(reform)
    assert simulation.calculate("net_income", year).tolist() == [
        30_000,
        30_000,
        0,
        60_000,
        0,
        0,
        60_000,
        0,
        0,
    ]
    assert simulation.calculate("cps_full_marriage_allowance", year).tolist() == [
        0,
        0,
        0,
        12_570,
        0,
        0,
        0,
        0,
        0,
    ]
    assert simulation.calculate("marriage_allowance", year).tolist() == [0] * 9
    assert simulation.calculate("income_tax", year).tolist() == [
        3_486,
        3_486,
        0,
        6_972,
        0,
        0,
        11_432,
        0,
        0,
    ]


@pytest.mark.parametrize("year", YEARS)
def test_each_reform_applies_the_households_income_tax_rates(year):
    situation = households(
        couple(year, 60_000, region="SCOTLAND"), couple(year, 60_000, region="WALES")
    )
    expanded = Simulation(situation=situation, reform=changes(EXPANDED))
    neutral = Simulation(situation=situation, reform=changes(NEUTRAL))
    scottish_expanded = {2025: 7_934.40, 2026: 7_902.65}[year]
    scottish_split = {2025: 3_482.82, 2026: 3_451.07}[year]
    assert expanded.calculate("income_tax", year) == pytest.approx(
        [scottish_expanded, 0, 0, 6_972, 0, 0], abs=0.01
    )
    assert neutral.calculate("income_tax", year) == pytest.approx(
        [scottish_split, scottish_split, 0, 3_486, 3_486, 0], abs=0.01
    )


@pytest.mark.parametrize("year,charge", [(2025, 1_354), (2026, 1_406)])
def test_the_child_benefit_charge_follows_adjusted_net_income(year, charge):
    situation = couple(year, 80_000, freeze=False)
    baseline = Simulation(situation=situation)
    expanded = Simulation(situation=situation, reform=changes(EXPANDED))
    neutral = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert baseline.calculate("CB_HITC", year).tolist() == [charge, 0, 0]
    assert expanded.calculate("CB_HITC", year).tolist() == [charge, 0, 0]
    assert neutral.calculate("CB_HITC", year).tolist() == [0, 0, 0]
    assert neutral.calculate("household_net_income", year) - baseline.calculate(
        "household_net_income", year
    ) == pytest.approx([8_460 + charge], abs=0.01)


def record_restored_debit_reads(monkeypatch):
    calculate = Simulation.calculate
    reads = {}

    def record(self, variable_name=None, period=None, *args, **kwargs):
        values = calculate(self, variable_name, period, *args, **kwargs)
        if variable_name == RESTORED_DEBIT:
            reads.setdefault(self.branch_name, set()).add(tuple(values))
        return values

    monkeypatch.setattr(Simulation, "calculate", record)
    return reads


@pytest.mark.parametrize("split", [False, True], ids=("separate", "split"))
def test_restores_baseline_debit_across_property_routes(split, monkeypatch):
    """The baseline relinquishment floors the tapered own allowance at zero.

    Actual costs leave £124,000 ANI and a £570 debit after £12,000 of taper.
    Baseline donor tax is £7,540 + (£124,000 − £37,700) × 40% − £500 =
    £41,560. The property allowance lowers ANI to £123,000, saving £400 of
    gross tax and forgoing the £500 reduction, giving £41,660.

    With the £570 restored, using actual costs gives donor tax of
    £7,540 + (£124,000 − £570 − £37,700) × 40% − £500 = £41,332.
    The spouse pays (£30,000 − £12,570) × 20% = £3,486. Using the property
    allowance saves £400 of gross tax but forgoes the £500 finance reduction.

    A split yields £77,000 each with actual costs. At the same band rates the
    spouses pay £7,540 + (£77,000 − £570 − £37,700) × 40% − £500 = £22,532
    and £7,540 + (£77,000 − £12,570 − £37,700) × 40% = £18,232. Using the
    property allowance would save £200 each and forgo £500 on the donor.
    """
    year = 2026
    situation = households(
        couple(year, 60_000, 60_000, child_age=5),
        couple(
            year,
            {
                "employment_income": 120_000,
                "property_income": 4_000,
                "property_rental_income": 4_000,
                "property_finance_costs": 2_500,
            },
            30_000,
        ),
    )
    baseline = Simulation(situation=situation)
    settings = {**EXPANDED, **(NEUTRAL if split else {})}
    simulation = Simulation(situation=situation, reform=changes(settings))
    for variant in (baseline, simulation):
        variant.set_input(
            "makes_marriage_allowance_election",
            year,
            [False, False, False, True, False, False],
        )
        variant.set_input(
            "marriage_allowance_relinquished", year, [0, 0, 0, 1_260, 0, 0]
        )

    assert baseline.calculate("uses_property_allowance", year).tolist() == [False] * 6
    assert baseline.calculate("income_tax", year)[3] == pytest.approx(41_560)
    aggregate = baseline.calculate("allowances", year)
    debit = baseline_marriage_allowance_debit(baseline, year)
    assert aggregate[3:].tolist() == [0, 12_570, 12_570]
    assert debit.tolist() == [0, 0, 0, 570, 0, 0]
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input(BASELINE_DEBIT, year, debit)

    reads = record_restored_debit_reads(monkeypatch)
    tax = [22_532, 18_232, 0] if split else [41_332, 3_486, 0]
    assert simulation.calculate("income_tax", year)[3:] == pytest.approx(tax)
    assert simulation.calculate("uses_property_allowance", year).tolist() == [False] * 6
    np.testing.assert_array_equal(
        restored_statutory_debit(simulation, year, aggregate), debit
    )
    assert simulation.calculate("cps_effective_allowances", year)[3:].tolist() == [
        570,
        12_570,
        12_570,
    ]
    # The route branches contain only the second household.
    assert reads["property_allowance_used"] == {(570, 0, 0)}
    assert reads["property_allowance_not_used"] == {(570, 0, 0)}
    if split:
        elects = simulation.calculate("cps_elects_to_split_income", year)
        assert elects[3:].tolist() == [True, True, False]


def test_restored_baseline_debit_survives_property_full_tax_fallback(monkeypatch):
    """A supplied winter fuel payment charge leaves no ceiling to bound it.

    The route comparison then works out income tax in full on both routes.
    Each route still restores the source's £570, actual costs still win, and
    the donor pays £41,332 as in the bounded comparison. Each route reads the
    debit the comparison held in its branch, not one the branch works out
    again from the same inputs.
    """
    year = 2026
    situation = couple(
        year,
        {
            "employment_income": 120_000,
            "property_income": 4_000,
            "property_rental_income": 4_000,
            "property_finance_costs": 2_500,
        },
        30_000,
    )
    simulation = Simulation(situation=situation, reform=changes(EXPANDED))
    simulation.set_input("allowances", year, [0, 12_570, 12_570])
    simulation.set_input("marriage_allowance_relinquished", year, [1_260, 0, 0])
    simulation.set_input(BASELINE_DEBIT, year, [570, 0, 0])
    # The ceiling bounds the charge until the charge is supplied.
    assert ceiling_bounds_the_charge(simulation, periods.period(year))
    simulation.set_input("winter_fuel_payment_charge", year, [0, 0, 0])
    assert not ceiling_bounds_the_charge(simulation, periods.period(year))

    reads = record_restored_debit_reads(monkeypatch)
    branches = ("property_allowance_used", "property_allowance_not_used")
    calculate = Simulation.calculate
    held = {}

    def record_held(self, variable_name=None, period=None, *args, **kwargs):
        values = calculate(self, variable_name, period, *args, **kwargs)
        if variable_name == RESTORED_DEBIT and self.branch_name in branches:
            stored = is_model_value(self, variable_name, periods.period(period), values)
            held.setdefault(self.branch_name, set()).add(stored)
        return values

    monkeypatch.setattr(Simulation, "calculate", record_held)
    # The formula's own module holds the route function it calls.
    variable = simulation.tax_benefit_system.get_variable("uses_property_allowance")
    formula = variable.get_formula(periods.period(year))
    with_route = formula.__globals__["with_route"]
    routes = set()

    def record_route(households, name, period, uses_allowance, variables, *args):
        routes.add((name, tuple(variables)))
        return with_route(households, name, period, uses_allowance, variables, *args)

    monkeypatch.setitem(formula.__globals__, "with_route", record_route)

    assert simulation.calculate("income_tax", year) == pytest.approx([41_332, 3_486, 0])
    assert simulation.calculate("uses_property_allowance", year).tolist() == [False] * 3
    assert reads["property_allowance_used"] == {(570, 0, 0)}
    assert reads["property_allowance_not_used"] == {(570, 0, 0)}
    assert routes == {
        ("property_allowance_used", ("income_tax",)),
        ("property_allowance_not_used", ("income_tax",)),
    }
    assert held == {
        "property_allowance_used": {True},
        "property_allowance_not_used": {True},
    }


@pytest.mark.parametrize("split", [False, True], ids=("separate", "split"))
@pytest.mark.parametrize(
    "employment,debit,separate_tax,split_tax",
    [
        (123_000, 440, [41_484, 3_486, 0], [22_884, 18_032, 0]),
        (124_000, 0, [42_060, 3_486, 0], [23_260, 18_232, 0]),
    ],
    ids=("partial", "zero"),
)
def test_restores_baseline_debit_after_masking_an_ani_component(
    split, employment, debit, separate_tax, split_tax, monkeypatch
):
    """The listed £1,260 raises baseline ANI to £124,260 or £125,260.

    From £12,570, taper removes £12,130 or £12,630, so the debit to restore
    is £440 or £0. CPS masks the listed amount. Without pooling, donor tax
    is £7,540 + (£123,000 − £440 − £37,700) × 40% = £41,484 or
    £7,540 + (£124,000 − £37,700) × 40% = £42,060. The spouse pays
    (£30,000 − £12,570) × 20% = £3,486.

    Pooling gives £76,500 or £77,000 each. At the same band rates the donor
    pays £7,540 + (£76,500 − £440 − £37,700) × 40% = £22,884 or
    £7,540 + (£77,000 − £37,700) × 40% = £23,260. The spouse keeps £12,570
    of allowance, giving £18,032 or £18,232.
    """
    year = 2026
    situation = couple(year, employment, 30_000)
    baseline = Simulation(situation=situation)
    settings = {**EXPANDED, **(NEUTRAL if split else {})}
    simulation = Simulation(situation=situation, reform=changes(settings))
    for variant in (baseline, simulation):
        variant.set_input(
            "makes_marriage_allowance_election", year, [True, False, False]
        )
        variant.set_input("marriage_allowance_relinquished", year, [1_260, 0, 0])
        income_tax = variant.tax_benefit_system.parameters.gov.hmrc.income_tax
        components = income_tax.adjusted_net_income_components
        components.update(
            period=str(year),
            value=[*components(str(year)), "marriage_allowance_relinquished"],
        )

    assert baseline.calculate("adjusted_net_income", year)[0] == employment + 1_260
    aggregate = baseline.calculate("allowances", year)
    captured_debit = baseline_marriage_allowance_debit(baseline, year)
    assert aggregate.tolist() == [0, 12_570, 12_570]
    assert captured_debit.tolist() == [debit, 0, 0]
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input(BASELINE_DEBIT, year, captured_debit)

    reads = record_restored_debit_reads(monkeypatch)
    tax = split_tax if split else separate_tax
    assert simulation.calculate("income_tax", year) == pytest.approx(tax)
    np.testing.assert_array_equal(
        restored_statutory_debit(simulation, year, aggregate), captured_debit
    )
    assert simulation.calculate("cps_effective_allowances", year).tolist() == [
        debit,
        12_570,
        12_570,
    ]
    if split:
        assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
            True,
            True,
            False,
        ]
        pooled_income = (employment + 30_000) / 2
        assert simulation.calculate("adjusted_net_income", year).tolist() == [
            pooled_income,
            pooled_income,
            0,
        ]
        assert reads["cps_separate_income"] == {(debit, 0, 0)}
        assert reads["cps_split_income"] == {(debit, 0, 0)}
    else:
        assert simulation.calculate("adjusted_net_income", year).tolist() == [
            employment,
            30_000,
            0,
        ]


@pytest.mark.parametrize("relinquished", [True, False], ids=("relinquished", "none"))
def test_baseline_debit_survives_uncovered_statutory_election_branch(
    relinquished, monkeypatch
):
    """The covered donor keeps £11,310 + £1,260 − £7,570 = £5,000.

    Without the relinquishment the donor keeps £12,570 + £0 − £7,570, the
    same £5,000. The donor pays £0 and the recipient pays
    (£30,000 − £12,570 − £7,570) × 20% = £1,972. Neither £60,000 earner
    can make a statutory election because both pay higher-rate tax.

    A supplied relinquished amount names the elector in place of the
    modelled choice, so no election branch runs, and the full transfer masks
    the covered donor's statutory election for tax calculations. Without one,
    each branch reads the debit the election held as a model value, not one
    it works out again.
    """
    year = 2026
    situation = households(
        couple(year, 30_000, 5_000), couple(year, 60_000, 60_000, child_age=5)
    )
    simulation = Simulation(situation=situation, reform=changes(EXPANDED))
    debit = [0, 1_260 if relinquished else 0, 0, 0, 0, 0]
    aggregate = np.array([12_570] * 6) - debit
    simulation.set_input("allowances", year, aggregate)
    if relinquished:
        simulation.set_input("marriage_allowance_relinquished", year, debit)
    simulation.set_input(BASELINE_DEBIT, year, debit)

    reads = record_restored_debit_reads(monkeypatch)
    branches = (
        "marriage_allowance_without_election",
        "marriage_allowance_first_elects",
        "marriage_allowance_second_elects",
    )
    calculate = Simulation.calculate
    held = {}

    def record_held(self, variable_name=None, period=None, *args, **kwargs):
        values = calculate(self, variable_name, period, *args, **kwargs)
        if variable_name == RESTORED_DEBIT and self.branch_name in branches:
            stored = is_model_value(self, variable_name, periods.period(period), values)
            held.setdefault(self.branch_name, set()).add(stored)
        return values

    monkeypatch.setattr(Simulation, "calculate", record_held)
    election = simulation.calculate("makes_marriage_allowance_election", year)
    assert election.tolist() == [False, relinquished, False, False, False, False]
    if relinquished:
        assert not set(reads) & set(branches)
        assert held == {}
    else:
        assert {branch: reads.get(branch) for branch in branches} == {
            branch: {tuple(debit)} for branch in branches
        }
        assert held == {branch: {True} for branch in branches}
    assert restored_statutory_debit(simulation, year, aggregate).tolist() == debit
    assert simulation.calculate("cps_effective_allowances", year)[:3].tolist() == [
        20_140,
        5_000,
        12_570,
    ]
    assert simulation.calculate("income_tax", year)[:3] == pytest.approx([1_972, 0, 0])
