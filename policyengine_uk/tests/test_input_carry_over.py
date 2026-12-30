"""Each input is judged on whether it carries into later years (#3286).

Core copies an input entered for one year into each later year that has none.
That suits a home or a disability, not a pregnancy or a withdrawal.
input_carry_over.yaml holds the judgement for every plain input, and the ones it
lists under `stops` normally apply only to the year they are entered for.

Amounts worked by hand:

- Lifetime ISA: 25% of a £20,000 withdrawal = £5,000; of £8,000 = £2,000.
- Best Start Foods, 2026-27: 28 weeks at £5.60 = £156.80.
- Pregnancy and Baby Payment, 2026-27: £796.65 for a first child. A later child,
  and the supplement for a multiple birth, are £398.35 each, so twins bring
  £796.65 + 2 x £398.35 = £1,593.35.
"""

from collections import Counter
from pathlib import Path

import pandas as pd
import pytest
import yaml
from policyengine_core.data import Dataset
from policyengine_core.enums import Enum
from policyengine_core.model_api import Reform, Variable
from policyengine_core.periods import MONTH, YEAR

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    HOUSEHOLD_YEAR_SPECIFIC_INPUTS,
    ONE_YEAR_FACTS,
    YEAR_SPECIFIC_INPUTS,
)
from policyengine_uk.entities import Person
from policyengine_uk.system import system

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

JUDGED = yaml.safe_load(
    (Path(__file__).parent / "input_carry_over.yaml").read_text(encoding="utf-8")
)
STOPS = JUDGED["stops"]
STOPS_IN_A_HOUSEHOLD = JUDGED["stops_in_a_household"]
WITHDRAWN = "lifetime_isa_withdrawals"
CHARGE = "lifetime_isa_withdrawal_charge"
PREGNANT = "best_start_pregnancy_weeks"
BABIES = "best_start_expected_babies"
BABY_PAYMENT = "best_start_pregnancy_and_baby_payment"
FOOD_WEEKS = "best_start_foods_pregnancy_paid_weeks"
CONFINED = "uc_is_in_pregnancy_or_post_confinement_period"
YEARS = (2026, 2027, 2028, 2029)


def plain_inputs():
    return {n for n, v in system.variables.items() if v.is_input_variable()}


def test_every_input_is_judged_once():
    groups = [
        STOPS,
        STOPS_IN_A_HOUSEHOLD,
        *JUDGED["carries"].values(),
        *JUDGED["known_faults"].values(),
    ]
    counts = Counter(name for group in groups for name in group)
    inputs = plain_inputs()
    assert sorted(inputs - set(counts)) == [], (
        "Decide whether each of these inputs should carry into later years, "
        "and list it in input_carry_over.yaml, which says how."
    )
    assert sorted(set(counts) - inputs) == [], "These are not plain inputs."
    assert [name for name, count in counts.items() if count > 1] == []


def test_the_inputs_listed_as_stopping_are_the_ones_that_stop():
    assert set(STOPS) == YEAR_SPECIFIC_INPUTS & plain_inputs()
    assert set(STOPS) == ONE_YEAR_FACTS
    assert set(STOPS_IN_A_HOUSEHOLD) == HOUSEHOLD_YEAR_SPECIFIC_INPUTS


def situation(
    person=None, benunit=None, region="SCOTLAND", partner=None, household=None
):
    """Family one holds the entries. Family two has none of them."""
    first = ["claimant"] + (["partner"] if partner is not None else [])
    people = {"claimant": {"age": {2026: 25}, **(person or {})}}
    if partner is not None:
        people["partner"] = {"age": {2026: 25}, **partner}
    people["neighbour"] = {"age": {2026: 25}}
    home = {"region": {2026: region}, "rent": {2026: 0}, "council_tax": {2026: 0}}
    return {
        "people": people,
        "benunits": {
            "one": {
                "members": first,
                "would_claim_uc": {2026: True},
                **(benunit or {}),
            },
            "two": {"members": ["neighbour"], "would_claim_uc": {2026: True}},
        },
        "households": {
            "home one": {"members": first, **home, **(household or {})},
            "home two": {"members": ["neighbour"], **home},
        },
    }


def values(simulation, name, years=YEARS):
    return {
        year: [as_shown(v) for v in simulation.calculate(name, year)] for year in years
    }


def entry(name):
    """A value unlike the default."""
    variable = system.variables[name]
    if variable.value_type is Enum:
        return list(variable.possible_values)[-1].name
    return True if variable.value_type is bool else 7


def as_shown(value):
    """An answer in words by its name, anything else as a number."""
    value = getattr(value, "name", value)
    return str(value) if isinstance(value, str) else round(float(value), 2)


@pytest.mark.parametrize("name", STOPS + STOPS_IN_A_HOUSEHOLD)
@pytest.mark.parametrize("years", [YEARS, YEARS[::-1]], ids=["forwards", "backwards"])
def test_a_stopped_input_applies_to_its_own_year(name, years):
    variable = system.variables[name]
    table = variable.entity.key
    simulation = Simulation(situation=situation(**{table: {name: {2026: entry(name)}}}))
    default = as_shown(variable.default_value)
    expected = {year: [default, default] for year in YEARS}
    expected[2026] = [as_shown(entry(name)), default]
    assert values(simulation, name, years) == expected


@pytest.mark.parametrize("order", ["a", "b", "ab", "ba", "azb", "bza"])
@pytest.mark.parametrize("first", ["2027-01", "2027-05"])
def test_separate_withdrawals(order, first):
    amounts = {
        "a": {2026: 20_000, first: 20_000},
        "b": {"2027-06": 8_000},
        "z": {"2027-05": 20_000, "2027-06": 0},
    }
    sim = Simulation(
        situation={
            "people": {k: {"age": {2026: 25}, WITHDRAWN: amounts[k]} for k in order},
            "benunits": {k: {"members": [k]} for k in order},
            "households": {
                k: {"members": [k], "region": {2026: "SCOTLAND"}} for k in order
            },
        }
    )
    expected = {"a": 5_000, "b": 2_000, "z": 0}
    assert list(sim.calculate(CHARGE, 2027)) == [expected[k] for k in order]


def test_separate_family_observations():
    # The default of one baby is not evidence of an entry.
    case = situation(benunit={BABIES: {"2027-05": 3}})
    case["benunits"]["two"][BABIES] = {"2027-06": 2}
    assert list(Simulation(situation=case).calculate(BABIES, 2027)) == [3, 2]


def test_a_withdrawal_is_charged_once():
    simulation = Simulation(situation=situation({WITHDRAWN: {2026: 20_000}}))
    assert values(simulation, CHARGE) == {
        2026: [5_000, 0],
        2027: [0, 0],
        2028: [0, 0],
        2029: [0, 0],
    }


def test_each_partners_withdrawal_is_charged_in_its_own_year():
    simulation = Simulation(
        situation=situation(
            {WITHDRAWN: {2026: 20_000, 2028: 8_000}},
            partner={WITHDRAWN: {2027: 8_000}},
        )
    )
    assert values(simulation, CHARGE) == {
        2026: [5_000, 0, 0],
        2027: [0, 2_000, 0],
        2028: [2_000, 0, 0],
        2029: [0, 0, 0],
    }


def test_zero_entered_on_purpose_gives_the_same_as_nothing():
    zero = Simulation(situation=situation({WITHDRAWN: {2026: 20_000, 2027: 0}}))
    blank = Simulation(situation=situation({WITHDRAWN: {2026: 20_000}}))
    assert values(zero, CHARGE) == values(blank, CHARGE)


def test_a_withdrawal_entered_for_two_years_applies_to_both():
    simulation = Simulation(situation=situation())
    simulation.set_input(WITHDRAWN, "year:2026:2", [20_000, 0])
    charges = values(simulation, CHARGE)
    assert [charges[year][0] for year in YEARS] == [5_000, 5_000, 0, 0]


@pytest.mark.parametrize("months", [range(1, 13), [5]], ids=["each-month", "May"])
def test_a_pregnancy_entered_by_month_stays_in_its_year(months):
    weeks = {f"2026-{month:02d}": 26 for month in months}
    simulation = Simulation(situation=situation({PREGNANT: weeks}))
    payments = values(simulation, BABY_PAYMENT)
    assert [payments[year][0] for year in YEARS] == [796.65, 0, 0, 0]


def test_an_entry_between_leaves_a_longer_one_in_force():
    simulation = Simulation(situation=situation())
    simulation.set_input(WITHDRAWN, "year:2026:3", [20_000, 0])
    simulation.set_input(WITHDRAWN, 2027, [4_000, 0])
    charges = values(simulation, CHARGE)
    assert [charges[year][0] for year in YEARS] == [5_000, 1_000, 5_000, 0]


def test_a_branch_and_its_parent_keep_their_own_withdrawals():
    simulation = Simulation(situation=situation({WITHDRAWN: {2026: 20_000}}))
    values(simulation, CHARGE)
    branch = simulation.get_branch("later")
    branch.set_input(WITHDRAWN, 2028, [8_000, 0])
    expected = {
        simulation: [5_000, 0, 0, 0],
        branch: [5_000, 0, 2_000, 0],
        branch.clone(): [5_000, 0, 2_000, 0],
    }
    for copy, charged in expected.items():
        charges = values(copy, CHARGE)
        assert [charges[year][0] for year in YEARS] == charged


def test_a_withdrawal_varied_along_an_axis_is_charged_once():
    varied = {"name": WITHDRAWN, "min": 0, "max": 20_000, "count": 3, "period": 2026}
    simulation = Simulation(situation={**situation(), "axes": [[varied]]})
    # Two people in each of the three copies.
    assert values(simulation, CHARGE) == {
        2026: [0, 0, 2_500, 0, 5_000, 0],
        2027: [0] * 6,
        2028: [0] * 6,
        2029: [0] * 6,
    }


def test_a_withdrawal_is_charged_once_in_each_nation_and_from_the_first_year():
    # The charge was 20% from 6 March 2020 to 5 April 2021 (SI 2020/506), and
    # Lifetime ISAs began on 6 April 2017, so 2015 has no charge.
    nations = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
    for entered, charged in (
        (2015, 0),
        # Reg 4(12) voids the account, so none of the £20,000 is charged.
        (2017, 0),
        (2020, 4_000),
        (2023, 5_000),
    ):
        simulation = Simulation(
            situation={
                "people": {n: {"age": {2015: 25}} for n in nations},
                "benunits": {n: {"members": [n]} for n in nations},
                "households": {
                    n: {"members": [n], "region": {2015: n}} for n in nations
                },
            }
        )
        simulation.set_input(WITHDRAWN, entered, [20_000] * 4)
        charges = values(simulation, CHARGE, range(2015, 2027))
        assert charges == {
            year: [charged if year == entered else 0] * 4 for year in range(2015, 2027)
        }


def test_an_input_set_after_a_calculation_applies_to_its_own_year():
    simulation = Simulation(situation=situation({WITHDRAWN: {2026: 20_000}}))
    assert values(simulation, CHARGE)[2028] == [0, 0]
    simulation.set_input(WITHDRAWN, 2028, [8_000, 0])
    charges = values(simulation, CHARGE)
    assert [charges[year][0] for year in YEARS] == [5_000, 0, 2_000, 0]


def test_one_pregnancy_brings_one_payment():
    simulation = Simulation(situation=situation({PREGNANT: {2026: 26}}))
    payments = values(simulation, BABY_PAYMENT)
    assert payments == {
        2026: [796.65, 0],
        2027: [0, 0],
        2028: [0, 0],
        2029: [0, 0],
    }


def test_twins_expected_once_are_not_expected_again():
    simulation = Simulation(
        situation=situation({PREGNANT: {2026: 26, 2028: 26}}, {BABIES: {2026: 2}})
    )
    single = Simulation(situation=situation({PREGNANT: {2028: 26}}))
    payments = values(simulation, BABY_PAYMENT)
    assert payments[2026] == [1_593.35, 0]
    assert payments[2027] == [0, 0]
    assert payments[2028] == values(single, BABY_PAYMENT)[2028]


def test_weeks_of_best_start_foods_are_paid_once():
    simulation = Simulation(situation=situation({FOOD_WEEKS: {2026: 28}}))
    assert values(simulation, "best_start_foods") == {
        2026: [156.8, 0],
        2027: [0, 0],
        2028: [0, 0],
        2029: [0, 0],
    }


def test_welsh_trader_keeps_earlier_pregnancy_entry_in_2020_and_2021():
    case = situation(
        {
            "age": {2018: 40},
            "self_employment_income": {2018: 7_000},
            "hours_worked": {2018: 1_900},
            "employment_status": {2018: "FT_SELF_EMPLOYED"},
            CONFINED: {2018: True},
        },
        region="WALES",
    )
    case["households"]["home one"]["rent"] = {2018: 6_000}
    sim = Simulation(situation=case)
    assert values(sim, CONFINED, range(2018, 2023)) == {
        2018: [1, 0],
        2019: [0, 0],
        2020: [1, 0],
        2021: [1, 0],
        2022: [0, 0],
    }
    # Standard allowance plus housing costs, less 63% of net earnings.
    # Class 2 contributions are £3.05 a week.
    assert sim.calculate("universal_credit", 2020)[0] == pytest.approx(
        409.89 * 12 + 6_000 - 0.63 * (7_000 - 52 * 3.05), abs=0.01
    )


def test_scottish_passport_after_pregnancy():
    case = situation(
        {
            "self_employment_income": {2026: 4000},
            "hours_worked": {2026: 1900},
            "employment_status": {2026: "FT_SELF_EMPLOYED"},
            CONFINED: {2026: True},
        },
        partner={"employment_income": {2026: 10000}, "hours_worked": {2026: 1000}},
    )
    case["people"]["child"] = {"age": {2026: 8}, "would_claim_scp": {2026: True}}
    case["benunits"]["one"]["members"].append("child")
    case["households"]["home one"]["council_tax"] = {2026: 1000}
    for name, nominated in [("claimant", False), ("partner", True)]:
        case["people"][name]["uc_is_responsible_carer"] = {2027: nominated}
    sim = Simulation(situation=case)
    assert sim.calculate("universal_credit", 2027)[0] == 0
    assert sum(sim.calculate("scottish_child_payment", 2027)) == 0
    assert sim.calculate("council_tax_benefit", 2027)[0] == 1000


def test_the_minimum_income_floor_returns_after_a_pregnancy():
    trader = {
        "self_employment_income": {2026: 4_000},
        "hours_worked": {2026: 1_900},
        "employment_status": {2026: "FT_SELF_EMPLOYED"},
    }
    simulation = Simulation(
        situation=situation({**trader, CONFINED: {2026: True}}, partner=trader)
    )
    # The partner, not pregnant, has the floor throughout.
    assert values(simulation, "uc_mif_applies") == {
        2026: [0, 1, 0],
        2027: [1, 1, 0],
        2028: [1, 1, 0],
        2029: [1, 1, 0],
    }


def test_a_reform_its_baseline_and_copies_charge_a_withdrawal_once():
    simulation = Simulation(
        situation=situation({WITHDRAWN: {2026: 20_000}}),
        reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13_000},
    )
    for copy in (
        simulation,
        simulation.baseline,
        simulation.clone(),
        simulation.get_branch("copy"),
    ):
        charges = values(copy, CHARGE)
        assert [charges[year][0] for year in YEARS] == [5_000, 0, 0, 0]


def test_a_reform_that_gives_a_stopped_input_a_formula_decides_its_value():
    class lifetime_isa_withdrawals(Variable):
        value_type = float
        entity = Person
        label = "Gross Lifetime ISA withdrawals"
        definition_period = YEAR

        def formula(person, period, parameters):
            return person.filled_array(8_000)

    class withdraw_every_year(Reform):
        def apply(self):
            self.update_variable(lifetime_isa_withdrawals)

    simulation = Simulation(
        situation=situation({WITHDRAWN: {2026: 20_000}}), reform=withdraw_every_year
    )
    charges = values(simulation, CHARGE)
    assert [charges[year][0] for year in YEARS] == [5_000, 2_000, 2_000, 2_000]


def test_an_input_never_entered_is_not_exported():
    simulation = Simulation(situation=situation())
    assert values(simulation, CHARGE)[2026] == [0, 0]
    frame = simulation.to_input_dataframe(include_computed_variables=True)
    assert CHARGE + "__2026" in frame
    assert [c for c in frame if c.split("__")[0] in STOPS] == []


def test_a_reform_that_makes_a_stopped_input_monthly_keeps_its_months():
    class lifetime_isa_withdrawals(Variable):
        value_type = float
        entity = Person
        label = "Gross Lifetime ISA withdrawals"
        definition_period = MONTH

    class withdraw_monthly(Reform):
        def apply(self):
            self.update_variable(lifetime_isa_withdrawals)

    simulation = Simulation(situation=situation(), reform=withdraw_monthly)
    simulation.set_input(WITHDRAWN, "2026-01", [100, 0])
    simulation.set_input(WITHDRAWN, "2026-10", [500, 0])
    months = ("2026-01", "2026-05", "2026-11")
    assert [simulation.calculate(WITHDRAWN, m)[0] for m in months] == [100, 100, 500]


def test_a_reform_formula_that_starts_later_leaves_earlier_years_alone():
    class lifetime_isa_withdrawals(Variable):
        value_type = float
        entity = Person
        label = "Gross Lifetime ISA withdrawals"
        definition_period = YEAR

        def formula_2028(person, period, parameters):
            return person.filled_array(8_000)

    class withdraw_from_2028(Reform):
        def apply(self):
            self.update_variable(lifetime_isa_withdrawals)

    simulation = Simulation(
        situation=situation({WITHDRAWN: {2026: 20_000}}), reform=withdraw_from_2028
    )
    charges = values(simulation, CHARGE)
    assert [charges[year][0] for year in YEARS] == [5_000, 0, 2_000, 2_000]


@pytest.mark.parametrize(
    "ids, observation",
    [
        ("2028", "2028-05"),
        ("2028-05", "2028-05"),
        ("2028-05", "2028"),
        ("2028-06", "2028"),
    ],
)
def test_a_month_in_a_core_dataset_reaches_the_right_rows(ids, observation):
    # 2028 lists its people and families in the opposite order to 2026.
    class FamilyData(Dataset):
        def __init__(self):
            pass

        def load_dataset(self):
            return {
                "person_id": {
                    "2026": [1, 2],
                    ids: [2, 1],
                    **({"2028-05": [1, 2]} if ids == "2028-06" else {}),
                },
                "person_benunit_id": {"2026": [10, 20], ids: [20, 10]},
                "person_household_id": {"2026": [1, 2], ids: [2, 1]},
                "benunit_id": {"2026": [10, 20], ids: [20, 10]},
                "household_id": {"2026": [1, 2]},
                "household_weight": {"2026": [1.0, 1.0]},
                "region": {"2026": ["SCOTLAND", "SCOTLAND"]},
                "council_tax": {"2026": [0, 0]},
                "rent": {"2026": [0, 0]},
                "tenure_type": {"2026": ["OWNED_OUTRIGHT"] * 2},
                "age": {"2026": [25, 25]},
                WITHDRAWN: {observation: [0, 8_000]},
                BABIES: {observation: [1, 3]},
            }

    if ids == "2028-06":
        with pytest.raises(ValueError, match="Ambiguous identifier order"):
            Simulation(dataset=FamilyData())
        return
    simulation = Simulation(dataset=FamilyData())
    assert values(simulation, CHARGE) == {
        2026: [0, 0],
        2027: [0, 0],
        2028: [2_000, 0],
        2029: [0, 0],
    }
    assert values(simulation, BABIES, (2027, 2028, 2029)) == {
        2027: [1, 1],
        2028: [3, 1],
        2029: [1, 1],
    }


def test_core_dataset_keeps_each_years_observations():
    class FamilyData(Dataset):
        def __init__(self):
            pass

        def load_dataset(self):
            return {
                "person_id": {2026: [1, 2], 2027: [2, 1]},
                "person_benunit_id": {2026: [10, 20]},
                "person_household_id": {2026: [1, 2]},
                "benunit_id": {2026: [10, 20], 2027: [10, 5]},
                "household_id": {2026: [1, 2]},
                "household_weight": {2026: [1.0, 1.0]},
                "region": {2026: ["SCOTLAND", "SCOTLAND"]},
                "council_tax": {2026: [0, 0]},
                "rent": {2026: [0, 0]},
                "tenure_type": {2026: ["OWNED_OUTRIGHT"] * 2},
                "age": {2026: [25, 25]},
                WITHDRAWN: {2026: [20_000, 0], 2027: [0, 20_000]},
                BABIES: {2027: [2, 3]},
                "employment_income_tax_paid": {2027: [0, 500]},
                PREGNANT: {2027: [0, 26]},
                FOOD_WEEKS: {2027: [0, 28]},
                CONFINED: {2027: [False, True]},
                "lifetime_isa_withdrawals_towards_first_home": {2034: [8_000, 0]},
            }

    simulation = Simulation(dataset=FamilyData())
    assert values(simulation, CHARGE) == {
        2026: [5_000, 0],
        2027: [5_000, 0],
        2028: [0, 0],
        2029: [0, 0],
    }
    assert values(simulation, "employment_income_tax_paid", (2027,)) == {2027: [500, 0]}
    for name, amount in ((BABIES, 2), (PREGNANT, 26), (FOOD_WEEKS, 28), (CONFINED, 1)):
        default = system.variables[name].default_value
        assert values(simulation, name, (2026, 2027, 2028)) == {
            2026: [default, default],
            2027: [amount, default],
            2028: [default, default],
        }
    home = "lifetime_isa_withdrawals_towards_first_home"
    assert values(simulation, home, (2034, 2035)) == {2034: [8_000, 0], 2035: [0, 0]}


def test_a_projected_dataset_leaves_the_stopped_inputs_in_their_year():
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [25],
                WITHDRAWN: [20_000.0],
                PREGNANT: [26],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1], "would_claim_uc": [True]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["SCOTLAND"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=2026,
    )
    simulation = Simulation(dataset=dataset)
    # 2032 is the last projected year. Core serves 2034 from what is stored.
    years = (2026, 2027, 2032, 2034)
    assert values(simulation, CHARGE, years) == {
        2026: [5_000],
        2027: [0],
        2032: [0],
        2034: [0],
    }
    payments = values(simulation, BABY_PAYMENT, years)
    assert [payments[year][0] for year in years] == [796.65, 0, 0, 0]


@pytest.mark.parametrize("name", STOPS)
def test_the_stopped_inputs_stay_plain_inputs(name):
    # The web app offers only plain inputs when a user adds a household fact.
    assert system.variables[name].is_input_variable()


@pytest.mark.parametrize(
    "second, charged",
    [({}, 0), ({2026: 0}, 0), ({2026: 20_000}, 5_000)],
    ids=["left-blank", "no-second", "second-entered"],
)
def test_a_second_years_withdrawal_must_be_entered(second, charged):
    # One saver withdraws £20,000 in 2025-26 only, another in both years. With
    # 2026-27 left blank they look alike, and the input's text says that blank
    # means none. Entered, the second withdrawal is charged 25% = £5,000.
    case = situation(
        {
            "age": {2025: 35},
            "employment_income": {2025: 24_000},
            WITHDRAWN: {2025: 20_000, **second},
        },
        region="WALES",
    )
    charges = values(Simulation(situation=case), CHARGE, (2025, 2026, 2027))
    assert charges == {2025: [5_000, 0], 2026: [charged, 0], 2027: [0, 0]}


@pytest.mark.parametrize(
    "nominated, award", [("partner", 8_771.88), ("trader", 12_284.20)]
)
@pytest.mark.parametrize("pregnant", [{}, {2025: True}], ids=["never", "in-2025"])
def test_after_a_pregnancy_the_nomination_decides_the_floor(nominated, award, pregnant):
    """A trader who had a baby in 2025-26, and a partner with fewer hours.

    The responsible carer of a child under one has no work-related requirements
    (Welfare Reform Act 2012 s. 19(2)(c)), so no floor. The couple choose the
    carer. test_without_a_nomination_the_earlier_entry_stands has the blank case.

    2026-27: allowance 12 x £666.97 and two children at 12 x £303.94 make
    £15,298.20. Pay is £10,000 and the work allowance £8,520.
    - Trader nominated: 55% of (£4,000 + £10,000 - £8,520) is £3,014.
    - Partner nominated: the trader's floor is £23,132.20 less £2,112.44 tax and
      £633.73 National Insurance, £20,386.03. The partner has no threshold, so
      the couple's is the same (reg. 62(3)) and they count as earning it
      between them. 55% of (£20,386.03 - £8,520) is £6,526.32.
    """
    years = (2025, 2026)

    def person(**facts):
        return {name: dict.fromkeys(years, value) for name, value in facts.items()}

    people = {
        "trader": {
            **person(
                age=30,
                self_employment_income=4_000,
                hours_worked=1_900,
                employment_status="FT_SELF_EMPLOYED",
            ),
            CONFINED: pregnant,
        },
        "partner": person(age=30, employment_income=10_000, hours_worked=1_000),
        "child": person(age=8),
        "baby": person(age=0),
    }
    for name in ("trader", "partner"):
        people[name]["uc_is_responsible_carer"] = {2026: name == nominated}
    members = list(people)
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"one": {"members": members, **person(would_claim_uc=True)}},
            "households": {
                "home": {
                    "members": members,
                    **person(region="NORTH_WEST", rent=0, council_tax=0),
                }
            },
        }
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize("second, paid", [({}, 0), ({2026: 20}, 112)])
def test_food_weeks_are_entered_for_each_year_of_one_pregnancy(second, paid):
    # A pregnancy that runs over 5 April: 10 eligible weeks in 2025-26 and 20 in
    # 2026-27, which pay 20 x £5.60 = £112. Blank means no weeks.
    simulation = Simulation(situation=situation({FOOD_WEEKS: {2025: 10, **second}}))
    paid_by_year = values(simulation, "best_start_foods", (2026, 2027))
    assert paid_by_year == {2026: [paid, 0], 2027: [0, 0]}


def couple_after_a_pregnancy(baby=0, second_year=None, nominated=None, profit=4_000):
    """A trader who was pregnant in 2025-26, a partner with fewer hours and pay of
    £10,000, a child of 8 and the baby, North West."""
    years = (2025, 2026)
    trader = {
        "age": 30,
        "self_employment_income": profit,
        "hours_worked": 1_900,
        "employment_status": "FT_SELF_EMPLOYED",
    }
    partner = {"age": 30, "employment_income": 10_000, "hours_worked": 1_000}
    people = {
        name: {fact: dict.fromkeys(years, value) for fact, value in facts.items()}
        for name, facts in [
            ("trader", trader),
            ("partner", partner),
            ("child", {"age": 8}),
        ]
    }
    if baby is not None:
        people["baby"] = {"age": {2025: 0, 2026: baby}}
    people["trader"][CONFINED] = {2025: True}
    if second_year is not None:
        people["trader"][CONFINED][2026] = second_year
    if nominated:
        for name in ("trader", "partner"):
            people[name]["uc_is_responsible_carer"] = {2026: name == nominated}
    members = list(people)
    home = {"region": "NORTH_WEST", "rent": 0, "council_tax": 0}
    return {
        "people": people,
        "benunits": {"one": {"members": members, "would_claim_uc": {2026: True}}},
        "households": {
            "home": {
                "members": members,
                **{fact: dict.fromkeys(years, value) for fact, value in home.items()},
            }
        },
    }


@pytest.mark.parametrize(
    "facts, award",
    [
        # Nobody says who the carer is: as if the trader is, as on main.
        ({}, 12_284.20),
        ({"baby": 1}, 12_284.20),
        ({"baby": 2}, 12_284.20),
        # Each answer is followed.
        ({"nominated": "partner"}, 8_771.88),
        ({"nominated": "partner", "baby": 2}, 3_271.88),
        ({"nominated": "trader", "baby": 2}, 12_284.20),
        ({"second_year": False}, 8_771.88),
    ],
)
def test_without_a_nomination_the_earlier_entry_stands(facts, award):
    # The sums are in test_after_a_pregnancy_the_nomination_decides_the_floor.
    # With a baby of 1 or 2 the partner has a threshold of their own, 16 hours, so
    # their £10,000 counts beside the trader's floor: 55% of £10,000 is £5,500.
    simulation = Simulation(situation=couple_after_a_pregnancy(**facts))
    result = simulation.calculate("universal_credit", 2026)[0]
    assert result == pytest.approx(award, abs=0.01)
