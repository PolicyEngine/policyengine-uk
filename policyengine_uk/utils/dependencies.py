import re

import numpy as np
from policyengine_core import periods
from policyengine_uk.system import system
import plotly.express as px
import pandas as pd
from plotly import graph_objects as go


def find_variable_in_trees(variable_name, tracer):
    for tree in tracer.trees:
        try:
            node = find_variable_in_tree_recursive(variable_name, tree)
            if node:
                return node
        except ValueError:
            continue  # Variable not in this tree, try next

    raise ValueError(
        f"Variable '{variable_name}' not found in any simulation tree. "
        f"Make sure you've calculated this variable or a parent variable that depends on it."
    )


def find_variable_in_tree_recursive(variable_name, node):
    if node.name == variable_name:
        return node

    for child in node.children:
        result = find_variable_in_tree_recursive(variable_name, child)
        if result:
            return result

    return None


def direct_reads(node):
    """The trace nodes of what a calculation read, looking through the periods
    of its own that it adds up (a monthly variable calculated over a year)."""
    for child in node.children:
        own_part = child.name == node.name and periods.period(node.period).contains(
            periods.period(child.period)
        )
        if own_part:
            yield from direct_reads(child)
        elif child.value is not None:
            yield child


def get_variable_dependencies(variable_name, sim):
    node = find_variable_in_trees(variable_name, sim.tracer)
    return list(dict.fromkeys(child.name for child in direct_reads(node)))


def extract_variables_regex(formula_source):
    # Find all strings in double quotes that look like variable names
    pattern = r'benunit\(\s*["\']([^"\']+)["\']\s*,'
    matches = re.findall(pattern, formula_source)
    return matches


def recalculate(sim, variable_name, period, map_to=None, dependency=None, reads=()):
    """Run variable_name's formula again on a throwaway branch of sim, with
    dependency zero over the periods it was read. Every other value sim holds
    stays as it is. Returns the values, the same mapped to map_to, and the trace
    nodes of what it read."""
    name = "dependency_contribution"
    while name in sim.branches or name == sim.branch_name:
        name += "_"
    branch = sim.get_branch(name, clone_system=True)
    try:
        branch.trace = True
        branch.delete_arrays(variable_name, period)
        if dependency is not None:
            source, holder = sim.get_holder(dependency), branch.get_holder(dependency)
            read_periods = [periods.period(r.period) for r in reads]
            stored = {known for _, known in source.get_known_branch_periods()}
            for held in stored:
                if not any(p.contains(held) or held.contains(p) for p in read_periods):
                    continue
                on = source._branch_storing(held, sim.branch_name)
                if on is None:
                    continue
                zeros = np.zeros_like(source.get_array(held, sim.branch_name))
                branch.delete_arrays(dependency, held)
                # Some formulas ask whether a value was supplied.
                if source._is_input(held, on):
                    holder._set(held, zeros, name, is_input=True)
                else:
                    holder.put_in_cache(zeros, held, name, derived=True)
        # The deletions above must not make the branch drop what it holds.
        branch._external_input_change_pending = False
        branch.__dict__.pop("_state_pension_split_decisions", None)
        values = branch.calculate(variable_name, period)
        node = next(n for n in branch.tracer.trees if n.name == variable_name)
        mapped = branch.calculate(variable_name, period, map_to=map_to)
        return values, mapped, list(direct_reads(node))
    finally:
        sim.branches.pop(name, None)


def calculate_dependency_contributions(
    sim, variable_name, year, top_n=None, filter=None, map_to=None
):
    """Mean change in variable_name from zeroing each variable it reads
    directly, with the others held. sim keeps the values, inputs and branches it
    has; calculating the target can store more values, as any calculation does.

    Only amounts (floats) are zeroed, so that contributions to a sum add up. A
    flag or count is listed with 0, even where the target depends on it.

    Raises ValueError if the formula does not give the values sim holds (a
    target set as another amount, say), or puts another value in place of the
    zero, as marginal_tax_rate does with earnings. It is made for the model's own
    formulas: one that changes a variable's definition while it runs, or stores
    a held value again as an input, can give a wrong contribution."""
    period = periods.period(year)
    original_values = sim.calculate(variable_name, period)
    values, original_mapped, reads = recalculate(sim, variable_name, period, map_to)
    if not np.array_equal(np.asarray(values), np.asarray(original_values)):
        raise ValueError(
            f"The formula of '{variable_name}' does not give the values the "
            f"simulation holds over {period}, so nothing shows what they read."
        )

    dependency_contributions = {}
    for variable in dict.fromkeys(read.name for read in reads):
        if "weight" in variable:
            continue
        new_mapped = original_mapped
        if sim.tax_benefit_system.get_variable(variable).value_type == float:
            _, new_mapped, new_reads = recalculate(
                sim,
                variable_name,
                period,
                map_to,
                variable,
                [read for read in reads if read.name == variable],
            )
            if any(np.any(read.value) for read in new_reads if read.name == variable):
                raise ValueError(
                    f"'{variable}' can't be zero for '{variable_name}' over "
                    f"{period}: the formula puts another value in its place."
                )
        change = original_mapped - new_mapped
        if filter is not None:
            change = change[filter]
        dependency_contributions[variable] = change.mean()

    result = pd.Series(dependency_contributions, dtype=float)

    if top_n is not None:
        # Keep the top N variables by absolute contribution
        result = result.reindex(result.abs().nlargest(top_n).index)

    return result.sort_values(ascending=False)


def calculate_dependency_contribution_change(
    baseline_sim, reform_sim, variable_name, year, reform_year=None, top_n=5
):
    baseline_dependency = calculate_dependency_contributions(
        baseline_sim, variable_name, year
    )
    reform_dependency = calculate_dependency_contributions(
        reform_sim, variable_name, reform_year or year
    )

    df = pd.DataFrame(
        {
            "baseline": pd.Series(baseline_dependency),
            "reform": pd.Series(reform_dependency),
        }
    ).fillna(0)

    df["change"] = df["reform"] - df["baseline"]
    df["relative_change"] = df["change"] / df["baseline"].abs().replace(0, 1)

    # Keep the top N variables by absolute change
    if top_n is not None:
        df = df.reindex(df["change"].abs().nlargest(top_n).index)

    return df.sort_values(by="change", ascending=False)


def create_waterfall_chart(sim, variable_name, year, top_n=5):
    if not sim.trace:
        raise ValueError(
            "Simulation must have trace enabled to create a waterfall chart."
        )

    df = calculate_dependency_contributions(sim, variable_name, year, top_n=top_n)

    # make a waterfall chart

    fig = go.Figure(
        go.Waterfall(
            name="Waterfall",
            orientation="v",
            measure=["relative"] * len(df),
            x=df.index,
            y=df.values,
            connector={"line": {"color": "rgb(63, 63, 63)", "width": 2}},
            increasing={"marker": {"color": "green"}},
            decreasing={"marker": {"color": "red"}},
            totals={"marker": {"color": "blue"}},
        )
    )
    return format_fig(fig).update_layout(
        title=f"Dependency contributions for {variable_name} in {year}",
    )


def create_waterfall_change_chart(
    sim_1, sim_2, variable_name, year, sim_2_year=None, top_n=5
):
    df = calculate_dependency_contribution_change(
        sim_1, sim_2, variable_name, year, reform_year=sim_2_year, top_n=top_n
    )

    # make a waterfall chart

    fig = go.Figure(
        go.Waterfall(
            name="Waterfall",
            orientation="v",
            measure=["relative"] * len(df),
            x=df.index,
            y=df.change,
            connector={"line": {"color": "rgb(63, 63, 63)", "width": 2}},
            increasing={"marker": {"color": "green"}},
            decreasing={"marker": {"color": "red"}},
            totals={"marker": {"color": "blue"}},
        )
    )
    return format_fig(fig).update_layout(
        title=f"Change in {variable_name} contributions from reform",
    )


def add_fonts():
    fonts = HTML("""
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Roboto+Serif:ital,opsz,wght@0,8..144,100..900;1,8..144,100..900&display=swap" rel="stylesheet">
    <link href="https://fonts.googleapis.com/css2?family=Roboto+Mono:ital,wght@0,100..700;1,100..700&display=swap" rel="stylesheet">
    """)
    return display_html(fonts)


from IPython.core.display import HTML, display_html


def format_fig(fig):
    # PolicyEngine style (roboto mono for numbers, roboto serif for text), dark grey for negative, blue for positive, spacing, etc.

    # Set layout properties for a clean, professional look
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_family="Roboto Serif",
        font_size=12,
        margin=dict(l=60, r=60, t=80, b=60),
        title_font_size=16,
        title_font_family="Roboto Serif",
        title_x=0.5,
        title_xanchor="center",
    )

    # Update axes
    fig.update_xaxes(
        title_font_family="Roboto Serif",
        tickfont_family="Roboto Mono",
        showline=True,
        linewidth=1,
        linecolor="lightgray",
    )

    fig.update_yaxes(
        title_font_family="Roboto Serif",
        tickfont_family="Roboto Mono",
        tickformat=",.0f",
        tickprefix="£",
        gridcolor="lightgray",
        showline=True,
        linewidth=1,
        linecolor="lightgray",
    )

    # Update waterfall specific styles
    fig.update_traces(
        increasing=dict(marker=dict(color="#2C6496")),
        decreasing=dict(marker=dict(color="#555555")),
        connector=dict(line=dict(color="rgb(63, 63, 63)", width=1)),
    )

    # Height/width adjustments for better visibility
    fig.update_layout(
        height=600,
        width=800,
        # set font to black
        font_color="black",
    )

    # Add rounded numbers on bars
    for trace in fig.data:
        if isinstance(trace, go.Waterfall):
            trace.texttemplate = "£%{y:,.0f}"
            trace.textposition = "outside"
            trace.hovertemplate = "%{x}: £%{y:,.0f}<extra></extra>"
            # mono font for numbers
            trace.textfont = dict(family="Roboto Mono", size=12, color="black")

    # Add padding round the edges
    fig.update_layout(margin=dict(l=100, r=100, t=100, b=100))

    return fig
