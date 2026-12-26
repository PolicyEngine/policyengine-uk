"""Every government parameter file with values cites a source (#380).

A file needs a reference at some level: on the file, on one of its nested
parameters or on a single dated value. An index.yaml that only names or
configures a folder has no values, so it needs none. gov/contrib holds
proposals rather than current policy, so it is left out.

A reference names a source if it holds a link, or names a law with its year. Any
other publication needs its link. The test can't tell whether the source is the
right one.

The files listed here have no reference yet. All but one hold a modelling choice
or a switch that no law sets, and say so in their description. Housing Benefit
take-up is the other: its description says that no formula reads it. Don't add a
file for a rule or a published figure: give it a reference. Remove a file from
the list when it gets one.
"""

import re
from pathlib import Path

import pytest
import yaml
from policyengine_core.periods import INSTANT_PATTERN

GOV_ROOT = Path(__file__).resolve().parents[2] / "parameters" / "gov"

STILL_WITHOUT_A_REFERENCE = {
    "dwp/housing_benefit/takeup.yaml",
    "dwp/income_support/takeup.yaml",
    "dwp/tax_credits/child_tax_credit/takeup.yaml",
    "dwp/tax_credits/working_tax_credit/takeup.yaml",
    "dwp/universal_credit/takeup_rate.yaml",
    "dwp/winter_fuel_payment/eligibility/taxable_income_test/use_maximum_taxable_income.yaml",
    "economic_assumptions/energy_prices/held_flat.yaml",
    "hmrc/pensions/pensions_programs.yaml",
    "hmrc/stamp_duty/abolish.yaml",
    "simulation/capital_gains_responses/mtr_elasticity.yaml",
    "simulation/capital_gains_responses/separate_badr_elasticity.yaml",
    "simulation/labour_supply_responses/bounds/effective_wage_rate_change.yaml",
    "simulation/labour_supply_responses/bounds/income_change.yaml",
    "simulation/labour_supply_responses/income_elasticity.yaml",
    "simulation/labour_supply_responses/substitution_elasticity.yaml",
    "simulation/marginal_tax_rate_adults.yaml",
    "simulation/marginal_tax_rate_delta.yaml",
    "simulation/price_base_year.yaml",
    "simulation/private_school_vat/private_school_factor.yaml",
}


# A name, the kind of law, any place and the year, such as "Finance Act 2003" or
# "Rates (Regional Rates) Order (Northern Ireland) 2022".
_LAW = re.compile(r"[A-Za-z)] (Act|Regulations|Order|Rules)( \([^()]+\))* [12]\d{3}\b")
_LINK = re.compile(r"https?://[\w-]+(\.[\w-]+)+")


class _Loader(yaml.SafeLoader):
    """Read dates as text, so the timeless year 0000 loads, and nulls as nulls."""


_Loader.add_constructor(
    "tag:yaml.org,2002:timestamp",
    lambda loader, node: loader.construct_scalar(node),
)


def _mappings(node, skip=()):
    """Every mapping in a parsed file, at any depth, but not under a skipped key."""
    if isinstance(node, dict):
        yield node
        for key, child in node.items():
            if key not in skip:
                yield from _mappings(child, skip)
    elif isinstance(node, list):
        for child in node:
            yield from _mappings(child, skip)


def _cites_a_source(reference):
    """Whether a reference, or its title or href, holds a link or names a law."""
    if isinstance(reference, dict):
        return any(_cites_a_source(reference.get(key)) for key in ("title", "href"))
    if isinstance(reference, list):
        return any(_cites_a_source(entry) for entry in reference)
    return isinstance(reference, str) and bool(
        _LINK.search(reference) or _LAW.search(reference)
    )


def _lacks_a_reference(text):
    parsed = yaml.load(text, Loader=_Loader)
    # Core reads a year or a month as a date too. A date in metadata isn't a value.
    has_values = any(
        INSTANT_PATTERN.match(str(key))
        for mapping in _mappings(parsed, skip=("metadata",))
        for key in mapping
    )
    return has_values and not any(
        _cites_a_source(mapping.get("reference")) for mapping in _mappings(parsed)
    )


def _parameter_files(root):
    """Core loads parameters from .yaml and .yml files."""
    return sorted(
        path
        for suffix in ("yaml", "yml")
        for path in root.rglob(f"*.{suffix}")
        if path.relative_to(root).parts[0] != "contrib"
    )


def test_no_other_parameter_file_lacks_a_reference():
    paths = _parameter_files(GOV_ROOT)
    assert paths
    lacking = {
        path.relative_to(GOV_ROOT).as_posix()
        for path in paths
        if _lacks_a_reference(path.read_text(encoding="utf-8"))
    }
    new = sorted(lacking - STILL_WITHOUT_A_REFERENCE)
    assert not new, (
        "these parameter files have values but no reference that names a source: "
        f"{new}. Add metadata.reference with the title and link of an official "
        "source that gives the values."
    )


@pytest.mark.parametrize(
    "text, lacks",
    [
        ("values:\n  0000-01-01: 1\n", True),
        ("BELFAST:\n  2022-01-01: 1\n", True),
        ("values:\n  2026-04: 1\n", True),
        ("values:\n  '2026': 1\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: []\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: null\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: ~\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: ' '\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: [{}]\n", True),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n  reference: [{title: ' '}]\n",
            True,
        ),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: false\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: 0\n", True),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n"
            "  reference: [{title: null, href: false}]\n",
            True,
        ),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: 2026-04-06\n", True),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n"
            "  reference: [{title: null, href: null, date: 2026-04-06}]\n",
            True,
        ),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n"
            "  reference: [{title: null, note: To be found}]\n",
            True,
        ),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: none\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: TBD\n", True),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n  reference: 2026-04-06T00:00:00Z\n",
            True,
        ),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: 6 April 2026\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: 1e3\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: https://\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: Order 2026\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: {title: Act}\n", True),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: See the Act\n", True),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n  reference: {title: none, href: none}\n",
            True,
        ),
        ("values:\n  2026-04-06: 1\nmetadata:\n  reference: https://a.uk\n", False),
        ("values:\n  2026-04: 1\nmetadata:\n  reference: https://a.uk\n", False),
        (
            "values:\n  2026-04-06:\n    value: 1\n    reference: https://a.uk\n",
            False,
        ),
        (
            "brackets:\n- rate: {values: {2026-04-06: 1}, reference: https://a.uk}\n",
            False,
        ),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n"
            "  reference: {title: Finance Act 2003}\n",
            False,
        ),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n"
            "  reference: State Pension Credit Regulations 2002, reg 6\n",
            False,
        ),
        (
            "values:\n  2026-04-06: 1\nmetadata:\n"
            "  reference: Rates (Regional Rates) Order (Northern Ireland) 2022\n",
            False,
        ),
        ("metadata:\n  label: Ofgem\n", False),
        ("metadata:\n  label: Ofgem\n  changes:\n    2026-01-01: revised\n", False),
    ],
    ids=[
        "timeless-value",
        "nested-value",
        "month-key",
        "year-key",
        "empty-reference",
        "null-reference",
        "tilde-reference",
        "blank-reference",
        "reference-with-an-empty-entry",
        "reference-with-a-blank-title",
        "no-as-a-reference",
        "number-as-a-reference",
        "entry-with-no-text",
        "date-as-a-reference",
        "entry-with-only-a-date",
        "entry-with-only-a-note",
        "none-as-a-reference",
        "placeholder-as-a-reference",
        "timestamp-as-a-reference",
        "written-date-as-a-reference",
        "exponent-as-a-reference",
        "link-without-a-site",
        "kind-of-law-without-a-name",
        "title-that-names-no-law",
        "law-without-its-year",
        "entry-of-placeholders",
        "reference-on-the-file",
        "month-key-with-a-reference",
        "reference-on-a-value",
        "reference-in-a-bracket",
        "title-that-names-a-law",
        "text-that-names-a-law",
        "law-with-its-place-before-the-year",
        "index-without-values",
        "index-with-a-dated-note",
    ],
)
def test_the_check_reads_values_and_references_at_every_level(text, lacks):
    assert _lacks_a_reference(text) is lacks


def test_the_check_finds_yaml_and_yml_files_outside_contrib(tmp_path):
    for name in ("a/rate.yml", "a/rate.yaml", "contrib/rate.yml", "a/notes.md"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("values:\n  2026-04-06: 1\n")

    names = [
        path.relative_to(tmp_path).as_posix() for path in _parameter_files(tmp_path)
    ]

    assert names == ["a/rate.yaml", "a/rate.yml"]
