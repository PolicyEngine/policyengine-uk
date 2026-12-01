from types import SimpleNamespace as Node

import numpy as np
import pandas as pd
from plotly import graph_objects as go
from policyengine_core.tracers import TraceNode
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils import dependencies


def test_trace_lookup_follows_nested_reads_and_skips_other_trees():
    def trace_node(name, *children):
        return TraceNode(
            name=name, period="2025", children=list(children), value=np.array([1])
        )

    grandchild = trace_node("grandchild")
    first = trace_node("first", grandchild)
    second = trace_node("second")
    target = trace_node("target", first, second)
    tracer = Node(trees=[second, target])
    assert (
        dependencies.find_variable_in_tree_recursive("grandchild", target) is grandchild
    )
    assert dependencies.find_variable_in_tree_recursive("missing", target) is None
    assert dependencies.find_variable_in_trees("target", tracer) is target
    assert dependencies.get_variable_dependencies("target", Node(tracer=tracer)) == [
        "first",
        "second",
    ]
    assert (
        dependencies.get_variable_dependencies("grandchild", Node(tracer=tracer)) == []
    )
    with pytest.raises(ValueError, match="missing.*not found"):
        dependencies.find_variable_in_trees("missing", tracer)


def test_regex_reads_literal_benefit_unit_names_in_source_order():
    source = """benunit( "award", period) + person("age", period) + benunit('deduction', year)"""
    assert dependencies.extract_variables_regex(source) == ["award", "deduction"]
    assert dependencies.extract_variables_regex("") == []


def test_annual_contributions_rank_the_filtered_household_difference():
    simulation = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 40},
                    "employment_income": {"2025": 1_000},
                    "self_employment_income": {"2025": 0},
                },
                "b": {
                    "age": {"2025": 50},
                    "employment_income": {"2025": 0},
                    "self_employment_income": {"2025": 100},
                },
            },
        }
    )
    simulation.trace = True
    result = dependencies.calculate_dependency_contributions(
        simulation,
        "earned_income",
        "2025",
        top_n=1,
        filter=np.array([False, True]),
    )
    assert result.index.tolist() == ["self_employment_income"]
    assert result.iloc[0] == 100


def test_change_table_combines_unmatched_dependencies_and_zero_baselines(monkeypatch):
    def contributions(simulation, name, year):
        return {
            ("baseline", "2025"): pd.Series({"pay": -10, "tax": 3}),
            ("reform", "2026"): pd.Series({"pay": 5, "rebate": 7}),
        }[(simulation, year)]

    monkeypatch.setattr(
        dependencies, "calculate_dependency_contributions", contributions
    )
    table = dependencies.calculate_dependency_contribution_change(
        "baseline", "reform", "income", "2025", reform_year="2026", top_n=None
    )
    assert table.index.tolist() == ["pay", "rebate", "tax"]
    np.testing.assert_allclose(table["change"], [15, 7, -3])
    np.testing.assert_allclose(table["relative_change"], [1.5, 7, -1])


def test_waterfall_draws_signed_pounds_and_requires_tracing(monkeypatch):
    with pytest.raises(ValueError, match="trace enabled"):
        dependencies.create_waterfall_chart(Node(trace=False), "income", "2025")

    def contributions(simulation, variable, year, top_n):
        assert (variable, year, top_n) == ("income", "2025", 2)
        return pd.Series({"pay": 100, "tax": -20})

    monkeypatch.setattr(
        dependencies, "calculate_dependency_contributions", contributions
    )
    chart = dependencies.create_waterfall_chart(
        Node(trace=True), "income", "2025", top_n=2
    )
    assert list(chart.data[0].x) == ["pay", "tax"]
    assert list(chart.data[0].y) == [100, -20]
    assert chart.layout.title.text == "Dependency contributions for income in 2025"


def test_empty_change_chart_and_waterfall_formatting(monkeypatch):
    def contributions(baseline, reform, variable, year, reform_year, top_n):
        assert (year, reform_year, top_n) == ("2025", "2026", 0)
        return pd.DataFrame({"change": []})

    monkeypatch.setattr(
        dependencies, "calculate_dependency_contribution_change", contributions
    )
    chart = dependencies.create_waterfall_change_chart(
        None, None, "income", "2025", "2026", 0
    )
    assert list(chart.data[0].y) == []
    figure = go.Figure(go.Waterfall(y=[0, -10]))
    assert dependencies.format_fig(figure) is figure
    assert figure.layout.yaxis.tickprefix == "£"
    assert figure.data[0].texttemplate == "£%{y:,.0f}"


def test_font_markup_declares_both_fonts(monkeypatch):
    monkeypatch.setattr(dependencies, "display_html", lambda markup: markup.data)
    markup = dependencies.add_fonts()
    assert "Roboto+Serif" in markup
    assert "Roboto+Mono" in markup
