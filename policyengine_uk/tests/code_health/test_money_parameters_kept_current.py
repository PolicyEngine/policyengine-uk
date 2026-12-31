"""Money parameters under parameters/gov that have stopped (#3284).

An amount of money in the parameters needs one of three things:

1. a value for the current tax year: the one in force on 31 March, before next
   year's rates start, is dated in it (from 1 January, as some series are keyed
   to the calendar year their tax year starts in);
2. uprating that applies this year, through its ``uprating`` metadata or a
   script that projects it. Uprating starts after the last stated value;
3. a ``held_flat`` line that says why it stands still, or an ``ended`` line that
   says what replaced or ended it, in its own metadata or that of its scale or a node
   above it.

The parameters that had none of them when this test was written are listed by
name in ``money_parameters_standing_still.yaml``. The list is where the model
stood, not a finding that each amount is right. When the tax year moves on, add
a value, uprating or a reason for what it names, not a name to the list.

The test finds a series that has run out. It can't tell that a value is wrong,
or that a series with a value for this year stops too early after it.
"""

import datetime
import math
import warnings
from pathlib import Path

import pytest
import yaml
from policyengine_core.parameters import Parameter, ParameterNode, ParameterScale

import policyengine_uk
from policyengine_uk.system import system

# The tax year that starts in this year. Move it on each April, once the new
# amounts are in, and deal with the amounts the test then names.
CURRENT_TAX_YEAR = 2026
# The last day before the test warns that the next tax year is due: 30 June
# after it starts, which leaves twelve weeks to add the new amounts.
MOVE_ON_AFTER = datetime.date(CURRENT_TAX_YEAR + 1, 6, 30)

EXCEPTIONS_FILE = Path(__file__).parent / "money_parameters_standing_still.yaml"
MONEY_UNITS = ("currency-GBP", "GBP")  # and rates such as currency-GBP/kWh
# Amounts of money whose YAML states no unit.
MONEY_WITHOUT_A_UNIT = ("gov.dwp.benefit_cap.",)
# The last year the model gives every parameter a value of its own.
LAST_YEAR = 2040


def reason_in(metadata, otherwise=None):
    return metadata.get("held_flat", metadata.get("ended", otherwise))


def leaves(node, unit=None, held=None):
    """Every (parameter, unit, reason held flat) below a node.

    A leaf without a unit or reason of its own takes the nearest one above it.
    """
    unit = node.metadata.get("unit", unit)
    held = reason_in(node.metadata, held)
    for child in node.children.values():
        if isinstance(child, Parameter):
            yield from leaf_of(child, unit, held)
        elif isinstance(child, ParameterScale):
            # Core gives brackets a scale's `threshold_unit` and `amount_unit`.
            # A plain `unit` is the amount's, never the threshold's or rate's.
            amount_unit = child.metadata.get("unit", unit)
            for bracket in child.brackets:
                for key, leaf in bracket.children.items():
                    yield from leaf_of(
                        leaf,
                        amount_unit if key == "amount" else None,
                        reason_in(child.metadata, held),
                    )
        else:
            yield from leaves(child, unit, held)


def leaf_of(leaf, unit, held):
    metadata = leaf.metadata
    yield leaf, metadata.get("unit", unit), reason_in(metadata, held)


def is_money(name, unit):
    return str(unit).split("/")[0].strip() in MONEY_UNITS or name.startswith(
        MONEY_WITHOUT_A_UNIT
    )


def is_an_amount(value):
    """A number other than nothing and no limit, which can't fall behind."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and value != 0
        and math.isfinite(value)
    )


def is_projected(parameter, tax_year):
    """Whether the processed parameter has uprating, or moves from tax_year on."""
    if parameter.metadata.get("uprating"):
        return True
    years = range(tax_year, LAST_YEAR + 1)
    return len({parameter(f"{year}-04-30") for year in years}) > 1


def standing_still(stated, processed, tax_year):
    """Names of the money parameters that have none of the three.

    ``stated`` is the tree as the YAML files give it, with each value at its
    own date. ``processed`` is the tree the model uses.
    """
    projected = {leaf.name: leaf for leaf, _, _ in leaves(processed)}
    names = set()
    for leaf, unit, held in leaves(stated):
        if not is_money(leaf.name, unit):
            continue
        started = [
            entry
            for entry in leaf.values_list
            if entry.instant_str <= f"{tax_year + 1}-03-31"
        ]
        # Not started yet.
        if not started:
            continue
        current = max(started, key=lambda entry: entry.instant_str)
        # An amount now at zero, or null, was ended on purpose.
        if not is_an_amount(current.value):
            continue
        if current.instant_str >= f"{tax_year}-01-01":
            continue
        if isinstance(held, str) and held.strip():
            continue
        last = max(leaf.values_list, key=lambda entry: entry.instant_str)
        # A later stated value isn't a projection of this year's.
        if last is current and is_projected(projected.get(leaf.name, leaf), tax_year):
            continue
        names.add(leaf.name)
    return names


@pytest.fixture(scope="module")
def stopped():
    stated = ParameterNode(
        directory_path=str(Path(policyengine_uk.__file__).parent / "parameters")
    )
    return standing_still(stated.gov, system.parameters.gov, CURRENT_TAX_YEAR)


@pytest.fixture(scope="module")
def exceptions():
    return yaml.safe_load(EXCEPTIONS_FILE.read_text())


def test_no_other_money_parameter_has_stopped(stopped, exceptions):
    new = sorted(stopped - set(exceptions))
    assert not new, (
        f"These amounts have no value for {CURRENT_TAX_YEAR}-"
        f"{(CURRENT_TAX_YEAR + 1) % 100}, no uprating that applies this year and "
        "no `held_flat` or `ended` reason. Add the current value, or uprating, or "
        "a `held_flat` line in the metadata that says why the amount stands still, "
        "or an `ended` line that says what replaced or ended it:\n" + "\n".join(new)
    )


def test_the_list_holds_only_parameters_that_have_stopped(stopped, exceptions):
    done = sorted(set(exceptions) - stopped)
    assert not done, (
        "These amounts are now kept current, or are gone or renamed. Take "
        f"their names out of {EXCEPTIONS_FILE.name}:\n" + "\n".join(done)
    )


def test_the_list_is_sorted_and_names_each_parameter_once(exceptions):
    assert exceptions == sorted(set(exceptions))


def warn_if_out_of_date(today):
    if today > MOVE_ON_AFTER:
        warnings.warn(
            f"Set CURRENT_TAX_YEAR to {CURRENT_TAX_YEAR + 1}, and deal with the "
            "amounts of money this test then names."
        )


def test_an_old_tax_year_only_warns():
    """The date never fails the suite, which would stop every merge and release."""
    warn_if_out_of_date(datetime.date.today())
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        warn_if_out_of_date(MOVE_ON_AFTER)
    with pytest.warns(UserWarning, match="Set CURRENT_TAX_YEAR to"):
        warn_if_out_of_date(MOVE_ON_AFTER + datetime.timedelta(days=1))


def tree(**children):
    return ParameterNode("gov", data=children)


def money(values, **metadata):
    return {"values": values, "metadata": {"unit": "currency-GBP", **metadata}}


def names_of(**children):
    node = tree(**children)
    return standing_still(node, node, 2026)


def test_a_stopped_amount_is_named():
    assert names_of(fee=money({"2024-04-06": 10, "2025-04-06": 11})) == {"gov.fee"}


@pytest.mark.parametrize(
    "parameter",
    [
        money({"2025-04-06": 11, "2026-04-06": 12}),
        money({"2026-01-01": 12}),
        money({"2027-04-06": 11}),
        money({"2026-10-01": 11, "2027-02-01": 12, "2030-04-06": 13}),
        money({"2025-04-06": 11}, uprating="gov.index"),
        money({"2025-04-06": 11}, held_flat="Regulation 1 fixes the sum."),
        money({"2015-04-06": 11}, ended="The 2023 Act replaced this rate."),
        # Ended, or never an amount.
        money({"2022-04-06": 150, "2023-04-06": 0}),
        money({"2022-04-06": 150, "2023-04-06": None}),
        money({"2015-04-06": math.inf}),
        # Not money.
        {"values": {"2015-04-06": 0.2}, "metadata": {"unit": "/1"}},
        {"values": {"2015-04-06": 20}},
    ],
)
def test_an_amount_with_one_of_the_three_passes(parameter):
    assert names_of(fee=parameter) == set()


@pytest.mark.parametrize("reason", ["", "  ", None, True])
def test_a_reason_has_to_say_something(reason):
    parameter = money({"2025-04-06": 11}, held_flat=reason)
    assert names_of(fee=parameter) == {"gov.fee"}


def test_a_later_value_is_not_this_year_s():
    assert names_of(fee=money({"2020-04-06": 10, "2035-04-06": 11})) == {"gov.fee"}
    assert names_of(fee=money({"2020-04-06": 10, "2027-04-06": 11})) == {"gov.fee"}
    # Many rates change on 1 April, before the tax year does.
    assert names_of(fee=money({"2010-04-01": 10, "2027-04-01": 11})) == {"gov.fee"}


def test_a_unit_or_reason_on_a_node_covers_what_is_below_it():
    node = {
        "metadata": {"unit": "currency-GBP"},
        "single": {"values": {"2020-04-06": 5}},
        "share": {"values": {"2020-04-06": 0.5}, "metadata": {"unit": "/1"}},
        "deeper": {"couple": {"values": {"2020-04-06": 10}}},
    }
    assert names_of(fee=node) == {"gov.fee.single", "gov.fee.deeper.couple"}
    node["metadata"]["held_flat"] = "Regulation 1 fixes the sums."
    assert names_of(fee=node) == set()


def test_a_price_per_unit_is_money():
    parameter = {"values": {"2020-04-06": 5}, "metadata": {"unit": "currency-GBP/kWh"}}
    assert names_of(fee=parameter) == {"gov.fee"}


def test_a_value_the_day_before_the_calendar_year_is_too_old():
    assert names_of(fee=money({"2025-12-31": 11})) == {"gov.fee"}


def test_an_amount_a_script_projects_passes():
    stated = tree(limit=money({"2025-04-06": 196}))
    processed = tree(limit=money({"2025-04-06": 196, "2027-01-01": 212}))
    assert standing_still(stated, processed, 2026) == set()


def test_scales_are_read_bracket_by_bracket():
    """A rate isn't money. A threshold or amount is, by either kind of unit."""
    brackets = [
        {"threshold": {"2020-04-06": 0}, "rate": {"2020-04-06": 0.1}},
        {"threshold": {"2020-04-06": 500}, "rate": {"2020-04-06": 0.2}},
    ]
    tax = {"brackets": brackets, "metadata": {"threshold_unit": "currency-GBP"}}
    fee = {
        "brackets": [{"threshold": {"2020-04-06": 7}, "amount": {"2020-04-06": 9}}],
        "metadata": {"type": "single_amount", "unit": "currency-GBP"},
    }
    assert names_of(tax=tax, fee=fee) == {"gov.tax[1].threshold", "gov.fee[0].amount"}
    for scale in (tax, fee):
        scale["metadata"]["held_flat"] = "The Act fixes the bands."
    assert names_of(tax=tax, fee=fee) == set()


def test_a_projection_that_ended_before_this_year_does_not_count():
    stated = tree(limit=money({"2020-04-06": 196}))
    processed = tree(limit=money({"2020-04-06": 196, "2022-01-01": 212}))
    assert standing_still(stated, processed, 2026) == {"gov.limit"}


def test_known_parameters_with_a_unit_above_them_are_read(stopped):
    """Real nodes that state the unit once for all their children."""
    money_names = {
        leaf.name
        for leaf, unit, _ in leaves(system.parameters.gov)
        if is_money(leaf.name, unit)
    }
    assert {
        "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE",
        "gov.dwp.universal_credit.means_test.work_allowance.with_housing",
        "gov.local_authorities.council_tax.band_d.amounts.BARNET",
    } <= money_names
    assert "gov.dwp.pension_credit.earnings_disregard.standard.SINGLE" in stopped
