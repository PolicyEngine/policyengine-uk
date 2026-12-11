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

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    expanded_ma_reform,
    marriage_neutral_it_reform,
)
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
    simulation = construct(couple(), {MA_RATE: {FY2026: 0.2}}, route)
    for year in YEARS:
        active = year == 2026
        # The reform's own20% cap is2520 after rounding, saving504 at20%.
        equals(
            money(simulation, "marriage_allowance", year), [2_520 if active else 0, 0]
        )
        equals(money(simulation, "income_tax", year), [18_928 if active else 19_432, 0])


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
    monkeypatch.setattr(
        simulation,
        "_capture_cgt_supplied_inputs",
        lambda *args, **kwargs: calls.append("cgt"),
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
        expected_calls += ["identifiers", "cgt"]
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
            expected_recipient = (7_248, 1_260, 252)
        elif year == 2026:
            # Preserve the active reform, including the 2026 dividend rates.
            expected_recipient = (7_124.025, 1_260, 0)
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
