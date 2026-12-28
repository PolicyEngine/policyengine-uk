"""Prints totals on main and then fails on purpose. Not for merging."""

from policyengine_uk.tests.weigh_3628_homes import *


def test_totals():
    out = [""]
    rest = ["WALES", "NORTHERN_IRELAND", "NORTH_WEST", "EAST_MIDLANDS", "LONDON"]
    groups = {
        "scot": draw(36281, 400, ["SCOTLAND"]),
        "rest": draw(36282, 200, rest),
        "more_scot": draw(36283, 1500, ["SCOTLAND"]),
        "wales": draw(36284, 400, ["WALES"], children="maybe"),
    }
    for name, homes in groups.items():
        for year in (2020, 2021):
            total = by_home(run(homes, year, "pr"), "household_net_income", year).sum()
            out.append(f"{name} {year} main total {total:.2f}")
    raise AssertionError("\n".join(out))
