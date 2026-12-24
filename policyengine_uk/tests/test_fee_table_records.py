"""The fee table keeps only the value records where a value changes.

Fiscal-year conversion gives every gov leaf a record a year; for the fee table
``process_parameter_tree`` then drops each record that repeats the one before
it (``policyengine_uk.fee_table.records``). That kept each household
simulation from holding about 124,000 fee records twice. These tests fail if
repeated records come back, or if the step reaches beyond ``gov.fees`` or
changes a value at any date.
"""

import pytest
from policyengine_core.parameters import Parameter, ParameterNode

import policyengine_uk.tax_benefit_system as tbs
from policyengine_uk.fee_table import drop_repeated_records
from policyengine_uk.fee_table.records import _same
from policyengine_uk.tests.shared_system import READ_ONLY_SYSTEM

DATES = [f"{year}-{day}" for year in range(2000, 2046) for day in ("01-01", "04-30")]


def _leaves(node, path):
    """(path, leaf) for every leaf below ``node``, the brackets of scales
    included, named by where they sit in this tree."""
    if hasattr(node, "brackets"):
        for i, bracket in enumerate(node.brackets):
            for key, leaf in bracket.children.items():
                yield f"{path}[{i}].{key}", leaf
        return
    for key, child in node.children.items():
        child_path = f"{path}.{key}"
        if isinstance(child, Parameter):
            yield child_path, child
        else:
            yield from _leaves(child, child_path)


def _records(leaf):
    return [
        (record.instant_str, type(record.value), record.value, record.metadata)
        for record in leaf.values_list
    ]


def test_no_fee_record_repeats_the_one_before():
    fees = READ_ONLY_SYSTEM.parameters.gov.fees
    repeats = [
        f"{path} at {record.instant_str}"
        for path, leaf in _leaves(fees, "gov.fees")
        for record, older in zip(leaf.values_list, leaf.values_list[1:])
        if _same(record, older)
    ]
    assert repeats == []


def test_fee_records_stay_close_to_the_dated_values_in_the_files():
    # Loose: a fee with more real changes is fine, a new source of repeats
    # (123,658 records before the step, 7,120 after) is not.
    processed = sum(
        len(leaf.values_list)
        for _, leaf in _leaves(READ_ONLY_SYSTEM.parameters.gov.fees, "gov.fees")
    )
    statutory = sum(
        len(leaf.values_list)
        for _, leaf in _leaves(tbs.statutory_parameters().gov.fees, "gov.fees")
    )
    assert processed <= 2 * statutory


@pytest.fixture(scope="module")
def processed_with_and_without_the_step():
    """Current law processed twice from the files: as the model does, and
    with the step left out."""
    with_step, _ = tbs.process_parameter_tree(
        tbs.statutory_parameters(), enacted=tbs.statutory_parameters()
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tbs, "drop_repeated_records", lambda node: 0)
        without_step, _ = tbs.process_parameter_tree(
            tbs.statutory_parameters(), enacted=tbs.statutory_parameters()
        )
    return with_step, without_step


def _all_but_the_main_fee_table(root):
    out = {}
    for key, child in root.children.items():
        if key == "gov":
            for gov_key, gov_child in child.children.items():
                if gov_key == tbs.FEE_TABLE:
                    continue
                if isinstance(gov_child, Parameter):
                    out[f"gov.{gov_key}"] = _records(gov_child)
                else:
                    for path, leaf in _leaves(gov_child, f"gov.{gov_key}"):
                        out[path] = _records(leaf)
        elif isinstance(child, Parameter):
            out[key] = _records(child)
        else:
            # The baseline branch is compared whole, its gov.fees included.
            for path, leaf in _leaves(child, key):
                out[path] = _records(leaf)
    return out


def test_the_step_changes_nothing_outside_the_fee_table(
    processed_with_and_without_the_step,
):
    with_step, without_step = processed_with_and_without_the_step
    outside = _all_but_the_main_fee_table(with_step)
    assert len(outside) > 10_000
    assert outside == _all_but_the_main_fee_table(without_step)


def test_the_step_changes_no_fee_value_at_any_date(
    processed_with_and_without_the_step,
):
    with_step, without_step = processed_with_and_without_the_step
    compacted = dict(_leaves(with_step.gov.fees, "gov.fees"))
    annual = dict(_leaves(without_step.gov.fees, "gov.fees"))
    assert compacted.keys() == annual.keys()
    changed = []
    for path, leaf in annual.items():
        dates = set(DATES) | {record.instant_str for record in leaf.values_list}
        for date in sorted(dates):
            before, after = leaf(date), compacted[path](date)
            if type(before) is not type(after) or before != after:
                changed.append(f"{path} at {date}: {before!r} then {after!r}")
    assert changed == []
    assert sum(len(leaf.values_list) for leaf in compacted.values()) < sum(
        len(leaf.values_list) for leaf in annual.values()
    )


def test_drop_repeated_records_keeps_each_change_and_the_oldest_record():
    node = ParameterNode(
        "fees",
        data={
            "levy": {
                "in_force": {
                    "values": {
                        **{f"{y}-01-01": y >= 2027 for y in range(2015, 2042)},
                        "2000-01-01": False,
                    }
                },
                "amount": {
                    "values": {
                        "2000-01-01": 1,
                        "2020-01-01": 1.0,
                        "2021-01-01": 1.0,
                        "2022-01-01": 2.0,
                    }
                },
            }
        },
    )
    dropped = drop_repeated_records(node)
    in_force = node.levy.in_force
    assert [(r.instant_str, r.value) for r in in_force.values_list] == [
        ("2027-01-01", True),
        ("2000-01-01", False),
    ]
    # 1 and 1.0 are equal but not the same type, so both records stay.
    assert [(r.instant_str, r.value) for r in node.levy.amount.values_list] == [
        ("2022-01-01", 2.0),
        ("2020-01-01", 1.0),
        ("2000-01-01", 1),
    ]
    assert dropped == 26 + 1
    for date in ("2000-01-01", "2026-12-31", "2027-01-01", "2050-01-01"):
        assert in_force(date) == (date >= "2027-01-01")
