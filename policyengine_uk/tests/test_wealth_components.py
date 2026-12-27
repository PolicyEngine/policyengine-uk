"""corporate_wealth's components share its entity, quantity type and uprating
metadata (class uprating and uprating_indices.yaml index), the condition for a
dataset's identity corporate_wealth == sum of components to survive projection.

A component summed from per-person inputs, such as stocks_and_shares_isa, keeps
the uprating_indices.yaml index for a stored total; its inputs carry the class
uprating, since Core does not combine a sum with uprating."""

from pathlib import Path

import yaml

from policyengine_uk.tests.shared_system import READ_ONLY_SYSTEM

COMPONENTS = (
    "directly_held_shares",
    "unit_and_investment_trusts",
    "stocks_and_shares_isa",
)

# Shared with the other test modules that only read a system.
system = READ_ONLY_SYSTEM
UPRATING_INDICES = yaml.safe_load(
    (Path(__file__).parents[1] / "data" / "uprating_indices.yaml").read_text()
)


def _uprating_index(variable):
    return [index for index, names in UPRATING_INDICES.items() if variable in names]


def _inputs(name):
    """The input variables a variable is stored as or summed from."""
    return system.variables[name].adds or [name]


def test_components_match_corporate_wealth():
    corporate_wealth = system.variables["corporate_wealth"]
    for name in COMPONENTS:
        variable = system.variables[name]
        assert variable.entity.key == corporate_wealth.entity.key
        assert variable.quantity_type == corporate_wealth.quantity_type
        assert _uprating_index(name) == _uprating_index("corporate_wealth")
        for source in _inputs(name):
            assert system.variables[source].is_input_variable()
            assert system.variables[source].uprating == corporate_wealth.uprating
            assert _uprating_index(source) == _uprating_index("corporate_wealth")


def test_cash_isa_is_uprated_with_savings():
    assert _uprating_index("cash_isa") == _uprating_index("savings")
    for source in _inputs("cash_isa"):
        assert system.variables[source].is_input_variable()
        assert system.variables[source].uprating == system.variables["savings"].uprating
        assert _uprating_index(source) == _uprating_index("savings")


def test_components_are_not_part_of_total_wealth():
    """total_wealth adds corporate_wealth, which already holds the components."""
    adds = system.variables["total_wealth"].adds
    assert "corporate_wealth" in adds
    assert not set(COMPONENTS) & set(adds)
