from dataclasses import FrozenInstanceError
from types import SimpleNamespace as Node

import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.periods import Instant, period

from policyengine_uk import Simulation
from policyengine_uk.tax_benefit_system import reform_parameter_defines
from policyengine_uk.utils.ni_parameter_scales import (
    LegacyNIDiscoveryParameter,
    NICompatibilityNode,
    NIComponent,
    NIParameterScale,
    add_ni_scale_compatibility,
    canonical_descendants,
    canonicalize_ni_parameter_path,
    validate_ni_scale_compatibility,
)
from policyengine_uk.utils.parameters import (
    RemovedParameterRoot,
    str_to_instant,
    uk_fiscal_year_period,
)
from policyengine_uk.utils.rule_comparison import same_parameters, same_variables
from policyengine_uk.utils.scenario import ConstructionReformState, DatedReform

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

NI = "gov.hmrc.national_insurance."
LEGACY_RATE = f"{NI}class_1.rates.employee.main"
CANONICAL_RATE = f"{NI}class_1.employee_scale[1].rate"
VAT = "gov.hmrc.vat.standard_rate"


@pytest.mark.parametrize("prefix", ["", "baseline.", "baseline.baseline."])
def test_ni_path_canonicalisation_preserves_baseline_prefixes(prefix):
    assert (
        canonicalize_ni_parameter_path(prefix + LEGACY_RATE) == prefix + CANONICAL_RATE
    )
    assert (
        canonicalize_ni_parameter_path(prefix + CANONICAL_RATE)
        == prefix + CANONICAL_RATE
    )
    assert canonicalize_ni_parameter_path(prefix + VAT) == prefix + VAT


def _parameters():
    sim = Simulation(situation={"people": {"p": {}}})
    return sim.tax_benefit_system.parameters


def test_ni_compatibility_installs_views_without_duplicating_canonical_leaves():
    tree = _parameters()
    assert add_ni_scale_compatibility(tree) is tree
    validate_ni_scale_compatibility(tree)
    ni = tree.gov.hmrc.national_insurance
    rates = ni.class_1.rates.employee
    assert isinstance(rates, NICompatibilityNode)
    assert isinstance(ni.class_1.employee_scale, NIParameterScale)
    legacy = rates.children["main"]
    canonical = tree.get_child(CANONICAL_RATE)
    assert legacy.target is canonical
    assert add_ni_scale_compatibility(tree) is tree
    assert rates.children["main"] is legacy
    discovery = next(
        child for child in rates.get_descendants() if child.name == LEGACY_RATE
    )
    assert isinstance(discovery, LegacyNIDiscoveryParameter)
    assert discovery.target is canonical
    assert discovery.metadata["household"] is False
    assert discovery.metadata["economy"] is False
    canonical_leaves = list(canonical_descendants(tree))
    assert sum(child is canonical for child in canonical_leaves) == 1
    assert not any(child.name == LEGACY_RATE for child in canonical_leaves)


def test_ni_components_preserve_the_identity_of_equal_thresholds():
    tree = _parameters()
    scale = tree.gov.hmrc.national_insurance.class_1.employee_scale
    scale.brackets[1].threshold.update(period=period(2025), value=1_000)
    scale.brackets[2].threshold.update(period=period(2025), value=1_000)
    assert scale("2025-01-01").components == (
        NIComponent(0, 0),
        NIComponent(1_000, 0.08),
        NIComponent(1_000, 0.02),
    )
    with pytest.raises(FrozenInstanceError):
        scale("2025-01-01").components[0].rate = 1


def test_ni_validation_rejects_a_nonzero_sentinel():
    tree = _parameters()
    rate = tree.gov.hmrc.national_insurance.class_1.employee_scale.brackets[0].rate
    rate.update(period=period(2025), value=0.01)
    with pytest.raises(ValueError, match="fixed at zero"):
        validate_ni_scale_compatibility(tree)


def test_ni_compatibility_rejects_a_replaced_legacy_leaf():
    tree = _parameters()
    rates = tree.gov.hmrc.national_insurance.class_1.rates.employee
    rates.children["main"] = tree.get_child(CANONICAL_RATE)
    with pytest.raises(ValueError, match="legacy leaf.*structurally replaced"):
        add_ni_scale_compatibility(tree)
    with pytest.raises(ValueError, match="legacy path.*structurally replaced"):
        validate_ni_scale_compatibility(tree)


@pytest.mark.parametrize(
    "value, expected", [("2024-02-29", (2024, 2, 29)), ("0000-01-01", (0, 1, 1))]
)
def test_parameter_instant_keeps_the_numeric_date_components(value, expected):
    assert str_to_instant(value) == Instant(expected)


@pytest.mark.parametrize(
    "raw, start, size", [(2023, (2023, 4, 6), 366), (" 2024 ", (2024, 4, 6), 365)]
)
def test_bare_year_starts_on_six_april_and_counts_leap_days(raw, start, size):
    fiscal = uk_fiscal_year_period(raw)
    assert (fiscal.unit, fiscal.start, fiscal.size) == ("day", Instant(start), size)


@pytest.mark.parametrize("raw", [1900, 2200, 0, "2025-04", None, period(2025)])
def test_fiscal_year_conversion_passes_other_periods_through(raw):
    assert uk_fiscal_year_period(raw) is raw


def test_removed_parameter_root_keeps_valid_children_and_rejects_retired_scalar():
    tree = _parameters()
    assert isinstance(tree, RemovedParameterRoot)
    assert tree.get_child("gov.dwp.state_pension.age.male.age")("2025-01-01") == 780
    with pytest.raises(ValueError, match="has been removed"):
        tree.get_child("gov.dwp.state_pension.age.male")
    assert tree.get_child(LEGACY_RATE) is tree.get_child(CANONICAL_RATE)


def _tree(**children):
    return ParameterNode("", data={"parent": children})


def test_comparing_rules_ignores_a_subtree_added_on_either_side():
    base = _tree(kept={"values": {"2025-01-01": 1}})
    edited = _tree(
        kept={"values": {"2025-01-01": 1}},
        ignored={"child": {"values": {"2025-01-01": -1}}},
    )
    assert not same_parameters(base, edited)
    assert same_parameters(base, edited, ignore=["parent.ignored"])
    assert same_parameters(edited, base, ignore=["parent.ignored"])
    assert not same_parameters(base, edited, ignore=["parent.ignored.child"])
    assert not same_parameters(base, edited, ignore=["parent.kept"])


def test_comparing_parameters_checks_retained_siblings_of_ignored_subtrees():
    base = _tree(kept={"values": {"2025-01-01": 1}})
    edited = _tree(
        kept={"values": {"2025-01-01": 2}},
        ignored={"child": {"values": {"2025-01-01": -1}}},
    )
    assert not same_parameters(base, edited, ignore=["parent.ignored"])
    assert not same_parameters(edited, base, ignore=["parent.ignored"])


def test_comparing_parameters_detects_changed_dates_and_effective_times():
    base = _tree(value={"values": {"2025-01-01": 0}})
    date = _tree(value={"values": {"2026-01-01": 0}})
    edited = base.clone()
    edited.parent.value.values_list[0].metadata["effective_time"] = "2025-04-06"
    assert same_parameters(base, base.clone())
    assert not same_parameters(base, date)
    assert not same_parameters(base, edited)
    assert same_parameters(base, edited, ignore=["parent.value"])


def test_comparing_variables_uses_names_entity_formulas_and_calculation_settings():
    class Definition:
        def __init__(self, key="person", default=0):
            self.entity = Node(key=key)
            self.default_value = default
            self.formulas = {}

    assert same_variables({}, {})
    assert same_variables({"x": Definition()}, {"x": Definition()})
    assert not same_variables({"x": Definition()}, {})
    assert not same_variables({"x": Definition()}, {"x": Definition(key="household")})
    assert not same_variables({"x": Definition()}, {"x": Definition(default=-1)})
    changed = Definition()
    changed.formulas["2025-01-01"] = lambda *_: 0
    assert not same_variables({"x": Definition()}, {"x": changed})


@pytest.mark.parametrize("reading", ["reform_dict", "reform_from_dict"])
def test_dated_reform_reads_the_same_explicit_window_on_either_route(reading):
    dated = DatedReform(reading=reading, changes={VAT: {"2025-04-06.2026-04-05": 0.31}})
    assignments, overrides = dated.read(reform_parameter_defines(), order_start=7)
    assert not overrides
    assert len(assignments) == 1
    entry = assignments[0]
    assert (entry.path, entry.value, entry.order) == (VAT, 0.31, 7)
    assert (str(entry.start), str(entry.stop)) == ("2025-04-06", "2026-04-05")


def test_construction_reform_state_keeps_owned_changes_until_user_edits_the_path():
    changes = {VAT: {"2025-04-06.2026-04-05": 0.31}}
    sim = Simulation(situation={"people": {"p": {}}}, reform=changes)
    dated = DatedReform(reading="reform_dict", changes=changes)
    sim._building_dated_reforms = [dated]
    state = ConstructionReformState(sim)
    assert state.pristine(sim, [dated])
    assert not state.pristine(sim, [dated.model_copy(update={"changes": {}})])
    target = sim.tax_benefit_system.parameters.get_child(VAT)
    target.update(period=period(2025), value=0.35)
    state.observe_user_edits(sim)
    state.refresh_framework(sim)
    assert not state.pristine(sim, [dated])
