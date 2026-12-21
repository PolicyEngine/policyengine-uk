"""Parameter-gated structural reforms follow their calculation periods.

Issue #1800 concerns constructor dispatch, which the policy YAML runner's
explicit reform classes bypass. These public Simulation cases therefore use
dated dictionaries and equivalent Scenario construction. They preserve the
existing contributed formulas, rather than asserting new statutory policy.

The expanded-MA cases retain the model's basic-rate tax reduction:
at GBP80,000 the GBP1,260 transfer saves GBP252 at20%, without reducing
earned taxable income. The reported-only cases declare synthetic survey reports;
their isolated payments are not claims of natural statutory entitlement.
"""

import copy
import math
import warnings

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    create_expanded_ma_reform,
    expanded_ma_reform,
    marriage_neutral_it_reform,
)
from policyengine_uk.reforms.reforms import apply_period_aware_reform
from policyengine_uk.utils.scenario import Scenario


YEARS = (2025, 2026, 2027)
CPS = "gov.contrib.cps.marriage_tax_reforms"
EXPAND = f"{CPS}.expanded_ma.remove_income_condition"
MA_RATE = f"{CPS}.expanded_ma.ma_rate"
MA_CHILD_AGE = f"{CPS}.expanded_ma.max_child_age"
NEUTRAL = f"{CPS}.marriage_neutral_it.neutralise_income_tax"
HOUSEHOLD_HICBC = "gov.contrib.conservatives.cb_hitc_household"
SCP = "gov.contrib.scotland.scottish_child_payment.in_effect"
REPORTED_ONLY = "gov.contrib.policyengine.disable_simulated_benefits"
FY2026 = "2026-04-06.2027-04-05"


@pytest.fixture(params=("dict", "scenario"))
def route(request):
    return request.param


def annual(value, years=YEARS):
    return {year: value for year in years}


def construct(situation=None, changes=None, route="dict", dataset=None):
    kwargs = (
        {"situation": copy.deepcopy(situation)} if situation else {"dataset": dataset}
    )
    if changes:
        if route == "dict":
            kwargs["reform"] = changes
        else:
            kwargs["scenario"] = Scenario.from_reform(changes)
    simulation = Simulation(**kwargs)
    assert simulation.default_input_period == 2025
    return simulation


def money(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def equals(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=0.01)


def couple(earnings=(80_000, 0), child=False, region="LONDON", years=YEARS):
    people = {}
    for index, income in enumerate(earnings):
        people[f"person{index + 1}"] = {
            "age": {year: year - (1985 + index) for year in years},
            "date_of_birth": annual((1985 + index) * 10_000 + 1006, years),
            "employment_income": annual(income, years),
            "marital_status": annual("MARRIED", years),
            "would_claim_marriage_allowance": annual(True, years),
        }
    if child:
        people["child1"] = {
            "age": {year: year - 2015 for year in years},
            "date_of_birth": annual(20151006, years),
            "employment_income": annual(0, years),
            "marital_status": annual("SINGLE", years),
            "would_claim_scp": annual(True, years),
        }
    members = list(people)
    return {
        "people": people,
        "benunits": {
            "benunit": {
                "members": members,
                "is_married": annual(True, years),
                "would_claim_child_benefit": annual(True, years),
                "child_benefit_opts_out": annual(False, years),
            }
        },
        "households": {
            "household": {"members": members, "region": annual(region, years)}
        },
    }


def scp_family(year, age=0, region="SCOTLAND", takes_up=True):
    """An explicit October6 birthday agrees with the supplied annual age."""
    return {
        "people": {
            "person1": {
                "age": {year: 40},
                "date_of_birth": {year: (year - 40) * 10_000 + 1006},
            },
            "child1": {
                "age": {year: age},
                "date_of_birth": {year: (year - age) * 10_000 + 1006},
                "would_claim_scp": {year: takes_up},
            },
        },
        "benunits": {
            "benunit": {
                "members": ["person1", "child1"],
                # A declared qualifying award; SCP itself is not overridden.
                "universal_credit": {year: 5_000},
            }
        },
        "households": {
            "household": {"members": ["person1", "child1"], "region": {year: region}}
        },
    }


def reported_dataset():
    """Three public adults, with all ten supported years supplied explicitly."""
    datasets = []
    for year in range(2025, 2035):
        roles = [True, False, True] if year == 2026 else [True, True, False]
        multiplier = 1 if year == 2025 else 10
        person = pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": [1, 1, 1],
                "person_household_id": [1, 1, 1],
                "age": [40.0, 39.0, 30.0],
                "is_claimant_or_partner": roles,
                "child_benefit_reported": np.array([111.0, 222.0, 333.0]) * multiplier,
                "esa_income_reported": np.array([100.0, 200.0, 300.0]) * multiplier,
                "carers_allowance_reported": [4_000.0, 0.0, 0.0],
                "care_hours": [40.0, 0.0, 0.0],
            }
        )
        datasets.append(
            UKSingleYearDataset(
                person=person,
                benunit=pd.DataFrame({"benunit_id": [1]}),
                household=pd.DataFrame(
                    {
                        "household_id": [1],
                        "region": ["SCOTLAND" if year == 2026 else "LONDON"],
                        "household_weight": [1.0],
                        "tenure_type": ["OWNED_OUTRIGHT"],
                        "rent": [0.0],
                        "council_tax": [0.0],
                    }
                ),
                fiscal_year=year,
            )
        )
    return UKMultiYearDataset(datasets=datasets)


def test_future_expanded_ma_applies_only_inside_interval(route):
    """12570 x10%, rounded up to10, gives1260; basic-rate credit saves252."""
    simulation = construct(couple(), {EXPAND: {FY2026: True}}, route)
    for year in YEARS:
        active = year == 2026
        equals(
            money(simulation, "marriage_allowance", year), [1_260 if active else 0, 0]
        )
        # Step6 credit:19432 - MA*20%, with earned taxable income unchanged.
        equals(money(simulation, "income_tax", year), [19_180 if active else 19_432, 0])


def test_expanded_ma_child_limit_follows_calculation_period():
    changes = {
        EXPAND: {"2025-04-06.2028-04-05": True},
        MA_CHILD_AGE: {"2025": 5, "2026": 15, "2027": 5},
    }
    simulation = construct(couple(child=True), changes)
    for year in YEARS:
        equals(
            money(simulation, "marriage_allowance", year),
            [1_260 if year == 2026 else 0, 0, 0],
        )


def test_expanded_ma_rate_only_later_change_preserves_off_year_statutory_cap(route):
    # Both spouses meet the statutory rate test at GBP40,000 + GBP0. A
    # rate-only reform must keep that test, rather than admit higher earners.
    simulation = construct(couple((40_000, 0)), {MA_RATE: {FY2026: 0.2}}, route)
    for year in YEARS:
        active = year == 2026
        # The reform's own20% cap is2520 after rounding, saving504 at20%.
        equals(
            money(simulation, "marriage_allowance", year),
            [2_520 if active else 1_260, 0],
        )
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year),
            [2_520 if active else 1_260] * 2,
        )
        equals(money(simulation, "income_tax", year), [4_982 if active else 5_234, 0])


def test_statutory_marriage_allowance_rate_alone_does_not_activate_cps():
    statutory = "gov.hmrc.income_tax.allowances.marriage_allowance.max"
    simulation = construct(couple(), {statutory: {FY2026: 0.0}})
    for year in YEARS:
        equals(money(simulation, "marriage_allowance", year), [0, 0])
        equals(money(simulation, "income_tax", year), [19_432, 0])


def test_marriage_neutral_income_tax_applies_only_inside_interval(route):
    simulation = construct(couple(), {NEUTRAL: {FY2026: True}}, route)
    for year in YEARS:
        active = year == 2026
        equals(
            money(simulation, "net_income", year),
            [40_000, 40_000] if active else [80_000, 0],
        )
        # Each spouse pays(40000-12570)*20%=5486 after an advantageous split.
        equals(
            money(simulation, "income_tax", year),
            [5_486, 5_486] if active else [19_432, 0],
        )


def test_household_hicbc_applies_only_inside_interval(route):
    simulation = construct(
        couple((45_000, 45_000), child=True), {HOUSEHOLD_HICBC: {FY2026: True}}, route
    )
    for year in YEARS:
        child_benefit = float(money(simulation, "child_benefit", year).sum())
        assert child_benefit > 0
        # Each individual is below60000; combined90000 exceeds80000, so the
        # household reform charges100% of CB, rounded down to whole pounds.
        expected = math.floor(round(child_benefit, 2)) if year == 2026 else 0
        assert money(simulation, "CB_HITC", year).sum() == pytest.approx(
            expected, abs=0.01
        )


def test_scp_activation_beyond_old_discovery_window(route):
    changes = {SCP: {"2035-04-06.2036-04-05": True}}
    for year in (2034, 2035, 2036):
        # Each independent household contains an explicitly dated under-one
        # child that year; no future DOB is assigned to an earlier year.
        simulation = construct(scp_family(year), changes, route)
        p = simulation.tax_benefit_system.parameters(year)
        weekly = (
            p.gov.contrib.scotland.scottish_child_payment.under_one
            if year == 2035
            else p.gov.social_security_scotland.scottish_child_payment.amount
        )
        equals(money(simulation, "scottish_child_payment", year), [0, 52 * weekly])


@pytest.mark.parametrize(
    "control", ("false", "age_one", "outside_scotland", "no_takeup")
)
def test_scp_off_age_location_and_takeup_controls(control):
    year = 2035
    changes = {SCP: {"2035-04-06.2036-04-05": control != "false"}}
    situation = scp_family(
        year,
        age=1 if control == "age_one" else 0,
        region="LONDON" if control == "outside_scotland" else "SCOTLAND",
        takes_up=control != "no_takeup",
    )
    simulation = construct(situation, changes)
    weekly = simulation.tax_benefit_system.parameters(
        year
    ).gov.social_security_scotland.scottish_child_payment.amount
    expected = 0 if control in ("outside_scotland", "no_takeup") else 52 * weekly
    equals(money(simulation, "scottish_child_payment", year), [0, expected])


def test_reported_only_switch_writes_only_active_dataset_years(route):
    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, route=route, dataset=reported_dataset()
    )
    for year in YEARS:
        # No children: the natural CB entitlement is0. The mode substitutes
        # only2026's666 base-year report, not its6660 later-year reports.
        equals(money(simulation, "child_benefit", year), [666 if year == 2026 else 0])
    recorded = {
        str(period)
        for variable, _, period in simulation._user_input_keys
        if variable == "child_benefit"
    }
    assert recorded == {"2026"}


def test_reported_only_period_role_and_country_mapping_is_preserved():
    changes = {REPORTED_ONLY: {FY2026: True}}
    simulation = construct(changes=changes, dataset=reported_dataset())
    # Current-year roles choose members1+3, but the amounts come from2025.
    equals(money(simulation, "esa_income", 2026), [600])
    equals(money(simulation, "claimant_or_partner_esa_income", 2026), [400])
    # The single4000 report moves to Scotland's CSP only in the active year.
    equals(money(simulation, "carers_allowance", 2026), [0, 0, 0])
    equals(money(simulation, "carer_support_payment", 2026), [4_000, 0, 0])
    baseline = construct(dataset=reported_dataset())
    for year in (2025, 2027):
        for variable in (
            "esa_income",
            "claimant_or_partner_esa_income",
            "carers_allowance",
            "carer_support_payment",
        ):
            equals(money(simulation, variable, year), money(baseline, variable, year))


def test_disjoint_true_false_true_intervals_restore_original_outputs():
    changes = {EXPAND: {"2025": True, "2026": False, "2027": True}}
    simulation = construct(couple(), changes)
    for year in YEARS:
        active = year != 2026
        equals(
            money(simulation, "marriage_allowance", year), [1_260 if active else 0, 0]
        )
        equals(money(simulation, "income_tax", year), [19_180 if active else 19_432, 0])


def test_reverse_query_order_baseline_instances_and_clones_are_isolated():
    simulation = construct(couple(), {EXPAND: {FY2026: True}})
    clone = simulation.clone()
    branch = simulation.get_branch("period_control", clone_system=True)
    for year in (2027, 2025, 2026):
        expected = [1_260 if year == 2026 else 0, 0]
        for item in (simulation, clone, branch):
            equals(money(item, "marriage_allowance", year), expected)
        equals(money(simulation.baseline, "marriage_allowance", year), [0, 0])
    fresh = construct(couple())
    equals(money(fresh, "marriage_allowance", 2026), [0, 0])
    # A branch's genuine user override stays branch-local.
    branch.set_input("employment_income", 2026, [60_000, 0])
    equals(money(simulation, "employment_income", 2026), [80_000, 0])
    equals(money(clone, "employment_income", 2026), [80_000, 0])


def test_independent_dated_switches_compose_without_losing_either():
    interval = "2027-04-06.2028-04-05"
    changes = {HOUSEHOLD_HICBC: {interval: True}, SCP: {interval: True}}
    for year in (2026, 2027, 2028):
        situation = couple(
            (45_000, 45_000), child=True, region="SCOTLAND", years=(year,)
        )
        situation["people"]["child1"].update(
            age={year: 0}, date_of_birth={year: year * 10_000 + 1006}
        )
        situation["benunits"]["benunit"]["universal_credit"] = {year: 5_000}
        simulation = construct(situation, changes)
        cb = float(money(simulation, "child_benefit", year).sum())
        expected_charge = math.floor(round(cb, 2)) if year == 2027 else 0
        assert money(simulation, "CB_HITC", year).sum() == pytest.approx(
            expected_charge, abs=0.01
        )
        p = simulation.tax_benefit_system.parameters(year)
        weekly = (
            p.gov.contrib.scotland.scottish_child_payment.under_one
            if year == 2027
            else p.gov.social_security_scotland.scottish_child_payment.amount
        )
        equals(money(simulation, "scottish_child_payment", year), [0, 0, 52 * weekly])


@pytest.mark.parametrize("kind", ("expanded_ma", "neutral"))
def test_direct_bypass_reform_interfaces_keep_their_existing_behavior(kind):
    reform = expanded_ma_reform if kind == "expanded_ma" else marriage_neutral_it_reform
    simulation = Simulation(situation=couple(), reform=reform)
    if kind == "expanded_ma":
        equals(money(simulation, "marriage_allowance", 2026), [1_260, 0])
        equals(money(simulation, "income_tax", 2026), [19_180, 0])
    else:
        equals(money(simulation, "net_income", 2026), [40_000, 40_000])
        equals(money(simulation, "income_tax", 2026), [5_486, 5_486])


# Additional public ownership/context controls for the period-scoped input
# overlay. The original twenty-four cases above remain unchanged.
def test_reported_mode_equal_value_genuine_replacement_survives_off_year():
    from policyengine_core.periods import period as period_

    for direct_holder, same_object in ((False, False), (True, True)):
        simulation = construct(
            changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
        )
        value = simulation.calculate("child_benefit", 2026)
        equals(value, [666])
        genuine = value if same_object else np.array([666], dtype=value.dtype)
        if direct_holder:
            simulation.get_holder("child_benefit").set_input(
                period_(2026),
                genuine,
                branch_name=simulation.branch_name,
            )
        else:
            simulation.set_input("child_benefit", 2026, genuine)
        Scenario(parameter_changes={REPORTED_ONLY: False}).apply(simulation)
        equals(money(simulation, "child_benefit", 2027), [0])
        equals(money(simulation, "child_benefit", 2026), [666])
        assert any(
            name == "child_benefit" and str(period) == "2026"
            for name, _, period in simulation._user_input_keys
        )
        simulation.set_input("child_benefit", 2026, np.array([0.0]))
        equals(money(simulation, "child_benefit", 2026), [0])
        assert any(
            name == "child_benefit" and str(period) == "2026"
            for name, _, period in simulation._user_input_keys
        )


def test_reported_mode_nested_requested_periods_restore_caller_state():
    from policyengine_uk.model_api import BenUnit, Reform, Variable, YEAR

    class active_period_probe(Variable):
        label = "Public active-period transition probe"
        entity = BenUnit
        definition_period = YEAR
        value_type = float

        def formula(benunit, period):
            simulation = benunit.simulation
            # A real active -> inactive -> active transition within the
            # inactive outer request. All people in this fixture are adults.
            active = simulation.calculate("child_benefit", 2026)
            inactive = simulation.calculate("child_benefit", 2027)
            return active + inactive + simulation.calculate("child_benefit", 2026)

    class inactive_period_probe(Variable):
        label = "Public inactive-period transition probe"
        entity = BenUnit
        definition_period = YEAR
        value_type = float

        def formula(benunit, period):
            return benunit.simulation.calculate("active_period_probe", 2026) + benunit(
                "child_benefit", period
            )

    class probes(Reform):
        def apply(self):
            self.add_variable(active_period_probe)
            self.add_variable(inactive_period_probe)

    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    simulation.apply_reform(probes)
    # 666 + 0 + 666 from declared reports, plus natural no-child CB0.
    for _ in range(2):
        equals(money(simulation, "inactive_period_probe", 2027), [1332])
        equals(money(simulation, "child_benefit", 2027), [0])
        equals(money(simulation, "child_benefit", 2026), [666])


def test_reported_mode_clone_exception_finally_keeps_genuine_inputs():
    from policyengine_uk.model_api import BenUnit, Reform, Variable, YEAR

    class failing_period_probe(Variable):
        label = "Public cross-year exception probe"
        entity = BenUnit
        definition_period = YEAR
        value_type = float

        def formula(benunit, period):
            simulation = benunit.simulation
            equals(money(simulation, "child_benefit", 2026), [666])
            equals(money(simulation, "child_benefit", 2027), [0])
            # This genuine replacement occurs WHILE the inactive outer
            # context is suspended, not merely before the failing query.
            simulation.set_input("child_benefit", 2026, [999])
            raise ValueError("reported-mode public cross-year probe")

    class probe(Reform):
        def apply(self):
            self.add_variable(failing_period_probe)

    parent = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    clone = parent.clone()
    clone.apply_reform(probe)
    with pytest.raises(ValueError, match="^reported-mode public cross-year probe$"):
        clone.calculate("failing_period_probe", 2027)
    equals(money(clone, "child_benefit", 2026), [999])
    equals(money(parent, "child_benefit", 2026), [666])
    for simulation in (parent, clone):
        equals(money(simulation, "child_benefit", 2027), [0])
    # An equal genuine write before cloning must also cease being model-owned.
    parent.set_input("child_benefit", 2026, [666])
    branch = parent.get_branch("genuine_reported_control", clone_system=True)
    Scenario(parameter_changes={REPORTED_ONLY: False}).apply(branch)
    equals(money(branch, "child_benefit", 2026), [666])
    equals(money(parent, "child_benefit", 2026), [666])


# DRAFT supplemental engineering regressions. These are not adopted or run.
@pytest.mark.parametrize(
    "history,expected",
    (
        ({"0000-01-01": False, "2026-01-01": True, "2027-01-01": None}, None),
        ({"0000-01-01": False, "2026-01-01": False}, False),
        ({"0000-01-01": False, "2026-01-01": True, "2027-01-01": False}, True),
    ),
    ids=("true_then_null_rejected", "all_false", "true_then_false_available"),
)
def test_structural_discovery_validates_complete_real_parameter_history(
    history, expected
):
    from policyengine_core.parameters import Parameter
    from policyengine_uk.reforms.reforms import finite_parameter_activation

    # Real Parameter parsing preserves the literal None and raw sentinel.
    # The literal oracle requires complete supported history, not just one
    # available interval. No Simulation/converter null-survival is assumed.
    leaf = Parameter("structural_history_probe", data=history)
    assert [(entry.instant_str, entry.value) for entry in leaf.values_list] == sorted(
        history.items(), reverse=True
    )
    if expected is None:
        assert leaf._get_at_instant("2027-01-01") is None
        with pytest.raises(
            ValueError, match="^Structural reform parameter has no value at 2027-01-01$"
        ):
            finite_parameter_activation([leaf], lambda values: values[0])
    else:
        assert finite_parameter_activation([leaf], lambda values: values[0]) is expected


@pytest.mark.parametrize(
    "completion,delete",
    (("return", True), ("exception", True), ("return", False), ("exception", False)),
    ids=("delete_return", "delete_exception", "control_return", "control_exception"),
)
def test_reported_mode_direct_holder_absent_delete_is_not_resurrected(
    completion, delete
):
    from policyengine_core.periods import period as period_
    from policyengine_uk.model_api import BenUnit, Reform, Variable, YEAR

    class absent_slot_delete_probe(Variable):
        label = "Public absent-slot deletion probe"
        entity = BenUnit
        definition_period = YEAR
        value_type = float

        def formula(benunit, period):
            simulation = benunit.simulation
            equals(money(simulation, "child_benefit", 2027), [0])
            holder = simulation.get_holder("child_benefit")
            target = period_(2026)
            branch = simulation.branch_name
            # Prove this exact physical slot contains no genuine input before
            # arranging the original no-op-delete premise. Missing slots need
            # no derived mark; every present memory/disk slot must be derived.
            assert ("child_benefit", branch, target) not in simulation._user_input_keys
            assert holder._stores_user_input(target, branch) is False
            for storage in (holder._memory_storage, holder._disk_storage):
                if storage is not None:
                    present = storage.has(target, branch)
                    assert type(present) is bool
                    if present:
                        assert storage.is_derived(target, branch) is True
            simulation.drop_computed_arrays()
            # This is the actual physical absence that tuple-only tracking
            # misses: no input record and no array in either physical tier.
            assert not holder._memory_storage.has(target, branch)
            assert holder._disk_storage is None or not holder._disk_storage.has(
                target, branch
            )
            assert ("child_benefit", branch, target) not in simulation._user_input_keys
            if delete:
                holder.delete_arrays(target, branch_name=branch)
            if completion == "exception":
                raise ValueError("reported-mode absent-slot deletion probe")
            return np.zeros(benunit.count)

    class probe(Reform):
        def apply(self):
            self.add_variable(absent_slot_delete_probe)

    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    simulation.apply_reform(probe)
    if completion == "exception":
        with pytest.raises(
            ValueError, match="^reported-mode absent-slot deletion probe$"
        ):
            simulation.calculate("absent_slot_delete_probe", 2027)
    else:
        equals(money(simulation, "absent_slot_delete_probe", 2027), [0])
    equals(money(simulation, "child_benefit", 2026), [0 if delete else 666])
    equals(money(simulation, "child_benefit", 2027), [0])
    key = ("child_benefit", simulation.branch_name, period_(2026))
    assert (key in simulation._user_input_keys) is (not delete)
    # Retire only the deleted slot; the unrelated declared report remains.
    equals(money(simulation, "esa_income", 2026), [600])


@pytest.mark.parametrize(
    "completion,action",
    (
        ("return", "delete"),
        ("exception", "delete"),
        ("return", "none"),
        ("exception", "none"),
        ("return", "genuine"),
        ("exception", "genuine"),
    ),
    ids=(
        "delete_return",
        "delete_exception",
        "control_return",
        "control_exception",
        "genuine_return",
        "genuine_exception",
    ),
)
def test_reported_mode_inactive_clone_delete_before_first_calculate(completion, action):
    from policyengine_core.periods import period as period_
    from policyengine_uk.model_api import BenUnit, Reform, Variable, YEAR

    created = []

    class inactive_clone_escape_probe(Variable):
        label = "Public inactive clone escape probe"
        entity = BenUnit
        definition_period = YEAR
        value_type = float

        def formula(benunit, period):
            parent = benunit.simulation
            equals(money(parent, "child_benefit", 2027), [0])
            target = period_(2026)
            physical_branch = parent.branch_name
            parent_holder = parent.get_holder("child_benefit")
            # Prove this exact physical slot contains no genuine input before
            # arranging the original no-op-delete premise. Missing slots need
            # no derived mark; every present memory/disk slot must be derived.
            assert (
                "child_benefit",
                physical_branch,
                target,
            ) not in parent._user_input_keys
            assert parent_holder._stores_user_input(target, physical_branch) is False
            for storage in (parent_holder._memory_storage, parent_holder._disk_storage):
                if storage is not None:
                    present = storage.has(target, physical_branch)
                    assert type(present) is bool
                    if present:
                        assert storage.is_derived(target, physical_branch) is True
            parent.drop_computed_arrays()
            assert not parent_holder._memory_storage.has(target, physical_branch)
            assert (
                parent_holder._disk_storage is None
                or not parent_holder._disk_storage.has(target, physical_branch)
            )
            clone = parent.clone()
            created.append((clone, physical_branch))
            # No clone.calculate call precedes this direct physical operation;
            # the clone has no own Core calculation frame here.
            holder = clone.get_holder("child_benefit")
            if action == "delete":
                holder.delete_arrays(target, branch_name=physical_branch)
            elif action == "genuine":
                holder.set_input(target, np.array([999.0]), branch_name=physical_branch)
            if completion == "exception":
                raise ValueError("reported-mode inactive clone escape probe")
            return np.zeros(benunit.count)

    class probe(Reform):
        def apply(self):
            self.add_variable(inactive_clone_escape_probe)

    parent = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    parent.apply_reform(probe)
    if completion == "exception":
        with pytest.raises(
            ValueError, match="^reported-mode inactive clone escape probe$"
        ):
            parent.calculate("inactive_clone_escape_probe", 2027)
    else:
        equals(money(parent, "inactive_clone_escape_probe", 2027), [0])
    assert created
    clone, physical_branch = created[-1]
    expected = {"delete": 0, "none": 666, "genuine": 999}[action]
    equals(money(clone, "child_benefit", 2026), [expected])
    key = ("child_benefit", physical_branch, period_(2026))
    assert (key in clone._user_input_keys) is (action != "delete")
    equals(money(clone, "esa_income", 2026), [600])
    equals(money(parent, "child_benefit", 2026), [666])
    for item in (clone, parent):
        equals(money(item, "child_benefit", 2027), [0])


@pytest.mark.parametrize("target", ("self", "clone", "branch"))
@pytest.mark.parametrize("replay", ("variable", "noop", "failure_before_replay"))
def test_reported_owned_inputs_survive_public_reform_replay(target, replay):
    from policyengine_uk.model_api import BenUnit, Reform, Variable, YEAR

    class public_replay_probe(Variable):
        label = "Public reported-input replay probe"
        entity = BenUnit
        definition_period = YEAR
        value_type = float

        def formula(benunit, period):
            return np.zeros(benunit.count)

    class public_replay(Reform):
        def apply(self):
            if replay == "failure_before_replay":
                raise ValueError("public reform failed before cache replay")
            if replay == "variable":
                self.add_variable(public_replay_probe)

    parent = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    simulation = (
        parent
        if target == "self"
        else parent.clone()
        if target == "clone"
        else parent.get_branch("reported_public_replay", clone_system=True)
    )
    equals(money(simulation, "child_benefit", 2026), [666])
    if replay == "failure_before_replay":
        with pytest.raises(
            ValueError, match="^public reform failed before cache replay$"
        ):
            simulation.apply_reform(public_replay)
    else:
        simulation.apply_reform(public_replay)
    equals(money(simulation, "child_benefit", 2027), [0])
    equals(money(simulation, "child_benefit", 2026), [666])
    equals(money(simulation, "esa_income", 2026), [600])
    equals(money(parent, "child_benefit", 2026), [666])
    if replay == "variable":
        equals(money(simulation, "public_replay_probe", 2027), [0])


@pytest.mark.parametrize("mutation", ("equal", "same_array", "new", "delete"))
def test_public_reform_replay_preserves_genuine_holder_write_or_delete(mutation):
    from policyengine_core.periods import period as period_
    from policyengine_uk.model_api import Reform

    parent = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    simulation = parent.clone()
    holder = simulation.get_holder("child_benefit")
    target = period_(2026)
    if mutation == "delete":
        expected = 0
    else:
        value = (
            holder.get_array(target, simulation.branch_name)
            if mutation == "same_array"
            else np.array([999 if mutation == "new" else 666.0])
        )
        expected = 999 if mutation == "new" else 666

    class no_policy_change(Reform):
        def apply(self):
            if mutation == "delete":
                holder.delete_arrays(target, branch_name=simulation.branch_name)
            else:
                holder.set_input(target, value, branch_name=simulation.branch_name)

    simulation.apply_reform(no_policy_change)
    equals(money(simulation, "child_benefit", 2026), [expected])
    equals(money(simulation, "child_benefit", 2027), [0])
    equals(money(simulation, "esa_income", 2026), [600])
    equals(money(parent, "child_benefit", 2026), [666])


def _traceback_tail(traceback):
    while traceback.tb_next is not None:
        traceback = traceback.tb_next
    return traceback


@pytest.mark.parametrize(
    "failure_stages",
    (
        ("core", "recording", "forget", "prune"),
        ("recording", "forget", "prune"),
        ("forget", "prune"),
        ("prune",),
        ("core",),
        (),
    ),
    ids=(
        "all_fail",
        "exit_first",
        "forget_first",
        "prune_only",
        "core_only",
        "success",
    ),
)
def test_input_cleanup_preserves_first_failure_and_attempts_remaining_steps(
    monkeypatch, failure_stages
):
    """A failed input operation still accounts for its store and all cleanup.

    Mock the Core store boundary rather than build a dataset: this tests the
    composition of UK cleanup, not the storage implementation or policy math.
    """
    from contextlib import contextmanager

    import policyengine_uk.simulation as uk_simulation

    simulation = object.__new__(Simulation)
    simulation.input_variables = []
    simulation._external_input_change_pending = False
    calls, stored, stored_values, originals = [], set(), {}, {}
    errors = {
        stage: (
            KeyboardInterrupt("synthetic Core input failure")
            if stage == "core"
            else ValueError(f"synthetic {stage} failure")
        )
        for stage in failure_stages
    }
    for index, error in enumerate(errors.values()):
        error.__cause__ = RuntimeError("original explicit cause")
        error.__context__ = LookupError("original implicit context")
        error.__suppress_context__ = bool(index % 2)

    def fail_if_requested(stage):
        if stage in errors:
            try:
                raise errors[stage]
            except BaseException as error:
                originals[stage] = (
                    error.__traceback__,
                    error.__cause__,
                    error.__context__,
                    error.__suppress_context__,
                )
                raise

    @contextmanager
    def record_stores():
        calls.append("recording_enter")
        try:
            yield stored
        finally:
            calls.append("recording_exit")
            fail_if_requested("recording")

    def core_store(owner, name, period, value):
        calls.append("core")
        stored_values[(name, period)] = value
        stored.add((name, "default", period))
        fail_if_requested("core")

    def forget(owner, name, records):
        calls.append("forget")
        fail_if_requested("forget")

    def prune():
        calls.append("prune")
        # Even failed Core/context/forget cleanup must retain the pending
        # invalidation for a store that completed before the error.
        assert simulation._external_input_change_pending is True
        fail_if_requested("prune")

    monkeypatch.setattr(simulation, "_record_stored_inputs", record_stores)
    monkeypatch.setattr(simulation, "_prune_reported_benefit_inputs", prune)
    monkeypatch.setattr(uk_simulation.CoreSimulation, "set_input", core_store)
    monkeypatch.setattr(uk_simulation, "model_value_input_records", lambda *args: {})
    monkeypatch.setattr(uk_simulation, "forget_replaced_model_values", forget)
    monkeypatch.setattr(
        uk_simulation, "hold_identifiers_in", lambda *args: calls.append("identifiers")
    )
    value = object()
    if failure_stages:
        with pytest.raises(BaseException) as caught:
            simulation.set_input("capital_gains", 2026, value)
        primary = failure_stages[0]
        error = errors[primary]
        traceback, cause, context, suppression = originals[primary]
        assert caught.value is error
        assert _traceback_tail(error.__traceback__) is _traceback_tail(traceback)
        assert error.__cause__ is cause
        assert error.__context__ is context
        assert error.__suppress_context__ is suppression
        secondary = error._policyengine_input_cleanup_failures
        assert type(secondary) is tuple
        assert [record[0] for record in secondary] == [
            errors[stage] for stage in failure_stages[1:]
        ]
        for stage, (failure, original_tb, cause, context, suppression) in zip(
            failure_stages[1:], secondary, strict=True
        ):
            expected_tb, expected_cause, expected_context, expected_suppression = (
                originals[stage]
            )
            assert failure is errors[stage]
            assert _traceback_tail(original_tb) is _traceback_tail(expected_tb)
            assert cause is expected_cause
            assert context is expected_context
            assert suppression is expected_suppression
    else:
        simulation.set_input("capital_gains", 2026, value)
    expected_calls = ["recording_enter", "core", "recording_exit", "forget", "prune"]
    if not failure_stages:
        expected_calls += ["identifiers"]
    assert calls == expected_calls
    assert stored_values[("capital_gains", 2026)] is value
    assert simulation._external_input_change_pending is True


def test_reported_observer_refusal_precedes_pending_cache_invalidation(monkeypatch):
    import policyengine_uk.simulation as uk_simulation

    simulation = object.__new__(Simulation)
    simulation._reported_benefit_observer_error = "synthetic prior observer refusal"
    simulation._external_input_change_pending = True
    simulation._cgt_calculation_depth = 0
    invalidated = []
    monkeypatch.setattr(
        uk_simulation, "drop_calculated_values", lambda owner: invalidated.append(owner)
    )
    with pytest.raises(RuntimeError, match="synthetic prior observer refusal"):
        simulation.calculate("child_benefit", 2026)
    assert invalidated == []
    assert simulation._external_input_change_pending is True


@pytest.mark.parametrize("reported_overlay", (False, True), ids=("plain", "reported"))
@pytest.mark.parametrize("fails", (False, True), ids=("return", "exception"))
def test_bsp_projection_routing_remains_inside_reported_observer(
    monkeypatch, reported_overlay, fails
):
    """The split BSP route and reported-input attempt observer both survive."""
    from types import SimpleNamespace

    from policyengine_core.periods import period as period_
    from policyengine_core.simulations.simulation import _calculation_frames

    simulation = object.__new__(Simulation)
    simulation.branch_name = "default"
    simulation.built_from_dataset = True
    simulation._reported_benefit_inputs = (
        {"present": object()} if reported_overlay else {}
    )
    simulation._reported_benefit_observers = []
    source, target = period_(2025), period_(2027)
    holder = SimpleNamespace(get_input_periods=lambda branch: [source])
    variable = SimpleNamespace(
        formulas={},
        is_neutralized=False,
        uprating="gov.economic_assumptions.indices.obr.consumer_price_index",
    )
    simulation.tax_benefit_system = SimpleNamespace(get_variable=lambda name: variable)
    monkeypatch.setattr(simulation, "get_holder", lambda name: holder)
    calls, observed = [], []
    result, error = object(), ValueError("synthetic BSP source failure")

    def calculate_source(name, period):
        calls.append((name, period))
        observed.append(bool(simulation._reported_benefit_observers))
        if name == "bsp_reported" and fails:
            raise error
        return result

    monkeypatch.setattr(simulation, "calculate", calculate_source)
    frame = SimpleNamespace(simulation=simulation, changes=[])
    token = _calculation_frames.set((frame,))
    try:
        if fails:
            with pytest.raises(
                ValueError, match="synthetic BSP source failure"
            ) as caught:
                simulation._calculate("bsp_reported", target)
            assert caught.value is error
        else:
            assert simulation._calculate("bsp_reported", target) is result
        # The two dependency names form a set; their evaluation order is not
        # part of the BSP contract. Both precede the retained source amount.
        assert len(calls) == 3
        assert set(calls[:2]) == {
            ("widowed_parents_allowance_reported", source),
            ("war_widows_pension_reported", source),
        }
        assert calls[-1] == ("bsp_reported", source)
        assert observed == [reported_overlay] * 3
        assert simulation._reported_benefit_observers == []
    finally:
        _calculation_frames.reset(token)


def test_clone_copies_isa_contract_before_synchronizing_reported_inputs(monkeypatch):
    """Reported-input synchronization sees the clone's declared dataset metadata."""
    import policyengine_uk.simulation as uk_simulation
    from policyengine_uk.data.savings_income_projection import (
        OBR_SAVINGS_INCOME_2022_2025,
    )

    parent = object.__new__(Simulation)
    parent._reported_benefit_inputs = {}
    parent._savings_income_projection = OBR_SAVINGS_INCOME_2022_2025
    parent._isa_income_contracts = {
        2025: {"version": 1, "representation": "additive", "projection": "legacy_gross"}
    }
    original = copy.deepcopy(parent._isa_income_contracts)
    calls = []
    monkeypatch.setattr(
        parent, "_prune_reported_benefit_inputs", lambda: calls.append("prune")
    )

    def core_clone(owner, *args, **kwargs):
        calls.append("core_clone")
        clone = object.__new__(Simulation)
        clone.__dict__.update(owner.__dict__)
        # Require the UK clone boundary to copy its own metadata, rather than
        # rely on the generic Core clone carrying this subclass attribute.
        clone.__dict__.pop("_savings_income_projection")
        return clone

    def synchronize(clone, active):
        calls.append(("synchronize", active))
        assert clone._isa_income_contracts == original
        assert clone._isa_income_contracts is not parent._isa_income_contracts
        assert (
            clone._isa_income_contracts[2025] is not parent._isa_income_contracts[2025]
        )
        assert clone._savings_income_projection == OBR_SAVINGS_INCOME_2022_2025
        clone._isa_income_contracts[2025]["projection"] = "additive"

    monkeypatch.setattr(uk_simulation.CoreSimulation, "clone", core_clone)
    monkeypatch.setattr(uk_simulation, "copy_model_values", lambda *args: None)
    monkeypatch.setattr(Simulation, "_sync_reported_benefit_inputs", synchronize)
    clone = parent.clone()
    assert calls == ["prune", "core_clone", ("synchronize", True)]
    assert parent._isa_income_contracts == original
    assert clone._isa_income_contracts[2025]["projection"] == "additive"


@pytest.mark.parametrize("model_value", (False, True), ids=("supplied", "model"))
def test_population_rebuild_retires_reports_and_keeps_donor_input_provenance(
    model_value,
):
    """A new population drops the old reports and keeps its own values' origin."""
    from policyengine_core.periods import period as period_
    from policyengine_uk.utils.supplied_inputs import set_model_value, supplied_input

    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    equals(money(simulation, "child_benefit", 2026), [666])
    assert simulation._reported_benefit_inputs
    simulation.set_input("adjusted_net_income", 2026, [1, 2, 3])

    donor = construct(dataset=reported_dataset())
    original = np.array([10_000.0, 20_000.0, 30_000.0])
    if model_value:
        set_model_value(donor, "adjusted_net_income", period_(2026), original)
    else:
        donor.set_input("adjusted_net_income", 2026, original)
    donor_population = donor.populations["person"]

    simulation.build_from_populations(donor.populations)

    assert simulation._reported_benefit_inputs == {}
    assert simulation._reported_benefit_requests == []
    assert simulation._reported_benefit_observers == []
    assert simulation._reported_benefit_observer_error is None
    assert donor.populations["person"] is donor_population
    assert donor_population.simulation is donor
    assert simulation.populations["person"] is not donor_population
    equals(money(simulation, "adjusted_net_income", 2026), original)
    supplied = supplied_input(
        simulation.populations["person"], "adjusted_net_income", period_(2026)
    )
    if model_value:
        assert supplied is None
    else:
        equals(supplied, original)
    # The replacement population has adults and no supplied Child Benefit.
    # The old population's reported award must not return in the active year.
    equals(money(simulation, "child_benefit", 2026), [0])

    simulation.set_input("adjusted_net_income", 2026, [40_000, 50_000, 60_000])
    equals(money(donor, "adjusted_net_income", 2026), original)
    equals(money(simulation, "adjusted_net_income", 2026), [40_000, 50_000, 60_000])
    donor.set_input("adjusted_net_income", 2026, [70_000, 80_000, 90_000])
    equals(money(simulation, "adjusted_net_income", 2026), [40_000, 50_000, 60_000])


def share_sensitive_couple():
    """The public SHARE_COUPLE amounts, explicitly supplied in each test year."""
    return {
        "people": {
            "recipient": {
                "age": annual(40),
                "employment_income": annual(40_000),
                "savings_interest_income": annual(9_000),
                "dividend_income": annual(1_570),
            },
            "partner": {"age": annual(40)},
        },
        "benunits": {
            "benunit": {
                "members": ["recipient", "partner"],
                "is_married": annual(True),
            }
        },
        "households": {"household": {"members": ["recipient", "partner"]}},
    }


@pytest.mark.parametrize(
    "construction_route, period_key",
    [
        pytest.param("dict", "2026", id="dict-year"),
        pytest.param("dict", "2026-01-01.2026-12-31", id="dict-calendar-interval"),
        pytest.param("scenario", "2026", id="scenario-year"),
        pytest.param(
            "scenario", "2026-01-01.2026-12-31", id="scenario-calendar-interval"
        ),
    ],
)
def test_expanded_ma_share_search_keeps_inactive_year_current_law(
    construction_route, period_key
):
    # This is the share-sensitive household in test_marriage_allowance_cps_switch.
    # Keep the fixture local so source-tree and installed-wheel runs use it alike.
    situation = share_sensitive_couple()
    baseline = construct(situation)
    simulation = construct(situation, {EXPAND: {period_key: True}}, construction_route)
    direct_expansion = Simulation(
        situation=copy.deepcopy(situation), reform=expanded_ma_reform
    )
    variables = (
        "income_tax",
        "marriage_allowance",
        "marriage_allowance_reduction_at_stake",
        "marriage_allowance_transferable_amount",
    )
    # Exercise the active control before the regression, then query both sides
    # again out of order. Cache state must not extend the expansion into 2025/27.
    for year in (2026, 2025, 2027, 2026, 2025, 2027):
        actual = {name: money(simulation, name, year) for name in variables}
        control = direct_expansion if year == 2026 else baseline
        expected = {name: money(control, name, year) for name in variables}
        for name in variables:
            equals(actual[name], expected[name])
            equals(
                money(simulation.baseline, name, year),
                money(baseline, name, year),
            )
        if year == 2025:
            # Current-law share: GBP7,500 before the GBP252 tax reduction.
            expected_recipient = (7_248, 1_260, 252, 1_260)
        elif year == 2026:
            # Preserve the active reform, including the 2026 dividend rates.
            expected_recipient = (7_124.025, 1_260, 0, 1_260)
        else:
            continue
        for name, value in zip(variables, expected_recipient):
            assert actual[name][0] == pytest.approx(value, abs=0.01)


def test_invalid_id_rebuild_preserves_live_reported_awards():
    """Refusing invalid IDs must leave the existing reports and people intact."""
    from policyengine_uk.data.entity_contract import UKDatasetContractError

    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    equals(money(simulation, "child_benefit", 2026), [666])
    equals(money(simulation, "child_benefit", 2027), [0])
    populations = simulation.populations.copy()
    ledger = simulation._reported_benefit_inputs
    entries = ledger.copy()
    assert entries
    supplied = simulation.to_input_dataframe().copy(deep=True)

    with pytest.raises(UKDatasetContractError, match="person_id in 2026 repeats"):
        simulation.build_from_ids(
            person_id=np.array([1, 1, 3]),
            person_benunit_id=np.array([1, 1, 1]),
            person_household_id=np.array([1, 1, 1]),
            benunit_id=np.array([1]),
            household_id=np.array([1]),
            year=2026,
        )

    assert all(
        simulation.populations[name] is value for name, value in populations.items()
    )
    assert simulation._reported_benefit_inputs is ledger
    assert ledger.keys() == entries.keys()
    assert all(ledger[key] is entry for key, entry in entries.items())
    pd.testing.assert_frame_equal(simulation.to_input_dataframe(), supplied)
    for year, award in ((2026, 666), (2027, 0), (2026, 666)):
        equals(money(simulation, "child_benefit", year), [award])
    equals(money(simulation, "esa_income", 2026), [600])
    pd.testing.assert_frame_equal(simulation.to_input_dataframe(), supplied)


def test_cgt_default_cleanup_preserves_live_reported_awards():
    """CGT default provenance ends without retiring an unrelated reported award."""
    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    equals(money(simulation, "child_benefit", 2026), [666])
    equals(money(simulation, "child_benefit", 2027), [0])
    populations = simulation.populations.copy()
    ledger = simulation._reported_benefit_inputs
    entries = ledger.copy()
    assert entries
    supplied = simulation.to_input_dataframe().copy(deep=True)
    variable = "capital_gains_before_response"

    def record():
        by_variable = simulation.capital_gains_projection_metadata["application"][
            "by_variable"
        ]
        return by_variable.get(variable, {}).get("2026")

    for discard in (
        lambda: simulation.delete_arrays(variable, 2026),
        simulation.drop_computed_arrays,
    ):
        equals(money(simulation, variable, 2026), [0, 0, 0])
        assert record() == {
            "status": "default",
            "method": "default",
            "source_period": None,
            "projection_fingerprint": None,
        }
        discard()
        assert record() is None
        assert all(
            simulation.populations[name] is value for name, value in populations.items()
        )
        assert simulation._reported_benefit_inputs is ledger
        assert ledger.keys() == entries.keys()
        assert all(ledger[key] is entry for key, entry in entries.items())
        for year, award in ((2026, 666), (2027, 0), (2026, 666)):
            equals(money(simulation, "child_benefit", year), [award])
        equals(money(simulation, "esa_income", 2026), [600])
        pd.testing.assert_frame_equal(simulation.to_input_dataframe(), supplied)


def test_expanded_ma_transferable_amount_keeps_off_year_statutory_rate(route):
    """Different statutory/CPS rates expose an unrouted transferable amount."""
    statutory = "gov.hmrc.income_tax.allowances.marriage_allowance.max"
    statutory_changes = {statutory: {"2025": 0.05, "2027": 0.05}}
    situation = couple((40_000, 0))
    unreformed = construct(situation)
    baseline = construct(situation, statutory_changes, route)
    simulation = construct(
        situation,
        {**statutory_changes, MA_RATE: {"2026": 0.2}},
        route,
    )
    for year in (2026, 2025, 2027, 2026, 2027, 2025):
        active = year == 2026
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year),
            [2_520 if active else 630] * 2,
        )
        if not active:
            for name in ("marriage_allowance", "income_tax"):
                equals(money(simulation, name, year), money(baseline, name, year))
        for name in ("marriage_allowance_transferable_amount", "income_tax"):
            equals(
                money(simulation.baseline, name, year),
                money(unreformed, name, year),
            )


@pytest.mark.parametrize("rate", (0.2, 1.0), ids=("double-rate", "full-rate"))
def test_expanded_ma_rate_only_keeps_high_earner_income_condition(route, rate):
    """Changing only the rate cannot enable the separate CPS full transfer."""
    situation = couple()
    baseline = construct(situation)
    simulation = construct(situation, {MA_RATE: {"2026": rate}}, route)
    for year in (2026, 2025, 2027, 2026):
        np.testing.assert_array_equal(
            simulation.calculate("meets_marriage_allowance_income_conditions", year),
            [False, True],
        )
        np.testing.assert_array_equal(
            simulation.calculate("cps_uses_full_personal_allowance_transfer", year),
            [False, False],
        )
        equals(money(simulation, "cps_full_marriage_allowance", year), [0, 0])
        equals(money(simulation, "marriage_allowance", year), [0, 0])
        equals(
            money(simulation, "income_tax", year), money(baseline, "income_tax", year)
        )


def test_period_aware_reform_rejects_an_unrouted_existing_replacement():
    system = CountryTaxBenefitSystem()
    original_variables = system.variables.copy()
    # Include every other existing variable updated by the actual CPS reform,
    # leaving out just the renamed output that caused the round-6 regression.
    routed_names = (
        "allowances",
        "marriage_allowance_tax_reduction",
        "meets_marriage_allowance_income_conditions",
        "marriage_allowance_reduction_at_stake",
        "income_tax_pre_charges",
        "income_tax_charges",
        "pension_contributions",
    )
    with pytest.raises(ValueError, match="marriage_allowance_transferable_amount"):
        apply_period_aware_reform(
            system,
            create_expanded_ma_reform(_parameter_driven=True),
            routed_names,
            lambda root, period: period.start.year == 2026,
        )
    assert system.variables.keys() == original_variables.keys()
    assert all(
        system.variables[name] is variable
        for name, variable in original_variables.items()
    )


def test_period_aware_reform_allows_a_new_helper_variable():
    class round6_helper(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Round 6 routing helper"
        default_value = 123.0

    class marriage_allowance_transferable_amount(Variable):
        def formula(person, period):
            return person("round6_helper", period)

    class helper_reform(Reform):
        def apply(self):
            self.add_variable(round6_helper)
            self.update_variable(marriage_allowance_transferable_amount)

    class routed_reform(Reform):
        def apply(self):
            apply_period_aware_reform(
                self,
                helper_reform,
                ("marriage_allowance_transferable_amount",),
                lambda root, period: period.start.year == 2026,
            )

    situation = couple((40_000, 0))
    baseline = construct(situation)
    simulation = Simulation(situation=situation, reform=routed_reform)
    assert "round6_helper" not in baseline.tax_benefit_system.variables
    for year in (2026, 2025, 2027, 2026):
        expected = (
            [123, 123]
            if year == 2026
            else money(baseline, "marriage_allowance_transferable_amount", year)
        )
        equals(money(simulation, "round6_helper", year), [123, 123])
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year), expected
        )


@pytest.mark.parametrize(
    "supplied_allowance", (None, 10_000), ids=("computed-pa", "supplied-pa")
)
def test_simultaneous_cps_reforms_keep_their_own_periods(route, supplied_allowance):
    years = (2025, 2026, 2027, 2028)
    situation = couple((20_000, 0), years=years)
    if supplied_allowance is not None:
        for person in situation["people"].values():
            person["personal_allowance"] = annual(supplied_allowance, years)
    baseline = construct(situation)
    simulation = construct(
        situation,
        {
            MA_RATE: {"2026": 0.2},
            NEUTRAL: {"2026-01-01.2027-12-31": True},
        },
        route,
    )
    for year in (2026, 2028, 2025, 2027, 2026, 2028):
        expanded = year == 2026
        neutral = year in (2026, 2027)
        np.testing.assert_array_equal(
            simulation.calculate("meets_expanded_ma_conditions", year), [expanded] * 2
        )
        np.testing.assert_array_equal(
            simulation.calculate("meets_ma_neutral_tax_conditions", year), [neutral] * 2
        )
        np.testing.assert_array_equal(
            simulation.calculate("cps_elects_to_split_income", year), [neutral] * 2
        )
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year),
            [2_520 if expanded else 1_260] * 2,
        )
        if neutral:
            equals(money(simulation, "net_income", year), [10_000, 10_000])
            equals(money(simulation, "income_tax", year), [0, 0])
        else:
            assert money(baseline, "income_tax", year).sum() > 0
            for name in (
                "net_income",
                "adjusted_net_income",
                "allowances",
                "income_tax",
            ):
                equals(money(simulation, name, year), money(baseline, name, year))
        if supplied_allowance is not None:
            equals(
                money(simulation, "personal_allowance", year), [supplied_allowance] * 2
            )


@pytest.mark.parametrize("reported_mode", (False, True), ids=("no-ledger", "ledger"))
def test_public_reform_replay_clears_cgt_defaults_and_preserves_reports(reported_mode):
    class NoChange(Reform):
        def apply(self):
            pass

    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}} if reported_mode else None,
        dataset=reported_dataset(),
    )
    variable = "capital_gains_before_response"

    def record():
        application = simulation.capital_gains_projection_metadata["application"]
        return application["by_variable"].get(variable, {}).get("2026")

    assert bool(simulation._reported_benefit_inputs) is reported_mode
    supplied = simulation.to_input_dataframe().copy(deep=True)
    for _ in range(2):
        equals(money(simulation, variable, 2026), [0, 0, 0])
        assert record() == {
            "status": "default",
            "method": "default",
            "source_period": None,
            "projection_fingerprint": None,
        }
        simulation.apply_reform(NoChange)
        assert record() is None
        equals(money(simulation, "child_benefit", 2026), [666 if reported_mode else 0])
        equals(money(simulation, "child_benefit", 2027), [0])
        pd.testing.assert_frame_equal(simulation.to_input_dataframe(), supplied)


@pytest.mark.parametrize("reported_mode", (False, True), ids=("no-ledger", "ledger"))
def test_public_reform_replay_preserves_dataset_pension_split(reported_mode):
    from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning

    class NoChange(Reform):
        def apply(self):
            pass

    dataset = reported_dataset()
    for year in dataset.years:
        dataset[year].person = dataset[year].person.assign(
            age=[70.0, 39.0, 30.0],
            state_pension_type=["NEW", "NONE", "NONE"],
            state_pension_split_type=["NEW", "NONE", "NONE"],
            state_pension_reported=[5_200.0, 0.0, 0.0],
            state_pension_flat_share=[0.0, 0.0, 0.0],
            state_pension_addon_weekly_base=[100.0, 0.0, 0.0],
        )
    changes = {REPORTED_ONLY: {FY2026: True}} if reported_mode else None
    simulation = construct(changes=changes, dataset=dataset)
    fresh = construct(changes=changes, dataset=copy.deepcopy(dataset))
    variables = (
        "basic_state_pension",
        "new_state_pension",
        "additional_state_pension",
        "state_pension",
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", StatePensionSplitIgnoredWarning)
        expected = {
            (name, year): money(fresh, name, year).copy()
            for year in (2025, 2027)
            for name in variables
        }
        # A non-cap split is observable even in the data year: all GBP100
        # weekly is additional pension, rather than the ordinary flat part.
        equals(expected["new_state_pension", 2025], [0, 0, 0])
        equals(expected["additional_state_pension", 2025], [5_200, 0, 0])
        for (name, year), value in expected.items():
            equals(money(simulation, name, year), value)
        assert bool(simulation._reported_benefit_inputs) is reported_mode
        supplied = simulation.to_input_dataframe().copy(deep=True)

        for _ in range(2):
            simulation.apply_reform(NoChange)
            for year in (2027, 2025):
                for name in variables:
                    equals(money(simulation, name, year), expected[name, year])
            equals(
                money(simulation, "child_benefit", 2026),
                [666 if reported_mode else 0],
            )
            equals(money(simulation, "child_benefit", 2027), [0])
            pd.testing.assert_frame_equal(simulation.to_input_dataframe(), supplied)

    assert not [
        warning
        for warning in caught
        if issubclass(warning.category, StatePensionSplitIgnoredWarning)
    ]


def test_simultaneous_cps_reforms_with_reported_benefit_ledger():
    dataset = reported_dataset()
    for year in dataset.years:
        dataset[year].person = dataset[year].person.assign(
            age=[40.0, 39.0, 4.0],
            employment_income=[60_000.0, 0.0, 0.0],
            marital_status=["MARRIED", "MARRIED", "SINGLE"],
            is_claimant_or_partner=[True, True, False],
            would_claim_marriage_allowance=[True, True, False],
            esa_income_reported=[0.0, 0.0, 0.0],
            carers_allowance_reported=[0.0, 0.0, 0.0],
            care_hours=[0.0, 0.0, 0.0],
        )
        dataset[year].benunit = dataset[year].benunit.assign(is_married=True)
    reported_changes = {REPORTED_ONLY: {FY2026: True}}
    simulation = construct(
        changes={**reported_changes, EXPAND: {"2026": True}, NEUTRAL: {"2026": True}},
        dataset=copy.deepcopy(dataset),
    )
    reported_only = construct(changes=reported_changes, dataset=copy.deepcopy(dataset))
    direct_both = Simulation(
        dataset=copy.deepcopy(dataset),
        reform=(
            Reform.from_dict(reported_changes),
            expanded_ma_reform,
            marriage_neutral_it_reform,
        ),
    )
    direct_expanded = Simulation(
        dataset=copy.deepcopy(dataset),
        reform=(Reform.from_dict(reported_changes), expanded_ma_reform),
    )
    assert simulation._reported_benefit_inputs
    variables = ("marriage_allowance", "net_income", "income_tax")
    reported_award = dataset[2025].person["child_benefit_reported"].sum()
    for year in (2026, 2025, 2027, 2026):
        control = direct_both if year == 2026 else reported_only
        for name in variables:
            equals(money(simulation, name, year), money(control, name, year))
        if year == 2026:
            split_income = money(simulation, "net_income", year)
            assert split_income[0] == pytest.approx(split_income[1], abs=0.01)
            assert (
                money(simulation, "income_tax", year).sum()
                < money(direct_expanded, "income_tax", year).sum()
            )
            equals(money(simulation, "child_benefit", year), [reported_award])
        else:
            np.testing.assert_array_equal(
                simulation.calculate("meets_expanded_ma_conditions", year), [False] * 3
            )
            np.testing.assert_array_equal(
                simulation.calculate("meets_ma_neutral_tax_conditions", year),
                [False] * 3,
            )
            equals(
                money(simulation, "child_benefit", year),
                money(reported_only, "child_benefit", year),
            )
    assert simulation._reported_benefit_inputs


def _foreign_read_parent(wages=(101, 202, 303)):
    simulation = construct(
        changes={REPORTED_ONLY: {FY2026: True}}, dataset=reported_dataset()
    )
    simulation.set_input("employment_income", 2025, np.array(wages, dtype=float))
    return simulation


def _assert_foreign_read_parent(simulation, inputs, branches, wages=(101, 202, 303)):
    assert simulation.branches.keys() == branches.keys()
    assert all(simulation.branches[name] is branch for name, branch in branches.items())
    equals(money(simulation, "employment_income", 2025), wages)
    equals(money(simulation, "child_benefit", 2026), [666])
    pd.testing.assert_frame_equal(simulation.to_input_dataframe(), inputs)


@pytest.mark.parametrize(
    "mode, raises",
    (("string", False), ("capital", False), ("capital", True)),
    ids=("string-output", "known-capital-callback", "capital-callback-error"),
)
def test_private_pc_foreign_read_keeps_its_returned_array_current(
    monkeypatch, mode, raises
):
    from policyengine_core.periods import period as as_period
    from policyengine_uk.utils import part_2_tax
    from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
        person_variable_with_inputs,
    )

    replacement = np.array([11.0, 22.0, 33.0])
    failure = ValueError("controlled capital-tax callback failure")

    def controlled_tax_split(person, period):
        values = person("employment_income", period)
        equals(values, replacement)
        if raises:
            raise failure
        return {"capital_after_reductions": values}

    monkeypatch.setattr(part_2_tax, "legacy_means_test_tax_split", controlled_tax_split)

    class round6_pc_foreign_read(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Controlled foreign Pension Credit tax input read"

        def formula(person, period):
            inputs = {"employment_income": replacement}
            if mode == "string":
                return person_variable_with_inputs(
                    person.simulation, period, inputs, "employment_income"
                )
            # Keep the actual known callback's identity and delegation. Only
            # its expensive tax-split boundary is controlled by this fixture.
            return part_2_tax.calculated_tax(
                person, period, inputs, part_2_tax._capital_tax
            )

    class probe(Reform):
        def apply(self):
            self.add_variable(round6_pc_foreign_read)

    simulation = _foreign_read_parent()
    simulation.apply_reform(probe)
    inputs = simulation.to_input_dataframe().copy(deep=True)
    branches = simulation.branches.copy()
    try:
        # Keep the caller's view fixed until its result is inspected. Its
        # ordinary outer restoration would intentionally discard caches.
        with simulation._reported_benefit_context(as_period(2025)):
            if raises:
                with pytest.raises(ValueError) as caught:
                    simulation.calculate("round6_pc_foreign_read", 2025)
                assert caught.value is failure
            else:
                equals(money(simulation, "round6_pc_foreign_read", 2025), replacement)
                cached = simulation.get_array("round6_pc_foreign_read", 2025)
                assert cached is not None, (
                    "The foreign read invalidated its returned result"
                )
                equals(cached, replacement)
    finally:
        _assert_foreign_read_parent(simulation, inputs, branches)


@pytest.mark.parametrize("raises", (False, True), ids=("benefit", "benefit-error"))
def test_uc_non_dep_foreign_pension_credit_read_keeps_its_result_current(
    monkeypatch, raises
):
    from policyengine_core.periods import period as as_period

    simulation = _foreign_read_parent(wages=(0, 0, 0))
    simulation.set_input("benunit_is_liable_for_household_rent", 2025, [False])
    inputs = simulation.to_input_dataframe().copy(deep=True)
    branches = simulation.branches.copy()
    run_formula = type(simulation)._run_formula
    failure = ValueError("controlled private Pension Credit formula failure")
    checked = []

    def controlled_pension_credit(self, variable, population, period):
        if self.branch_name.startswith("uc_non_dep_pension_credit") and (
            variable.name == "pension_credit"
        ):
            # Exercise the actual UC helper and its declared zero housing
            # input; only the expensive benefit formula is replaced.
            equals(self.calculate("uc_housing_costs_element", period), [0])
            checked.append(self)
            if raises:
                raise failure
            return np.array([5.0])
        return run_formula(self, variable, population, period)

    monkeypatch.setattr(type(simulation), "_run_formula", controlled_pension_credit)
    try:
        with simulation._reported_benefit_context(as_period(2025)):
            if raises:
                with pytest.raises(ValueError) as caught:
                    simulation.calculate("uc_non_dep_receives_pension_credit", 2025)
                assert caught.value is failure
            else:
                np.testing.assert_array_equal(
                    simulation.calculate("uc_non_dep_receives_pension_credit", 2025),
                    [True],
                )
                cached = simulation.get_array(
                    "uc_non_dep_receives_pension_credit", 2025
                )
                assert cached is not None, (
                    "The foreign benefit read left no current result"
                )
                np.testing.assert_array_equal(cached, [True])
        assert checked
    finally:
        _assert_foreign_read_parent(simulation, inputs, branches, wages=(0, 0, 0))


@pytest.mark.parametrize("shape", ("array", "model", "people", "nested", "error"))
def test_default_pc_callback_restores_escaped_objects_and_genuine_inputs(shape):
    from policyengine_core.periods import period as as_period
    from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
        person_variable_with_inputs,
    )

    simulation = _foreign_read_parent()
    inputs = simulation.to_input_dataframe().copy(deep=True)
    branches = simulation.branches.copy()
    replacement = np.array([17.0, 18.0, 19.0])
    seen = []
    failure = ValueError("controlled default callback failure")

    def callback(people, period):
        seen.append(people)
        values = people("employment_income", period)
        equals(values, replacement)
        if shape == "error":
            raise failure
        if shape == "model":
            return people.simulation
        if shape == "people":
            return people
        if shape == "nested":
            return {"models": [people.simulation, {"people": people}]}
        return values

    try:
        if shape == "error":
            with pytest.raises(ValueError) as caught:
                person_variable_with_inputs(
                    simulation,
                    as_period(2025),
                    {"employment_income": replacement},
                    callback,
                )
            assert caught.value is failure
        else:
            result = person_variable_with_inputs(
                simulation,
                as_period(2025),
                {"employment_income": replacement},
                callback,
            )
            if shape == "model":
                assert result is seen[0].simulation
            elif shape == "people":
                assert result is seen[0]
            elif shape == "nested":
                assert result["models"][0] is seen[0].simulation
                assert result["models"][1]["people"] is seen[0]
            else:
                equals(result, replacement)
        assert len(seen) == 1
        escaped = seen[0].simulation
        # Arbitrary callbacks retain the default restore contract, even if a
        # model or population escapes inside a container or through an error.
        assert escaped._reported_benefit_inputs_enabled is True
        equals(escaped.get_array("child_benefit", 2026), [666])
        equals(money(escaped, "child_benefit", 2026), [666])
        equals(money(escaped, "employment_income", 2025), replacement)
        equals(escaped.get_array("child_benefit", 2026), [666])
    finally:
        _assert_foreign_read_parent(simulation, inputs, branches)


def _whole_penny_error_situation():
    years = (2025, 2026, 2027, 2028)
    situation = couple((0, 0), years=years)
    for person in situation["people"].values():
        person["employment_income"] = annual(12.34, years)
        person["private_pension_income"] = annual(56.78, years)
        person["other_deductions"] = annual(0.12, years)
    return situation


@pytest.mark.parametrize("activation", ("dated", "parameter"))
def test_routed_compositions_keep_whole_penny_error_bounds(activation):
    from policyengine_core.parameters import ParameterNode
    from policyengine_core.periods import period as as_period

    from policyengine_uk.utils.income_tax_allocation import _held_error

    class round6_composed_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Controlled original whole-penny composition"
        adds = ["employment_income"]
        subtracts = ["other_deductions"]

    original = round6_composed_amount

    class replacement(Reform):
        def apply(self):
            class round6_composed_amount(Variable):
                adds = "round6_error_bounds.parts"
                subtracts = ["other_deductions"]

            self.update_variable(round6_composed_amount)

    def active(root, period):
        if activation == "parameter":
            return root(period).round6_error_bounds.active
        return period.start.year in (2026, 2028)

    class setup(Reform):
        def apply(self):
            self.parameters.add_child(
                "round6_error_bounds",
                ParameterNode(
                    "round6_error_bounds",
                    data={
                        "active": {
                            "values": {
                                "2025-01-01": False,
                                "2026-01-01": True,
                                "2027-01-01": False,
                                "2028-01-01": True,
                            }
                        },
                        "parts": {
                            "values": {
                                "2025-01-01": ["private_pension_income"],
                                "2027-01-01": [
                                    "employment_income",
                                    "private_pension_income",
                                ],
                            }
                        },
                    },
                ),
            )
            self.add_variable(original)
            apply_period_aware_reform(
                self, replacement, ("round6_composed_amount",), active
            )

    simulation = Simulation(situation=_whole_penny_error_situation(), reform=setup)
    person = simulation.populations["person"]
    expected = {2025: 12.22, 2026: 56.66, 2027: 12.22, 2028: 69.0}
    for year in (2026, 2025, 2028, 2027, 2026):
        period = as_period(year)
        actual = money(simulation, "round6_composed_amount", year)
        np.testing.assert_allclose(actual, expected[year], atol=0.00001, rtol=0)
        income_tax = simulation.tax_benefit_system.parameters(
            period
        ).gov.hmrc.income_tax
        bound = _held_error(person, period, income_tax, "round6_composed_amount", {})
        assert np.isfinite(bound).all()
        # These are declared whole-penny inputs. Their float32 entry/sum
        # errors must be bounded below half a penny in either selected sum.
        assert (bound < 0.005).all()
        assert (np.abs(actual - expected[year]) <= bound + 1e-12).all()


def test_routed_unknown_dated_formulas_keep_conservative_error_bounds():
    from policyengine_core.parameters import ParameterNode
    from policyengine_core.periods import period as as_period

    from policyengine_uk.utils.income_tax_allocation import _held_error

    class round6_formula_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Controlled original amount before dated formulas"
        adds = ["employment_income"]

    original = round6_formula_amount

    class replacement(Reform):
        def apply(self):
            class round6_formula_amount(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Controlled unknown dated formula amount"

                def formula_2026(person, period):
                    return np.full(person.count, 7.0)

                def formula_2027(person, period):
                    return np.zeros(person.count)

                def formula_2028(person, period, parameters):
                    return np.full(
                        person.count, parameters(period).round6_error_bounds.amount
                    )

            # A pure formula replacement must not inherit the original sum.
            self.replace_variable(round6_formula_amount)

    class setup(Reform):
        def apply(self):
            self.parameters.add_child(
                "round6_error_bounds",
                ParameterNode(
                    "round6_error_bounds",
                    data={"amount": {"values": {"2025-01-01": 9.0}}},
                ),
            )
            self.add_variable(original)
            apply_period_aware_reform(
                self,
                replacement,
                ("round6_formula_amount",),
                lambda root, period: period.start.year >= 2026,
            )

    simulation = Simulation(situation=_whole_penny_error_situation(), reform=setup)
    person = simulation.populations["person"]
    for year, amount in ((2028, 9.0), (2027, 0.0), (2026, 7.0), (2025, 12.34)):
        equals(money(simulation, "round6_formula_amount", year), [amount] * 2)
        if year == 2025:
            continue
        period = as_period(year)
        income_tax = simulation.tax_benefit_system.parameters(
            period
        ).gov.hmrc.income_tax
        bound = _held_error(person, period, income_tax, "round6_formula_amount", {})
        if amount:
            assert np.isposinf(bound).all()
        else:
            np.testing.assert_array_equal(bound, [0.0, 0.0])

    # Genuine supplied inputs still take precedence over a positive formula.
    simulation.set_input("round6_formula_amount", 2026, [7.89, 7.89])
    actual = money(simulation, "round6_formula_amount", 2026)
    period = as_period(2026)
    income_tax = simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax
    bound = _held_error(person, period, income_tax, "round6_formula_amount", {})
    assert np.isfinite(bound).all() and (bound < 0.005).all()
    assert (np.abs(actual - 7.89) <= bound + 1e-12).all()


@pytest.mark.parametrize("raises", (False, True), ids=("entitlement", "error"))
def test_capital_entitlement_foreign_read_keeps_returned_array_current(
    monkeypatch, raises
):
    from policyengine_core.periods import period as as_period

    from policyengine_uk.entities import BenUnit
    from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_assessable_capital import (
        entitlement_at_capital,
    )

    candidate = np.array([1_234.56], dtype=np.float32)
    failure = ValueError("controlled capital-entitlement formula failure")

    class round6_capital_entitlement_read(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR
        label = "Controlled foreign capital-entitlement read"

        def formula(benunit, period):
            return entitlement_at_capital(benunit, period, candidate)

    class probe(Reform):
        def apply(self):
            self.add_variable(round6_capital_entitlement_read)

    simulation = _foreign_read_parent(wages=(0, 0, 0))
    simulation.apply_reform(probe)
    genuine_capital = {2025: 4_321.25, 2026: 8_765.50}
    for year, amount in genuine_capital.items():
        simulation.set_input("pension_credit_assessable_capital", year, [amount])
        # Declared eligibility keeps this synthetic control at the expensive
        # formula boundary; the separate pension-age control uses real rules.
        simulation.set_input("is_pension_credit_eligible", year, [True])
    inputs = simulation.to_input_dataframe().copy(deep=True)
    branches = simulation.branches.copy()
    run_formula = type(simulation)._run_formula
    checked = []

    def controlled_entitlement(self, variable, population, period):
        if self.branch_name.startswith("pension_credit_capital_rounding") and (
            variable.name == "pension_credit_entitlement"
        ):
            actual = population("pension_credit_assessable_capital", period)
            np.testing.assert_array_equal(actual, candidate)
            checked.append(period.start.year)
            if raises:
                raise failure
            # A controlled formula result tied to the real branch input,
            # rather than a statutory entitlement expectation.
            return actual
        return run_formula(self, variable, population, period)

    monkeypatch.setattr(type(simulation), "_run_formula", controlled_entitlement)
    try:
        for year in (2026, 2025, 2026):
            period = as_period(year)
            with simulation._reported_benefit_context(period):
                if raises:
                    with pytest.raises(ValueError) as caught:
                        simulation.calculate("round6_capital_entitlement_read", year)
                    assert caught.value is failure
                else:
                    equals(
                        money(simulation, "round6_capital_entitlement_read", year),
                        candidate,
                    )
                    cached = simulation.get_array(
                        "round6_capital_entitlement_read", year
                    )
                    assert cached is not None, (
                        "The foreign capital comparison invalidated its returned result"
                    )
                    equals(cached, candidate)
            equals(simulation.get_array("child_benefit", 2026), [666])
            assert simulation.branches.keys() == branches.keys()
        assert {2025, 2026} <= set(checked)
    finally:
        for year, amount in genuine_capital.items():
            equals(
                simulation.get_array("pension_credit_assessable_capital", year),
                [amount],
            )
        _assert_foreign_read_parent(simulation, inputs, branches, wages=(0, 0, 0))


def test_pension_age_capital_penny_edge_uses_real_entitlement_comparison(monkeypatch):
    from policyengine_core.periods import period as as_period

    from policyengine_uk.tests.test_pension_credit_reported_capital_properties import (
        simulate,
    )

    # Reuse the upstream pension-age rounding household. These are household
    # inputs; the capital boundary and all reference awards use current rules.
    year = 2025
    people = {"p": {"age": 80, "state_pension": 10_900, "esa_contrib": 1_300}}
    units = [{"members": ["p"], "reported": -1}]
    simulation = simulate(people, units, {"owned_land": 0})
    period = as_period(year)
    policy = simulation.tax_benefit_system.parameters(
        period
    ).gov.dwp.pension_credit.income.capital
    land = round(policy.lower_threshold / (1 - policy.sale_expenses.rate), 2) + 0.01
    simulation.set_input("owned_land", year, [land])
    inputs = simulation.to_input_dataframe().copy(deep=True)
    branches = simulation.branches.copy()

    variable = simulation.tax_benefit_system.variables[
        "pension_credit_assessable_capital"
    ]
    namespace = variable.get_formula(period).__globals__
    entitlement_at_capital = namespace["entitlement_at_capital"]
    compared = []

    def observe(benunit, when, capital):
        # Delegate every real policy calculation; record only which genuine
        # candidate arrays the upstream formula actually compares.
        award = entitlement_at_capital(benunit, when, capital)
        compared.append((np.asarray(capital).copy(), np.asarray(award).copy()))
        return award

    monkeypatch.setitem(namespace, "entitlement_at_capital", observe)
    capital = money(simulation, "pension_credit_assessable_capital", year)
    award = money(simulation, "pension_credit_entitlement", year)
    assert compared, "The nonzero penny edge must exercise the actual candidate helper"
    lower = np.array([policy.lower_threshold], dtype=np.float32)
    upper = np.array([policy.lower_threshold + 0.01], dtype=np.float32)
    assert any(np.array_equal(candidate, lower) for candidate, _ in compared)
    assert any(np.array_equal(candidate, upper) for candidate, _ in compared)

    reference_awards = []
    for candidate in (lower, upper):
        reference = simulate(people, units, {"owned_land": land})
        reference.set_input("pension_credit_assessable_capital", year, candidate)
        reference_awards.append(money(reference, "pension_credit_entitlement", year))
        equals(
            reference.get_array("pension_credit_assessable_capital", year), candidate
        )
        equals(reference.get_array("owned_land", year), [land])
        assert not reference.branches
    lower_award, upper_award = reference_awards
    assert (upper_award > lower_award).all()
    assert (upper_award > 0).all()
    np.testing.assert_array_equal(capital, upper)
    np.testing.assert_allclose(award, upper_award, atol=0.002, rtol=0)
    assert (capital > 0).all()
    equals(simulation.get_array("owned_land", year), [land])
    assert simulation.branches.keys() == branches.keys()
    assert all(simulation.branches[name] is branch for name, branch in branches.items())
    pd.testing.assert_frame_equal(simulation.to_input_dataframe(), inputs)
