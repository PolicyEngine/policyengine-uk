"""Money parameters under parameters/gov that have stopped (#3284).

An amount of money in the parameters needs one of three things:

1. a value dated in or after the current tax year (from 1 January, as some
   series are keyed to the calendar year their tax year starts in);
2. uprating, through its ``uprating`` metadata or a script that projects it;
3. a ``held_flat`` line in its metadata that says why it stands still.

The parameters that had none of them when this test was written are listed by
name in ``money_parameters_standing_still.yaml``. The list is where the model
stood, not a finding that each amount is right. It should only get shorter.

The test finds a series that has run out. It can't tell that a value is wrong,
or that a series with a value for this year stops too early after it.
"""

import datetime
import math
from pathlib import Path

import pytest
import yaml
from policyengine_core.parameters import Parameter, ParameterNode, ParameterScale

import policyengine_uk
from policyengine_uk.system import system

# The tax year that starts in this year. Move it on each April, once the new
# amounts are in, and update the list.
CURRENT_TAX_YEAR = 2026
# The last day before the test asks for the next tax year: 30 June after it
# starts, which leaves twelve weeks to add the new amounts.
MOVE_ON_AFTER = datetime.date(CURRENT_TAX_YEAR + 1, 6, 30)

EXCEPTIONS_FILE = Path(__file__).parent / "money_parameters_standing_still.yaml"
MONEY_UNITS = ("currency-GBP", "GBP")
# Amounts of money whose YAML states no unit.
MONEY_WITHOUT_A_UNIT = ("gov.dwp.benefit_cap.",)
# The model's years: 2015 to 2040 are the ones it annualises.
FIRST_YEAR, LAST_YEAR = 2015, 2040


def leaves(node):
    """Every (parameter, unit) below a node, a scale's brackets included."""
    for child in node.children.values():
        if isinstance(child, Parameter):
            yield child, child.metadata.get("unit")
        elif isinstance(child, ParameterScale):
            for bracket in child.brackets:
                for key, leaf in bracket.children.items():
                    # Core gives brackets a scale's `threshold_unit` and
                    # `amount_unit`. A plain `unit` is the amount's.
                    default = child.metadata.get("unit") if key == "amount" else None
                    yield leaf, leaf.metadata.get("unit", default)
        else:
            yield from leaves(child)


def is_an_amount(value):
    """A number other than nothing and no limit, which can't fall behind."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and value != 0
        and math.isfinite(value)
    )


def is_projected(parameter, last_year):
    """Whether the processed parameter has uprating or moves after last_year."""
    if parameter.metadata.get("uprating"):
        return True
    years = range(max(last_year + 1, FIRST_YEAR), LAST_YEAR + 1)
    return len({parameter(f"{year}-04-30") for year in years}) > 1


def standing_still(stated, processed, tax_year):
    """Names of the money parameters that have none of the three.

    ``stated`` is the tree as the YAML files give it, with each value at its
    own date. ``processed`` is the tree the model uses.
    """
    projected = {leaf.name: leaf for leaf, _ in leaves(processed)}
    names = set()
    for leaf, unit in leaves(stated):
        if unit not in MONEY_UNITS and not leaf.name.startswith(MONEY_WITHOUT_A_UNIT):
            continue
        last = max(leaf.values_list, key=lambda entry: entry.instant_str)
        # An amount that ends at zero, or at null, was ended on purpose.
        if not is_an_amount(last.value):
            continue
        if last.instant_str >= f"{tax_year}-01-01":
            continue
        reason = leaf.metadata.get("held_flat")
        if isinstance(reason, str) and reason.strip():
            continue
        if is_projected(projected.get(leaf.name, leaf), int(last.instant_str[:4])):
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
        f"{(CURRENT_TAX_YEAR + 1) % 100}, no uprating and no `held_flat` reason. "
        "Add the current value, or uprating, or a `held_flat` line in the "
        "metadata that says why the amount stands still:\n" + "\n".join(new)
    )


def test_the_list_holds_only_parameters_that_have_stopped(stopped, exceptions):
    done = sorted(set(exceptions) - stopped)
    assert not done, (
        "These amounts are now kept current, or are gone or renamed. Take "
        f"their names out of {EXCEPTIONS_FILE.name}:\n" + "\n".join(done)
    )


def test_the_list_is_sorted_and_names_each_parameter_once(exceptions):
    assert exceptions == sorted(set(exceptions))


def test_the_tax_year_is_current():
    assert datetime.date.today() <= MOVE_ON_AFTER, (
        f"Set CURRENT_TAX_YEAR to {CURRENT_TAX_YEAR + 1}, and add the new "
        "amounts to the parameters this test then names."
    )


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
        money({"2025-04-06": 11, "2030-04-06": 11}),
        money({"2025-04-06": 11}, uprating="gov.index"),
        money({"2025-04-06": 11}, held_flat="Regulation 1 fixes the sum."),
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
