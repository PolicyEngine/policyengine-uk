"""Overlapping entries of a pregnancy in 2019-20 to 2022-23, and couples in which
both have an entry. A throwaway file: it asserts no amounts.
"""

import pytest
from test_households import CARER, CONF, couple, family, joined, run, save

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
EARLY = [2019, 2020, 2021, 2022]
ENTRIES = {
    "nothing": {},
    "2019": {"2019": True},
    "2020": {"2020": True},
    "2021": {"2021": True},
    "2019-to-2020": {"year:2019:2": True},
    "2020-to-2021": {"year:2020:2": True},
    "2021-to-2022": {"year:2021:2": True},
    "span-and-no": {"year:2020:2": True, "2021": False},
    "no-first": {"2021": False, "year:2020:2": True},
    "span-and-month-no": {"year:2020:2": True, "2021-05": False},
    "month": {"2020-06": True},
    "year-and-month": {"2019": True, "2021-06": True},
    "year-then-no": {"2020": True, "2022": False},
}


@pytest.mark.parametrize("kind", ["lone", "couple", "beside"])
def test_early(kind):
    found = {}
    for label, given in ENTRIES.items():
        families = []
        if kind == "couple":
            case = couple(years=EARLY, pregnant=given)
        else:
            families = [family("p", CONF, given)]
            if kind == "beside":
                families.append(family("q", CONF, {"2020": True, "year:2021:2": True}))
            case = joined(families)
            for table in case.values():
                for facts in table.values():
                    for name, value in facts.items():
                        if name not in ("members", CONF):
                            facts[name] = {str(y): value["2023"] for y in EARLY}
        ask = [CONF, "universal_credit", "household_net_income"]
        job = dict(situation=case, ask=ask, years=EARLY, reform=None)
        found[f"early/{kind}/{label}"] = run(job)
    save(f"early{kind}", found)


def test_both_entered():
    """Both partners have an entry for 2025: every fact ties."""
    found = {}
    for child in (0, 2, 3, 8, 12, 13, None):
        for nominated in (None, "ana", "bea"):
            if child is None and nominated:
                continue
            case = couple(
                years=(2025, 2026),
                child=child,
                pregnant={"2025": True},
                nominated=nominated,
            )
            case["people"]["bea"][CONF] = {"2025": True}
            job = dict(
                situation=case,
                ask=[CONF, CARER, "universal_credit", "household_net_income"],
                years=[2025, 2026],
                reform=None,
            )
            found[f"both/{child}/{nominated}"] = run(job)
    save("both", found)
