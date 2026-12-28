"""Usual homes, one simulation each: the owner is 70, single, with a State Pension
of £200 a week in London in 2026-27, unless the case says otherwise."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import made_up_homes as homes  # noqa: E402
from made_up_homes import person  # noqa: E402
from test_draw import CHANGED  # noqa: E402

from policyengine_uk import Simulation  # noqa: E402

FULL = {"is_in_full_time_education": True, "current_education": "UPPER_SECONDARY"}
ENROLLED = {"current_education": "UPPER_SECONDARY"}
SCHOOL = person(18, course="school", started=16)
SATURDAY = person(18, 80, 8, "school", 16)


def family(kind, *people, couple=False, benefit=False):
    return dict(kind=kind, people=list(people), couple=couple, child_benefit=benefit)


def with_more(p, **more):
    return {**p, "more": more}


PARENT = person(45, 400, 35)
# name: (families, are everyone's education entries made, year, region)
CASES = {
    "grandchild 18 at school, Child Benefit, in the owner's family": [family("own", SCHOOL)],
    "grandchild in the owner's family, no education entered": ([family("own", SCHOOL)], False),
    "grandchild 18 at school, no Child Benefit, family of their own": [family("alone", SCHOOL)],
    "same with a Saturday job": [family("alone", SATURDAY)],
    "grandchild alone, no education entered": ([family("alone", SCHOOL)], False),
    "same, only the course entered": ([family("alone", with_more(SCHOOL, **ENROLLED))], False),
    "same, 18 on UC without parents": [family("alone", with_more(person(18, uc=70, course="school", started=16)))],
    "pupil of 17 alone": [family("alone", person(17, course="school", started=16))],
    "daughter and her pupil of 18": [family("parent", PARENT, SCHOOL, benefit=True)],
    "daughter and her pupil of 18, no education entered": ([family("parent", PARENT, SCHOOL, benefit=True)], False),
    "lodger and pupil of 18": [family("lodger and pupil", person(45, 400, 35), SCHOOL, benefit=True)],
    "lodger, and the pupil of 18 in a family of their own": [family("lodger", person(45, 400, 35)), family("alone", SCHOOL)],
    "same with LODGER_HOUSEHOLD": [family("lodger", person(45, 400, 35)), family("alone", with_more(SCHOOL, pension_credit_non_dependant_exception="LODGER_HOUSEHOLD"))],
    "student 25 and pupil 18 with 300 for 20 h": [family("pair", person(25, course="university"), person(18, 300, 20, "school", 16), couple=True)],
    "student 25 and pupil 18 without wages": [family("pair", person(25, course="university"), SCHOOL, couple=True)],
    "worker 22 with 500 and pupil 18": [family("pair", person(22, 500, 37), SCHOOL, couple=True)],
    "idle 22 and pupil 18": [family("pair", person(22), SCHOOL, couple=True)],
    "apprentice 18, 300 for 35 h, entered as not in education": [family("job", person(18, 300, 35))],
    "apprentice 18, no education entered": ([family("job", person(18, 300, 35))], False),
    "apprentice 18, entered as full-time at school": ([family("job", with_more(person(18, 300, 35), **FULL))], False),
    "apprentice 20, no education entered": ([family("job", person(20, 300, 35))], False),
    "school leaver 18, 420 for 37 h, no education entered": ([family("job", person(18, 420, 37))], False),
    "school leaver 19, 420 for 37 h, entered as not in education": [family("job", person(19, 420, 37))],
    "school leaver 19, no work, no education entered": ([family("job", person(19))], False),
    "college at 19 since 17, alone": [family("alone", person(19, course="college", started=17))],
    "college at 19 since 19, alone": [family("alone", person(19, course="college", started=19))],
    "university 18": [family("alone", person(18, course="university"))],
    "daughter and her pupil of 19 since 17": [family("parent", PARENT, person(19, course="school", started=17), benefit=True)],
    "NI student 25 and pupil 18 with 300 for 20 h": ([family("pair", person(25, course="university"), person(18, 300, 20, "school", 16), couple=True)], True, 2026, "NORTHERN_IRELAND"),
    "2015 student 25 and pupil 18 with 300 for 20 h": ([family("pair", person(25, course="university"), person(18, 300, 20, "school", 16), couple=True)], True, 2015),
}  # fmt: skip


def run(name, costs):
    case = CASES[name]
    families, entries, year, region = unpack(case)
    home = dict(
        region=region, ages=[70], pensions=[200.0], before=False, attendance=False,
        rent=0, families=families, costs=costs, council_tax=1500,
    )  # fmt: skip
    found = []
    for enter in [False] + [True] * CHANGED:
        tables, first = homes.tables([home], enter, entries)
        sim = Simulation(
            situation={
                entity: {
                    n: {k: v if k == "members" else {year: v} for k, v in r.items()}
                    for n, r in table.items()
                }
                for entity, table in tables.items()
            }
        )
        found += [
            float(sim.calculate("pension_credit", year)[0]) / 52,
            float(sim.calculate("household_net_income", year)[0]),
        ]
        guarantee = float(sim.calculate("minimum_guarantee", year)[0]) / 52
        if not enter:
            base = guarantee
    deduction = homes.law_deduction(home, year, homes.RATES[year])[0]
    law = max(0, base + max(0, costs - deduction) - 200)
    return found, law, deduction


def unpack(case):
    if isinstance(case, list):
        case = (case,)
    defaults = (None, True, 2026, "LONDON")
    return tuple(case) + defaults[len(case) :]


@pytest.mark.parametrize("name", CASES)
def test_case(name):
    lines = []
    for costs in (20, 40, 150):
        found, law, deduction = run(name, costs)
        text = " ".join(f"{v:.2f}" for v in found)
        lines.append(f"£{costs}: {text} law {law:.2f}")
    number = list(CASES).index(name)
    Path(f"/tmp/weigh_3609/case{number:02d}.txt").write_text(
        f"CASE {name} [law takes {deduction:.2f}] " + " | ".join(lines)
    )
