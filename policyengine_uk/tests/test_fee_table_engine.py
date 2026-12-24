"""The fee table engine: its four shapes and its checks on rows.

These run without the UK system: the shapes are pure functions, and the
schema reads plain mappings. Worked cases on the UK's own rows are in
tests/policy/baseline/gov/fees.
"""

import numpy as np
import pytest

from policyengine_uk.fee_table import FeeTableError, shapes
from policyengine_uk.fee_table.schema import parse_body, parse_row

IN_FORCE = {"values": {"2000-01-01": False, "2020-01-01": True}}


def row(shape="flat", **spec):
    fee = {
        "shape": shape,
        "total": "firm_statutory_fees",
        "payee": "A body",
        "nations": "UK",
        "units": {"input": {"label": "Count", "unit": "item"}},
        **spec,
    }
    node = {"metadata": {"label": "A fee", "fee": fee}, "in_force": IN_FORCE}
    node.update(
        {
            "flat": {"amount": {}},
            "rate": {"rate": {}},
            "share": {"total": {}, "sector_base": {}},
            "banded": {"amount": {"tier_1": {}, "tier_2": {}}, "tier": {"a": {}}},
            "variable": {},
        }.get(shape, {})
    )
    return node


# Shapes


def test_flat_is_amount_times_units():
    assert shapes.flat(50, np.array([0, 1, 3])).tolist() == [0, 50, 150]


def test_rate_applies_from_the_exemption_threshold():
    # Nothing is due below the threshold; at the threshold the whole base is
    # charged.
    due = shapes.rate(0.0055, np.array([79_999, 80_000, 100_000]), 80_000)
    assert due == pytest.approx([0, 440, 550])


def test_rate_without_a_threshold_charges_every_pound():
    assert shapes.rate(0.01, np.array([0, 100])) == pytest.approx([0, 1])


def test_share_is_the_firms_part_of_the_total():
    due = shapes.share(1_000_000, np.array([0, 250, 1_000]), 10_000)
    assert due == pytest.approx([0, 25_000, 100_000])


def test_share_of_a_zero_sector_base_is_zero():
    assert shapes.share(1_000_000, np.array([5.0]), 0).tolist() == [0]


def test_tiers_joined_by_or_take_the_lowest():
    # Turnover puts the firm in tier 3 and staff in tier 1: with OR, tier 1.
    assert shapes.tier([np.array([3, 2]), np.array([1, 2])], "lowest").tolist() == [
        1,
        2,
    ]


def test_tiers_joined_by_and_take_the_highest():
    assert shapes.tier([np.array([3, 1]), np.array([1, 2])], "highest").tolist() == [
        3,
        2,
    ]


def test_banded_charges_the_tiers_amount_for_each_unit():
    due = shapes.banded([52, 78, 3_763], np.array([1, 2, 3, 3]), np.array([1, 1, 1, 0]))
    assert due.tolist() == [52, 78, 3_763, 0]


def test_tier_zero_pays_nothing():
    assert shapes.banded([52, 78], np.array([0]), np.array([1])).tolist() == [0]


# Rows


def test_a_flat_row_is_read():
    parsed = parse_row("body", "fee", row(), "gov.fees")
    assert parsed.path == "gov.fees.body.fee"
    assert parsed.key == "body__fee"
    assert parsed.nations == ("UK",)
    assert parsed.units_input.unit == "item"


def test_a_banded_row_counts_its_tiers():
    parsed = parse_row(
        "body",
        "fee",
        row("banded", tiers={"measures": {"a": "firm_turnover"}}),
        "gov.fees",
    )
    assert parsed.tier_count == 2
    assert parsed.tiers.combine == "lowest"
    assert parsed.tiers.upper_inclusive


def test_a_variable_row_names_its_variable():
    node = row("variable", variable="firm_citb_levy")
    del node["metadata"]["fee"]["units"]
    assert parse_row("citb", "levy", node, "gov.fees").variable == "firm_citb_levy"


def test_a_body_files_own_keys_are_not_rows():
    content = {"description": "Body", "metadata": {"label": "Body"}, "fee": row()}
    assert [r.fee for r in parse_body("body", content, "gov.fees")] == ["fee"]


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda n: n["metadata"]["fee"].update(shape="cube"), "shape must be"),
        (lambda n: n["metadata"]["fee"].update(total=["a", "b"]), "exactly one total"),
        (lambda n: n["metadata"]["fee"].pop("payee"), "payee is missing"),
        (lambda n: n.pop("in_force"), "in_force is missing"),
        (
            lambda n: n.update(in_force={"values": {"2020-01-01": True}}),
            "first in_force value must be false",
        ),
        (lambda n: n.pop("amount"), "needs the amount parameter"),
        (lambda n: n["metadata"]["fee"].pop("units"), "units must name"),
        (lambda n: n["metadata"].pop("fee"), "metadata.fee is missing"),
    ],
)
def test_malformed_rows_are_refused(change, message):
    node = row()
    change(node)
    with pytest.raises(FeeTableError, match=message):
        parse_row("body", "fee", node, "gov.fees")


def test_a_charge_turns_off_only_with_a_reference():
    ends = {"2000-01-01": False, "2020-01-01": True, "2030-01-01": False}
    node = row()
    node["in_force"] = {"values": dict(ends)}
    with pytest.raises(FeeTableError, match="turns false on 2030-01-01"):
        parse_row("body", "fee", node, "gov.fees")
    cited = {"value": False, "metadata": {"reference": [{"title": "Repeal"}]}}
    node["in_force"] = {"values": {**ends, "2030-01-01": cited}}
    assert parse_row("body", "fee", node, "gov.fees").fee == "fee"


def test_a_banded_row_needs_consecutive_tier_amounts():
    node = {
        **row("banded", tiers={"measures": {"a": "firm_turnover"}}),
        "amount": {"tier_1": {}, "tier_3": {}},
    }
    with pytest.raises(FeeTableError, match="tier_1 to tier_N"):
        parse_row("body", "fee", node, "gov.fees")


def test_a_banded_row_needs_a_scale_for_each_measure():
    node = row("banded", tiers={"measures": {"b": "firm_employees"}})
    with pytest.raises(FeeTableError, match="tier.b scale is missing"):
        parse_row("body", "fee", node, "gov.fees")
