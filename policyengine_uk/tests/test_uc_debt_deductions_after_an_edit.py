"""Compare debt deductions at the household's current circumstances (#3653)."""

import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations.current_law_values import export_current_law_values

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
    allocate_uc_reductions,
)

REFORM = {"gov.hmrc.income_tax.rates.uk[1].rate": {"2015-01-01.2100-12-31": 0.46}}
AWARD = "universal_credit_pre_benefit_cap"


def singles(year=2026, regions=("LONDON",), **person):
    case = {"people": {}, "benunits": {}, "households": {}}
    for i, region in enumerate(regions):
        key = str(i)
        case["people"][key] = {name: {year: value} for name, value in person.items()}
        case["benunits"][key] = {
            "members": [key],
            "uc_deduction_random_draw": {year: 0.2},
        }
        case["households"][key] = {"members": [key], "region": {year: region}}
    return case


def test_edited_age_keeps_the_deduction():
    sim = Simulation(situation=singles(age=70), reform=REFORM)
    sim.set_input("age", 2026, [35])
    # SI 2013/376 reg 36: £424.90 x 12. The model takes 15% and
    # other components of net income total -£80 in the unchanged case.
    for name, amount in (
        ("uc_deductions", 764.82),
        ("universal_credit", 4333.98),
        ("household_net_income", 4253.98),
    ):
        assert sim.calculate(name, 2026)[0] == pytest.approx(amount, abs=0.001)


@pytest.mark.parametrize("copy", ["original", "clone", "branch"])
@pytest.mark.parametrize("calculated", [False, True])
def test_removing_income_restores_a_current_law_award(copy, calculated):
    sim = Simulation(situation=singles(age=35, employment_income=60000), reform=REFORM)
    if calculated:
        assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(0, abs=0.001)
    if copy == "clone":
        sim = sim.clone()
    elif copy == "branch":
        sim = sim.get_branch("no_pay")
    sim.delete_arrays("employment_income_before_lsr", 2026)
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(764.82, abs=0.001)


def test_supplied_nil_award_expires_on_edit():
    case = singles(age=70)
    current = Simulation(situation=case).current_law_simulation()
    sim = Simulation(situation=case, reform=REFORM)
    sim.supply_current_law_values(export_current_law_values(current, 2026))
    sim.set_input("age", 2026, [35])
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(764.82, abs=0.001)


@pytest.mark.parametrize("year", range(2015, 2031))
def test_age_edits_with_and_without_an_award(year):
    # Only some households have awards. A tax rate above their incomes
    # cannot have created any of them, even at the age boundaries.
    ages = [24, 25, 26, 65, 66, 67, 68, 70]
    regions = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
    sim = Simulation(
        situation=singles(year, regions * len(ages), age=70), reform=REFORM
    )
    sim.set_input("age", year, np.repeat(ages, len(regions)))
    assert sim.calculate("uc_award_carries_deductions", year).all()


def test_only_a_nil_current_law_award_exempts_a_new_claim():
    case = singles(regions=["LONDON"] * 2, age=35)
    sim = Simulation(situation=case, reform=REFORM)
    current = Simulation(situation=case).current_law_simulation()
    current.set_input(AWARD, 2026, [0, 0.01])
    sim.supply_current_law_values(export_current_law_values(current, 2026))
    assert list(sim.calculate("uc_award_carries_deductions", 2026)) == [False, True]


def test_demand_either_side_of_available_uc():
    # Schedule 6 para 3(1)(a): retain 12 monthly pennies from £100.12.
    deductions, _ = allocate_uc_reductions(
        100.12, 0, np.array([99.99, 100, 100.01]), np.inf, 0.12
    )
    assert deductions == pytest.approx([99.99, 100, 100], abs=0.001)


@pytest.mark.parametrize("calculated", [False, True])
def test_new_pay_makes_the_award_reform_only(calculated):
    # At a zero taper the allowance survives £40,000 pay. At 55%
    # even £10,000 net pay would exhaust the £5,098.80 allowance.
    reform = {
        "gov.dwp.universal_credit.means_test.reduction_rate": {
            "2026-01-01.2100-12-31": 0.0
        }
    }
    sim = Simulation(situation=singles(age=35), reform=reform)
    if calculated:
        assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(
            764.82, abs=0.001
        )
    sim.set_input("employment_income", 2026, [40000])
    assert sim.calculate(AWARD, 2026)[0] == pytest.approx(5098.80, abs=0.001)
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(0, abs=0.001)


def test_branch_overrides_age_after_calculation_without_changing_parent():
    sim = Simulation(situation=singles(age=70), reform=REFORM)
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(0, abs=0.001)
    branch = sim.get_branch("younger")
    branch.set_input("age", 2026, [35])
    clone = branch.clone()
    branch.set_input("age", 2026, [70])
    assert clone.calculate("uc_deductions", 2026)[0] == pytest.approx(764.82, abs=0.001)
    for original in (branch, sim):
        assert original.calculate("uc_deductions", 2026)[0] == pytest.approx(
            0, abs=0.001
        )


def uc_reform(parameter, amount):
    return {"gov.dwp.universal_credit." + parameter: {"2026-01-01.2100-12-31": amount}}


def test_measuring_a_pay_rise_keeps_existing_debts():
    from policyengine_uk.dynamics.progression import calculate_derivative

    sim = Simulation(
        situation=singles(age=35, employment_income=8900),
        reform=uc_reform("means_test.reduction_rate", 0.40),
    )
    # Regs 22 and 36. £424.90 x 12 exceeds 55% of £8,900. On the
    # £1,000 step only the reform taper changes net UC, by £400.
    assert sim.calculate("marginal_tax_rate", 2026)[0] == pytest.approx(0.4000)
    # £150 employer NIC on the step leaves £600 of £1,150.
    assert sim.calculate("marginal_tax_rate_wrt_employer_cost", 2026)[
        0
    ] == pytest.approx(550 / 1150)
    assert calculate_derivative(sim, "household_net_income", year=2026)[
        0
    ] == pytest.approx(0.6000)
    sim.set_input("employment_income", 2026, [9900])
    assert sim.calculate("uc_deductions", 2026)[0] == 0


class AbolishIIDB(Reform):
    def apply(self):
        self.neutralize_variable("iidb")


@pytest.mark.parametrize("later", [False, True])
def test_neutralisation_is_not_an_edit(later):
    sim = Simulation(
        situation=singles(age=35, iidb=6000), reform=REFORM if later else AbolishIIDB
    )
    if later:
        sim.apply_reform(AbolishIIDB)
    # Reg 66 counts £6,000 in current law, more than £424.90 x 12.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        5098.8000, abs=0.001
    )


def test_repriced_health_element_stays_out_of_current_law_after_edit():
    case = singles(age=35, private_pension_income=11000)
    case["benunits"]["0"]["uc_LCWRA_element"] = {2026: 5157.60}
    sim = Simulation(
        situation=case,
        reform=uc_reform("rebalancing.protected_health_element", 600),
    )
    sim.set_input("age", 2026, [36])
    # Only the reform gives an award: (£424.90 + £600) x 12 - £11,000.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        1298.8000, abs=0.001
    )


@pytest.mark.parametrize(
    "parameter, value, old, new, debt",
    [
        # The debt is 15% of £424.90 x 12 even under a 25% cap.
        ("deductions.cap", 0.25, 60000, 0, 764.8200),
        # £5,500 exhausts the ordinary allowance, but not £524.90 x 12.
        ("standard_allowance.amount.SINGLE_OLD", 524.90, 0, 10000, 0.0000),
    ],
)
def test_real_pay_edit_under_uc_reform(parameter, value, old, new, debt):
    sim = Simulation(
        situation=singles(age=35, employment_income=old),
        reform=uc_reform(parameter, value),
    )
    sim.set_input("employment_income", 2026, [new])
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(debt, abs=0.001)


def test_pay_step_inside_labour_supply_response():
    responses = "gov.simulation.labour_supply_responses."
    reform = {
        **uc_reform("means_test.reduction_rate", 0.40),
        responses + "substitution_elasticity": {"2026": 0.25},
    }
    sim = Simulation(situation=singles(age=35, employment_income=8900), reform=reform)
    # Current law leaves 12 monthly pennies before the step and nothing
    # afterwards. £8,900 x 0.25 x (0.60 / (1 - 0.12 / 1,000) - 1).
    assert sim.calculate("employment_income_behavioral_response", 2026)[
        0
    ] == pytest.approx(-889.8398, abs=0.001)


def test_edited_pension_at_current_law_limit():
    case = singles(regions=["LONDON"] * 2, age=35, employment_income=1200)
    for family in case["benunits"].values():
        family["uc_latent_deduction_rate"] = {2026: 0.10}
    sim = Simulation(situation=case, reform=uc_reform("means_test.reduction_rate", 0))
    # £424.90 x 12 - 55% of £1,200 = £4,438.80. Even one penny
    # of current-law award means the reform retains the 10% debt.
    sim.set_input("private_pension_income", 2026, [4438.80, 4438.79])
    assert sim.calculate("uc_deductions", 2026) == pytest.approx(
        [0.0000, 509.8800], abs=0.001
    )


def test_welsh_childcare_limit_after_pay_edit():
    case = singles(regions=["WALES"], age=35, employment_income=0)
    case["people"]["child"] = {"age": {2026: 3}}
    for entity in ("benunits", "households"):
        case[entity]["0"]["members"].append("child")
    case["benunits"]["0"]["uc_latent_deduction_rate"] = {2026: 0.10}
    sim = Simulation(situation=case, reform=uc_reform("means_test.reduction_rate", 0))
    sim.set_input("employment_income", 2026, [90000, 0])
    # £90,000 + (£424.90 + £303.94) x 12 + £1,406.60 child benefit
    # exceeds the £100,000 limit once the reform-only award is paid in full.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        8746.0800, abs=0.001
    )
    assert sim.calculate("wales_childcare_offer", 2026)[0] == 0


def weighted_singles(count, reform, family=None, **person):
    import pandas as pd

    from policyengine_uk import Microsimulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

    ids = np.arange(1, count + 1)
    rows = UKSingleYearDataset(
        person=pd.DataFrame(
            dict(
                person_id=ids,
                person_benunit_id=ids,
                person_household_id=ids,
                age=35,
                **person,
            )
        ),
        benunit=pd.DataFrame(
            dict(benunit_id=ids, uc_deduction_random_draw=0.2, **(family or {}))
        ),
        household=pd.DataFrame(
            dict(household_id=ids, region="LONDON", household_weight=1.0)
        ),
        fiscal_year=2026,
    )
    return Microsimulation(
        dataset=UKMultiYearDataset(datasets=[rows]),
        reform=reform,
        warn_on_missing_takeup_inputs=False,
    )


def test_dynamics_keeps_pay_before_response():
    sim = weighted_singles(
        1,
        uc_reform("means_test.reduction_rate", 0.40),
        employment_income=9300,
        hours_worked=1820,
        is_male=True,
    )
    sim.apply_dynamics(2026)
    # Regs 22 and 36. Only the response takes pay below £5,098.80 / 55%.
    pay = np.asarray(sim.calculate("employment_income", 2026))[0]
    assert pay * 0.55 < 5098.8000
    assert np.asarray(sim.calculate("uc_deductions", 2026))[0] == 0.0000
    assert np.asarray(sim.calculate("universal_credit", 2026))[0] == pytest.approx(
        5098.8000 - 0.40 * pay, abs=0.001
    )
    sim.set_input("employment_income", 2026, [8672])
    assert np.asarray(sim.calculate("uc_deductions", 2026))[0] == pytest.approx(
        764.8200, abs=0.001
    )


def test_carers_starting_uc_on_a_pay_step():
    from policyengine_uk.dynamics.progression import calculate_derivative

    case = singles(regions=["LONDON"] * 3, age=35, employment_income=8900)
    for key, iidb in zip(("0", "1"), (2000, 1000)):
        case["people"][key].update(
            employment_income={2026: 10500}, care_hours={2026: 35}, iidb={2026: iidb}
        )
    sim = Simulation(situation=case, reform=uc_reform("means_test.reduction_rate", 0.4))
    # Regs 22, 30, 36 and 66. £7,610.88 less 55% of £11,500 and IIDB
    # leaves only the second carer on UC under current law. At 40% they
    # get £1,010.88 and £2,010.88 - £764.82. Both lose £4,495.40 of
    # Carer's Allowance and save £485.08 tax. The third keeps their debt.
    gains = np.array([-1999.4400, -1764.2600, 600.0000])
    assert sim.calculate("marginal_tax_rate", 2026) == pytest.approx(1 - gains / 1000)
    assert sim.calculate("marginal_tax_rate_wrt_employer_cost", 2026) == pytest.approx(
        1 - gains / 1150
    )
    assert np.asarray(
        calculate_derivative(sim, "household_net_income", year=2026)
    ) == pytest.approx([-1.9994, -1.7643, 0.6000])


def test_subsample_keeps_current_law_health_element():
    sim = weighted_singles(
        3,
        uc_reform("rebalancing.protected_health_element", 600),
        family=dict(
            uc_LCWRA_element=5157.60, uc_receives_new_claimant_health_element=False
        ),
        private_pension_income=11000,
    )
    sim.subsample(n=1, time_period=2026, seed=3653)
    # £5,098.80 + £5,157.60 < £11,000. Only £600 x 12 creates UC.
    assert np.asarray(sim.calculate("universal_credit", 2026)) == pytest.approx(
        [1298.8000], abs=0.001
    )


def test_a_capital_gains_rate_works_out_no_universal_credit():
    # The rate reads capital gains tax alone. Universal Credit for a whole
    # survey takes too much memory at this point.
    case = singles(age=45, employment_income=60_000, capital_gains=50_000)
    sim = Simulation(situation=case, reform=REFORM)
    rate = sim.calculate("marginal_tax_rate_on_capital_gains", 2026)
    assert rate == pytest.approx([0.24], abs=1e-4)
    assert not sim.get_holder(AWARD).get_known_periods()


def test_a_subset_shares_the_remembered_entries():
    from policyengine_uk.utils.current_law import built_inputs
    from policyengine_uk.utils.household_subset import household_subset

    case = singles(regions=["LONDON", "WALES", "SCOTLAND"])
    for person, age in zip(case["people"].values(), (30, 40, 50)):
        person["age"] = {2026: age}
    sim = Simulation(situation=case, reform=REFORM)

    def ages(simulation):
        entries = built_inputs(simulation).items()
        return next(v.tolist() for (name, _), v in entries if name == "age")

    # A copy of every entry for each subset doesn't fit into memory.
    with household_subset(sim, "two", np.array([False, True, True])) as two:
        inner = two.simulation
        assert inner._built_inputs.built is sim._built_inputs.built
        assert ages(inner) == [40, 50]
        with household_subset(inner, "one", np.array([False, True])) as one:
            assert one.simulation._built_inputs.built is sim._built_inputs.built
            assert ages(one.simulation) == [50]
    assert ages(sim) == [30, 40, 50]


def test_response_preserves_an_earlier_edit_in_a_subset():
    from policyengine_uk.utils.current_law import store_response
    from policyengine_uk.utils.household_subset import household_subset

    sim = Simulation(
        situation=singles(regions=["LONDON"] * 3, age=35, employment_income=8900),
        reform=uc_reform("means_test.reduction_rate", 0.40),
    )
    sim.set_input("employment_income", 2026, [8900, 9300, 8900])
    store_response(sim, "employment_income", 2026, [8672, 8672, 8672])
    # Only £9,300 exhausts £5,098.80 at 55%. At £8,900 the debt is
    # 15% of £5,098.80. A subsequent real edit at the same pay counts.
    with household_subset(sim, "last_two", np.array([False, True, True])) as subset:
        branch = subset.simulation
        assert branch.calculate("uc_deductions", 2026) == pytest.approx(
            [0.0000, 764.8200], abs=0.001
        )
        branch.set_input("employment_income", 2026, [8672, 8672])
        assert branch.calculate("uc_deductions", 2026) == pytest.approx(
            [764.8200, 764.8200], abs=0.001
        )
    assert sim.calculate("uc_deductions", 2026) == pytest.approx(
        [764.8200, 0.0000, 764.8200], abs=0.001
    )


def test_a_copy_built_again_from_another_situation():
    # The couple's election cuts the copy down to their household.
    template = Simulation(situation={"people": {"one": {"age": {2026: 40}}}})
    copy = template.clone(clone_tax_benefit_system=False)
    people = {
        "alone": {"age": {2026: 40}, "employment_income": {2026: 20_000}},
        "earner": {"age": {2026: 40}, "employment_income": {2026: 20_000}},
        "partner": {"age": {2026: 40}, "employment_income": {2026: 0}},
    }
    copy.build_from_situation(
        {
            "people": people,
            "benunits": {
                "single": {"members": ["alone"]},
                "couple": {
                    "members": ["earner", "partner"],
                    "is_married": {2026: True},
                },
            },
            "households": {
                "first": {"members": ["alone"]},
                "second": {"members": ["earner", "partner"]},
            },
        }
    )
    # (£20,000 - £12,570) x 20%, and £1,260 x 20% less for the couple.
    assert copy.calculate("income_tax", 2026).tolist() == pytest.approx(
        [1_486, 1_234, 0], abs=0.001
    )
