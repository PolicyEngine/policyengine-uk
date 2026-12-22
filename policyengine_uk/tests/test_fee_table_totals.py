"""The fee table in the UK system: its totals, its inputs, reforms and docs."""

import re
from pathlib import Path

import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.fee_table import read_table
from policyengine_uk.variables.gov.fees.fee_table import TABLE_DIR, TOTALS

ROWS = read_table(str(TABLE_DIR), "gov.fees")
DOCS = Path(__file__).parents[2] / "docs" / "book" / "usage" / "firm-fee-table.md"
ALWAYS = "2020-01-01.2035-12-31"
# The totals a fee row must stay out of: the tax totals and the statutory
# costs that are not taxes. The last is listed only where the system has it.
OTHER_TOTALS = (
    "firm_tax",
    "firm_only_tax",
    "firm_borne_tax",
    "firm_tax_change_total",
    "firm_statutory_cost",
    "gov_tax",
)


@pytest.fixture(scope="module")
def variables():
    return CountryTaxBenefitSystem().variables


def terms(variable):
    return set(variable.adds or []) | set(variable.subtracts or [])


def row_term(row):
    return row.variable if row.shape == "variable" else f"firm_fee__{row.key}"


def test_each_total_adds_exactly_the_rows_that_name_it(variables):
    named = {row.total for row in ROWS}
    for total in TOTALS:
        expected = {row_term(row) for row in ROWS if row.total == total}
        if total in named:
            assert terms(variables[total]) == expected, total
        else:
            # A total is made with its first row.
            assert total not in variables


def test_each_body_memo_adds_the_bodys_rows(variables):
    for body in {row.body for row in ROWS}:
        expected = {row_term(row) for row in ROWS if row.body == body}
        assert terms(variables[f"firm_fee_body__{body}"]) == expected


def test_no_row_is_in_two_totals_or_in_a_tax_total(variables):
    # The tax totals share terms with each other by design, so only the fee
    # totals are checked against each other.
    present = [t for t in TOTALS if t in variables]
    seen = {}
    for total in present:
        for term in terms(variables[total]):
            assert term not in seen, f"{term} is in {seen.get(term)} and {total}"
            seen[term] = total
    fee_names = {row_term(row) for row in ROWS} | set(TOTALS)
    for total in OTHER_TOTALS:
        if total in variables:
            assert not terms(variables[total]) & fee_names, total


def test_no_body_memo_is_a_term_of_anything(variables):
    for variable in variables.values():
        assert not any(t.startswith("firm_fee_body__") for t in terms(variable))


def test_generated_inputs_are_hidden_and_default_to_no_charge(variables):
    inputs = [n for n in variables if n.startswith("firm_fee_units__")]
    assert inputs
    for name in inputs:
        variable = variables[name]
        assert variable.hidden_input, name
        if variable.is_input_variable():
            assert variable.default_value == 0, name


def test_every_generated_variable_names_its_row(variables):
    for row in ROWS:
        if row.shape == "variable":
            continue
        metadata = variables[f"firm_fee__{row.key}"].metadata["fee_table"]
        assert metadata == {"row": row.path, "kind": "result"}


def test_a_reform_to_an_amount_moves_the_row_and_its_total_only():
    year = 2026
    situation = {"firms": {"firm": {"firm_legal_form": {year: "COMPANY"}}}}
    path = "gov.fees.companies_house.confirmation_statement.amount"
    results = {}
    for reform in (None, {path: {ALWAYS: 80}}):
        simulation = Simulation(situation=situation, reform=reform)
        results[reform is None] = [
            simulation.calculate(name, year)[0]
            for name in (
                "firm_fee__companies_house__confirmation_statement",
                "firm_statutory_fees",
                "firm_tax",
            )
        ]
    baseline, reformed = results[True], results[False]
    assert baseline[:2] == pytest.approx([50, 50])
    assert reformed[:2] == pytest.approx([80, 80])
    assert reformed[2] == pytest.approx(baseline[2])


def test_a_firm_charged_nothing_by_default_except_a_companys_filing():
    # The only charge with no input supplied is a company's online
    # confirmation statement: every other count defaults to 0.
    simulation = Simulation(situation={"firms": {"firm": {}}})
    assert simulation.calculate("firm_statutory_fees", 2026)[0] == pytest.approx(50)


def test_the_docs_table_lists_every_row_and_no_other():
    text = DOCS.read_text()
    table = text.split("## The rows", 1)[1].split("\n## ", 1)[0]
    documented = set(re.findall(r"^\| `([a-z0-9_]+\.[a-z0-9_]+)` \|", table, re.M))
    assert documented == {f"{row.body}.{row.fee}" for row in ROWS}
