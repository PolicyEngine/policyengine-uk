from types import SimpleNamespace

import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.periods import instant

from policyengine_uk import Simulation
from policyengine_uk.utils import dated_reforms as reforms


@pytest.fixture
def tree():
    return ParameterNode(
        "rules",
        data={
            "rate": {"values": {"2024-01-01": 10, "2026-01-01": 20}},
            "group": {"limit": {"values": {"2025-01-01": 50}}},
        },
    )


def test_copied_entries_keep_independent_effective_time_metadata(tree):
    original = tree.rate.values_list[0]
    original.metadata["effective_time"] = "18:00:00"
    name = tree.rate.name
    timeline = [original]
    copy = reforms.copy_timelines({name: timeline})[name]
    assert copy is not timeline
    assert copy[0] is not original
    assert (copy[0].instant_str, copy[0].value) == ("2026-01-01", 20)
    assert copy[0].metadata == {"effective_time": "18:00:00"}
    copy[0].metadata["effective_time"] = "00:00:00"
    assert original.metadata["effective_time"] == "18:00:00"
    assert reforms.copy_timelines({"empty": []}) == {"empty": []}


def test_projected_tobacco_duty_keeps_the_budget_day_commencement():
    # Finance Act 2026 section 90 sets £440.93 per kilogram from 6 pm.
    # https://www.legislation.gov.uk/ukpga/2026/11/section/90/enacted
    simulation = Simulation(situation={"people": {"adult": {"age": {"2025": 40}}}})
    entries = simulation.tax_benefit_system.projected_timelines[
        "gov.hmrc.tobacco_duty.rates.cigars"
    ]
    change = next(entry for entry in entries if entry.instant_str == "2025-11-26")
    assert change.value == 440.93
    assert change.metadata["effective_time"] == "18:00:00"


def test_projected_timelines_keep_nested_references_independent(monkeypatch):
    def reference(simulation):
        entries = simulation.tax_benefit_system.projected_timelines[
            "gov.hmrc.national_insurance.class_2.lower_profits_threshold"
        ]
        entry = next(entry for entry in entries if entry.instant_str == "2022-04-06")
        return entry.metadata["reference"][0]

    first = Simulation(situation={"people": {"adult": {"age": {"2022": 40}}}})
    second = Simulation(situation={"people": {"adult": {"age": {"2022": 40}}}})
    first_reference = reference(first)
    original_title = first_reference["title"]
    monkeypatch.setitem(first_reference, "title", "edited locally")
    assert reference(second)["title"] == original_title


def test_integer_legacy_key_writes_zero_for_the_named_year(tree):
    override = reforms.LegacyOverride("rate", 2025, 0)
    reforms.apply_legacy_overrides(tree, [override])
    assert [tree.rate(str(year)) for year in (2024, 2025, 2026)] == [10, 0, 20]
    assert reforms.legacy_override_bounds(override, tree) == (
        instant("2025-01-01"),
        instant("2025-12-31"),
    )
    reforms.validate_annualised_overrides(tree, [override])


def test_year_boundaries():
    assert reforms.uk_fiscal_year_bounds(2025) == (
        instant("2025-04-06"),
        instant("2026-04-05"),
    )
    assert reforms.calendar_year_bounds(2024) == (
        instant("2024-01-01"),
        instant("2024-12-31"),
    )


@pytest.mark.parametrize(
    "key, year",
    [
        (2025, 2025),
        (" 2025 ", 2025),
        (True, None),
        (1900, None),
        (2200, None),
        (-1, None),
        ("2025-01", None),
    ],
)
def test_bare_year_keys(key, year):
    assert reforms.bare_year(key) == year


@pytest.mark.parametrize(
    "key, year",
    [("2025-01-01", 2025), ("2025-01-02", None), ("2025-01", None), ("bad", None)],
)
def test_new_year_day_requires_one_day(key, year):
    assert reforms.new_year_day(key) == year


def test_named_year_routes_calendar_and_fiscal_keys():
    calendar = {"calendar"}.__contains__
    assert reforms.named_year("2025-01-01", "calendar", calendar) == (
        instant("2025-01-01"),
        instant("2025-12-31"),
    )
    assert reforms.named_year(2025, "fiscal", calendar) == (
        instant("2025-04-06"),
        instant("2026-04-05"),
    )
    assert reforms.named_year("2025-01-01", "fiscal", calendar) is None


def test_interval_and_period_include_their_end_dates():
    february = instant("2024-02-01"), instant("2024-02-29")
    assert reforms.interval_bounds("2024-02-01.2024-02-29") == february
    assert reforms.period_bounds("2024-02") == february
    assert reforms.is_sub_year("2024-02")
    assert not reforms.is_sub_year("month:2024-02:2")
    with pytest.raises(ValueError, match="ends before it starts"):
        reforms.interval_bounds("2024-02-29.2024-02-01")
    with pytest.raises(ValueError, match="Expected"):
        reforms.interval_bounds("2024-02")


def test_from_dict_sorts_starts_and_keeps_unknown_paths(tree):
    defines = reforms.tree_defines(tree)
    assert defines("group.limit")
    assert not defines("group")
    assert not defines("missing")
    assignments, legacy = reforms.read_reform_from_dict(
        {"rate": {"2027": 4, "2025-03-01.2025-03-31": 0}, "missing": {2025: -1}},
        defines,
        order_start=2,
    )
    assert [(a.start, a.stop, a.value, a.order) for a in assignments] == [
        (instant("2025-03-01"), instant("2025-03-31"), 0, 2),
        (instant("2027-01-01"), reforms.FLAT_STOP, 4, 3),
    ]
    assert legacy == [
        reforms.LegacyOverride("missing", "2025", -1, reforms.REFORM_FROM_DICT)
    ]
    assert reforms.read_reform_from_dict({}, defines) == ([], [])


def test_legacy_override_validation_checks_for_an_annual_value(tree):
    override = reforms.LegacyOverride("rate", "2025-07-01.2025-09-30", -1)
    assert reforms.legacy_override_update_kwargs(override, tree) == {
        "start": instant("2025-07-01"),
        "stop": instant("2025-09-30"),
        "value": -1,
    }
    with pytest.raises(ValueError, match="rate.*no 1 January"):
        reforms.validate_annualised_overrides(tree, [override])
    reforms.validate_annualised_overrides(tree, [override], require_annual_value=False)
    assert tree.rate("2025-07-01") == 10


def test_reading_reports_all_invalid_paths_and_keys():
    with pytest.raises(ValueError, match="first.*wrong.*second.*wrong"):
        reforms.read_override_reform(
            {"first": {"wrong": 0}, "second": {"wrong": 1}},
            reforms.REFORM_FROM_DICT,
            lambda _: True,
        )


def test_unwritten_legacy_overrides_exclude_values_already_in_force(tree):
    system = SimpleNamespace(
        parameters=tree, legacy_overrides=[reforms.LegacyOverride("rate", "2025", 10)]
    )
    kwargs = (reforms.REFORM_DICT, lambda _: False, None, None, system)
    assert reforms.unwritten_reform_overrides({"rate": {"2025": 10}}, *kwargs) == (
        [],
        False,
    )
    assert reforms.unwritten_reform_overrides({"rate": {"2025": 0}}, *kwargs) == (
        [reforms.LegacyOverride("rate", "2025", 0)],
        True,
    )


def test_projection_is_needed_at_the_last_stated_value_only_if_it_expires(tree):
    last = instant("2026-01-01")
    first = instant("2024-01-01")
    assert not reforms.requires_projection(
        tree.rate, reforms.ParameterAssignment("rate", first, first, 0)
    )
    assert reforms.requires_projection(
        tree.rate, reforms.ParameterAssignment("rate", first, last, 0)
    )
    assert not reforms.requires_projection(
        tree.rate, reforms.ParameterAssignment("rate", last, reforms.FLAT_STOP, 0)
    )
    assert reforms.requires_projection(
        tree.rate,
        reforms.ParameterAssignment(
            "rate", instant("2026-01-02"), reforms.FLAT_STOP, -1
        ),
    )


def test_snapshot_holds_the_original_timeline_after_update(tree):
    timelines = reforms.snapshot_timelines(tree)
    timeline = timelines[tree.rate.name]
    assert timeline is tree.rate.values_list
    tree.rate.update(period="2025", value=0)
    assert [entry.value for entry in timeline] == [20, 10]
    assert tree.rate("2025") == 0
    assert reforms.snapshot_timelines(ParameterNode("empty", data={})) == {}
