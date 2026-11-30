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
    # HMRC set the November 2025 rates to start at 6 pm on Budget day.
    # https://www.gov.uk/government/publications/tobacco-duty-rate-changes/changes-to-tobacco-duty-rates-from-26-november-2025-and-1-october-2026#operative-date
    simulation = Simulation(situation={"people": {"adult": {"age": {"2025": 40}}}})
    entries = simulation.tax_benefit_system.projected_timelines[
        "gov.hmrc.tobacco_duty.rates.cigars"
    ]
    change = next(entry for entry in entries if entry.instant_str == "2025-11-26")
    assert change.metadata["effective_time"] == "18:00:00"


def test_integer_legacy_key_writes_zero_for_the_named_year(tree):
    override = reforms.LegacyOverride("rate", 2025, 0)
    reforms.apply_legacy_overrides(tree, [override])
    assert [tree.rate(str(year)) for year in (2024, 2025, 2026)] == [10, 0, 20]
    assert reforms.legacy_override_bounds(override, tree) == (
        instant("2025-01-01"),
        instant("2025-12-31"),
    )
    reforms.validate_annualised_overrides(tree, [override])
