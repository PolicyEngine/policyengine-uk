"""Throwaway: prints the households in the description, and fails on purpose."""
from datetime import date
import pytest
from policyengine_uk.tests.test_childcare_supplied_amounts import (
    ELIGIBLE, LOW_PAID, QUALIFYING, TARGETED, TOP_UP, UNIVERSAL, WELL_PAID, one_child, simulate)


def test_print():
    lines = []
    for born, year in [((2021, 11, 1), 2024), ((2021, 4, 2), 2024), ((2021, 9, 1), 2024), ((2022, 11, 1), 2025), ((2023, 9, 1), 2026), ((2024, 9, 1), 2026), ((2013, 2, 15), 2017)]:
        for name, supplied in [("nothing", {}), ("T 0", {TARGETED: 0}), ("U 0", {UNIVERSAL: 0}), ("T 1000", {TARGETED: 1000}), ("U 1000", {UNIVERSAL: 1000})]:
            for who, parent in (("40k", WELL_PAID), ("12k", LOW_PAID)):
                r, _ = simulate(year, [one_child(date(*born), year, parent=parent, **supplied)], [TARGETED, UNIVERSAL, TOP_UP, QUALIFYING, "household_net_income"])
                t, u, e = (float(r[k][1]) for k in (TARGETED, UNIVERSAL, TOP_UP))
                lines.append(f"PRINT {born} {year} {who} {name}: T {t:.2f} U {u:.2f} E {e:.2f} all {t+u+e:.2f} flag {bool(r[QUALIFYING][1])} net {float(r['household_net_income'][0]):.2f}")
    pytest.fail("\n".join(lines), pytrace=False)
