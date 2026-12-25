"""Migration directions for removed parameters in a dated tree."""

import copy
import pickle
from operator import attrgetter

import pytest
from policyengine_core.parameters import ParameterNode, ParameterNodeAtInstant

from policyengine_uk.system import system
from policyengine_uk.utils.parameters import REMOVED_PARAMETERS


def test_reading_at_a_date_gives_directions():
    value = system.parameters("2025").gov.dwp.carer_premium.couple
    with pytest.raises(ValueError, match="gov.dwp.carer_premium.single"):
        value * 52


@pytest.mark.parametrize("path", REMOVED_PARAMETERS)
def test_dated_removed_paths(path):
    value = attrgetter(path)(system.parameters("2025"))
    if path == "gov.dwp.state_pension.age.male":
        assert "age" in value
        assert value.age == system.parameters.get_child(f"{path}.age")("2025")
        return

    assert isinstance(value, ParameterNodeAtInstant)
    assert list(value) == []
    with pytest.raises(ValueError) as expected:
        system.parameters.get_child(path)
    for use in (
        float,
        int,
        bool,
        abs,
        lambda x: 2 * x,
        lambda x: x / 2,
        lambda x: x + 1,
        lambda x: x == 0,
        lambda x: 0 < x,
    ):
        with pytest.raises(ValueError) as error:
            use(value)
        assert str(error.value) == str(expected.value)


@pytest.mark.parametrize("key", [0, "unknown", slice(None)])
def test_removed_marriage_allowance_bands_give_thresholds(key):
    allowances = system.parameters("2025").gov.hmrc.income_tax.allowances
    with pytest.raises(
        ValueError, match=r"gov.hmrc.income_tax.rates.uk\[1\].threshold"
    ):
        allowances.marriage_allowance.eligible_bands[key]


def test_inverting_removed_obr_switch_gives_assumptions():
    responses = system.parameters("2025").gov.simulation.labour_supply_responses
    with pytest.raises(ValueError, match="gov.dynamic.obr_labour_supply_assumptions"):
        ~responses.obr_elasticities


def test_carer_premium_leaves():
    def walk(node):
        if hasattr(node, "_children"):
            for key in node:
                yield from walk(node[key])
        else:
            yield node

    premium = system.parameters.gov.dwp.carer_premium
    leaves = [
        child.name
        for child in premium.get_descendants()
        if not isinstance(child, ParameterNode)
    ]
    assert leaves == ["gov.dwp.carer_premium.single"]
    assert list(walk(system.parameters("2025").gov.dwp.carer_premium)) == [46.40]


def test_dated_tree_can_be_walked_printed_copied_and_pickled():
    def walk(node):
        if isinstance(node, ParameterNodeAtInstant):
            for key in node:
                yield from walk(node[key])
        else:
            yield node

    tree = system.parameters("2025")
    premium = tree.gov.dwp.carer_premium
    assert list(walk(premium)) == [46.40]
    count = sum(1 for _ in walk(tree))
    assert count > 0
    for snapshot in (
        copy.copy(tree),
        copy.deepcopy(tree),
        pickle.loads(pickle.dumps(tree)),
    ):
        assert sum(1 for _ in walk(snapshot)) == count
        assert repr(snapshot) == repr(tree)
        with pytest.raises(ValueError, match="gov.dwp.carer_premium.single"):
            snapshot.gov.dwp.carer_premium.couple * 52
