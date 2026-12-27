"""One family's entry for 24 or 36 months, beside other families' entries.

A throwaway file: it asserts no amounts.
"""

import pytest
from test_households import (
    RESULT,
    VALUES,
    WD,
    couple,
    family,
    joined,
    run,
    save,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
LONG = {
    "24-months": "month:2024-01:24",
    "24-from-april": "month:2024-04:24",
    "36-months": "month:2024-01:36",
    "two-years": "year:2024:2",
    "12-months": "month:2024-01:12",
}
# The other families' entries: one dictionary for each.
OTHERS = {
    "alone": [],
    "a-year": [{"2024": "b"}],
    "two-separate-years": [{"2024": "b"}, {"2025": "b"}],
    "a-span": [{"year:2024:2": "b"}],
    "a-year-and-a-span": [{"2024": "b"}, {"year:2024:2": "b"}],
    "a-year-and-a-month": [{"2024": "b"}, {"2024-05": "b"}],
    "two-months": [{"2024-05": "b"}, {"2024-09": "b"}],
    "one-family-year-and-month-after": [{"2024": "b", "2025-05": "b"}],
    "years-and-months": [{"2024": "b", "2025": "b"}, {"2024-05": "b", "2025-05": "b"}],
}


@pytest.mark.parametrize("name", list(VALUES))
def test_long(name):
    found = {}
    for label, period in LONG.items():
        for beside, others in OTHERS.items():
            for last in (False, True):
                if last and beside == "alone":
                    continue
                given = [{period: "a"}, *others]
                families = [
                    family(
                        f"p{number}",
                        name,
                        {key: VALUES[name][value] for key, value in one.items()},
                    )
                    for number, one in enumerate(given)
                ]
                job = dict(
                    situation=joined(families[::-1] if last else families),
                    ask=[name, RESULT[name], "household_net_income"],
                    years=[2024, 2025, 2026],
                    reform=None,
                )
                key = f"long/{name}/{label}/{beside}/{'last' if last else 'first'}"
                found[key] = run(job)
    save(f"long{name}", found)


def test_partners():
    """Two savers in one home: one gives 24 months, the other a year and a month."""
    found = {}
    entered = {
        "year-and-month": {"2024": 8_000, "2024-05": 8_000},
        "year-and-span": {"2024": 8_000, "year:2024:2": 8_000},
        "year-only": {"2024": 8_000},
    }
    for label, second in entered.items():
        for period in ("month:2024-01:24", "year:2024:2"):
            case = couple(years=(2024, 2025, 2026), child=None)
            case["people"]["ana"][WD] = {period: 20_000}
            case["people"]["bea"][WD] = second
            job = dict(
                situation=case,
                ask=[WD, RESULT[WD], "household_net_income"],
                years=[2024, 2025, 2026],
                reform=None,
            )
            found[f"partners/{label}/{period}"] = run(job)
    save("partners", found)
