"""Made-up households: amounts before an export, after it is loaded, and alone."""

import copy

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def build(year, *homes):
    """Each home is (people, family entries, home entries), with its own numbers."""
    dated = lambda entries: {
        name: value if isinstance(value, dict) else {year: value}
        for name, value in entries.items()
    }
    situation = {"people": {}, "benunits": {}, "households": {}}
    number = 0
    for group, (people, family, home) in enumerate(homes, 1):
        members = []
        for person in people:
            number += 1
            members.append(f"p{number}")
            ids = dict(
                person_id=number, person_benunit_id=group, person_household_id=group
            )
            situation["people"][f"p{number}"] = dated({**person, **ids})
        situation["benunits"][f"b{group}"] = {
            "members": members,
            **dated({**family, "benunit_id": group}),
        }
        situation["households"][f"h{group}"] = {
            "members": members,
            **dated({**home, "household_id": group, "household_weight": 1}),
        }
    return Simulation(situation=situation)


def load(data):
    return Simulation(dataset=data)


def read(make, names, year):
    """Every amount, or the word STOP with the reason."""
    try:
        simulation = make()
    except Exception as error:
        return f"STOP {type(error).__name__}: {str(error)[:120]}"
    found = []
    for name in names:
        try:
            values = np.asarray(simulation.calculate(name, year))
            if values.dtype.kind == "f":
                values = np.round(values.astype(float), 2)
            found.append(str(values.tolist()))
        except Exception as error:
            found.append(f"{name}=STOP {type(error).__name__}: {str(error)[:80]}")
    return " ".join(found)


def cut(frame, year):
    return frame[[name for name in frame if name.endswith(f"__{year}")]]


def standard(homes, base):
    return {
        "before": lambda: build(base, *homes),
        "loaded": lambda: load(build(base, *homes).to_input_dataframe()),
        "alone": lambda: build(base, homes[0]),
        "alone loaded": lambda: load(build(base, homes[0]).to_input_dataframe()),
    }


def pensioners(family=None, home=None):
    rented = dict(
        region="NORTH_WEST", tenure_type="RENT_PRIVATELY", rent=8_000, council_tax=1_800
    )
    return [
        ([dict(age=70)], {}, rented),
        ([dict(age=70)], family or {}, {**rented, **(home or {})}),
    ]


def takeup(entry, home=None):
    return standard(pensioners(entry, home), 2026)


def course_cut():
    family = (
        [
            dict(age={2025: 41, 2026: 42}, employment_income={2025: 36_000, 2026: 36_000}),
            dict(age={2025: 17, 2026: 18}, current_education={2025: "POST_SECONDARY"}),
        ],
        {},
        dict(region={2025: "LONDON", 2026: "LONDON"}, tenure_type={2025: "OWNED_OUTRIGHT", 2026: "OWNED_OUTRIGHT"}, rent={2025: 0, 2026: 0}, council_tax={2025: 1_500, 2026: 1_500}),
    )
    other = (
        [dict(age={2025: 22, 2026: 23}, current_education={2025: "TERTIARY", 2026: "TERTIARY"})],
        {},
        dict(region={2025: "LONDON", 2026: "LONDON"}, tenure_type={2025: "OWNED_OUTRIGHT", 2026: "OWNED_OUTRIGHT"}, rent={2025: 0, 2026: 0}, council_tax={2025: 1_500, 2026: 1_500}),
    )
    homes = [family, other]
    return {
        **standard(homes, 2025),
        "cut to 2026": lambda: load(cut(build(2025, *homes).to_input_dataframe(), 2026)),
        "one year taken out": lambda: load(
            load(build(2025, *homes).to_input_dataframe()).dataset[2026]
        ),
    }


def plain_cut():
    both = lambda value: {2025: value, 2026: value}
    first = (
        [dict(age=both(70), care_hours={2025: 35}, private_pension_income={2025: 16_500})],
        {},
        dict(region=both("LONDON"), rent={2025: 8_000}),
    )
    second = (
        [dict(age=both(70), care_hours={2026: 10}, private_pension_income=both(5_000))],
        {},
        dict(region=both("LONDON"), rent=both(6_000)),
    )
    homes = [first, second]
    return {
        **standard(homes, 2025),
        "cut to 2026": lambda: load(cut(build(2025, *homes).to_input_dataframe(), 2026)),
    }


def workers(year):
    home = dict(
        region="LONDON", tenure_type="OWNED_OUTRIGHT", rent=0, council_tax=1_500
    )
    return [
        ([dict(age=40)], {}, home),
        ([dict(age=45, self_employment_income=30_000)], {}, home),
    ]


def typed_in_frame():
    homes = workers(2026)

    def edited():
        frame = build(2026, *homes).to_input_dataframe()
        frame.loc[0, "self_employment_income__2026"] = 20_000
        return load(frame)

    def entered():
        given = copy.deepcopy(homes[0])
        given[0][0]["self_employment_income"] = 20_000
        return build(2026, given)

    return {**standard(homes, 2026), "typed 20,000": edited, "alone with 20,000": entered}


def typed_in_copy():
    homes = workers(2025)

    def edited(copied):
        dataset = build(2025, *homes).dataset
        if copied:
            dataset = dataset.copy()
        dataset.person = dataset.person.assign(self_employment_income=[20_000.0, 30_000.0])
        return load(dataset)

    return {
        **standard(homes, 2025),
        "typed in copy": lambda: edited(True),
        "typed in original": lambda: edited(False),
    }


def course_typed():
    home = dict(region="LONDON")
    homes = [
        ([dict(age=42, employment_income=36_000), dict(age=18)], {}, home),
        ([dict(age=22, current_education="TERTIARY")], {}, home),
    ]

    def edited():
        frame = build(2026, *homes).to_input_dataframe()
        column = "current_education__2026"
        frame[column] = ["NOT_IN_EDUCATION", "POST_SECONDARY", "TERTIARY"]
        return load(frame)

    def entered():
        given = copy.deepcopy(homes[0])
        given[0][1]["current_education"] = "POST_SECONDARY"
        return build(2026, given)

    return {**standard(homes, 2026), "typed course": edited, "alone with course": entered}


def renumbered():
    homes = workers(2026)[::1]

    def second_only():
        frame = build(2026, *homes).to_input_dataframe()
        frame = frame[frame["person_id__2026"] == 2].copy().reset_index(drop=True)
        for name in frame:
            if name.split("__")[0] in (
                "person_id", "person_benunit_id", "person_household_id",
                "benunit_id", "household_id",
            ):
                frame[name] = 1
        return load(frame)

    return {
        **standard(homes, 2026),
        "second alone": lambda: build(2026, homes[1]),
        "second, numbered 1": second_only,
    }


def reset():
    both = lambda value: {2018: value, 2019: value}
    saver = lambda unused: (
        [
            dict(
                age=both(45),
                employment_income=both(100_000),
                personal_pension_contributions=both(70_000),
                unused_pension_annual_allowance=unused,
            )
        ],
        {},
        dict(region=both("LONDON")),
    )
    homes = [saver({2019: 40_000}), saver(both(40_000))]

    def after():
        dataset = load(build(2018, *homes).to_input_dataframe()).dataset
        dataset.reset_uprating()
        return load(dataset)

    return {**standard(homes, 2018), "after reset": after}


def grant():
    both = lambda value: {2025: value, 2026: value}
    mother = lambda when: (
        [dict(age=both(30), ssmg_reported={when: 500})],
        {},
        dict(region=both("LONDON")),
    )
    return standard([mother(2025), mother(2026)], 2025)


NET = "household_net_income"
CASES = {
    "1a HB": (
        lambda: takeup({"would_claim_housing_benefit": True}),
        ["would_claim_housing_benefit", "housing_benefit", NET], 2026,
    ),
    "1b CTR": (
        lambda: takeup({"would_claim_council_tax_reduction": True}),
        ["would_claim_council_tax_reduction", "council_tax_reduction", NET], 2026,
    ),
    "1c total": (
        lambda: takeup({}, {"household_benefits": 0}),
        ["housing_benefit", "household_benefits", NET], 2026,
    ),
    "2a course cut": (course_cut, ["current_education", "child_benefit", NET], 2026),
    "2b plain cut": (
        plain_cut, ["care_hours", "rent", "private_pension_income", "income_tax"], 2026,
    ),
    "3a typed frame": (typed_in_frame, ["self_employment_income", "income_tax", NET], 2026),
    "3b typed copy": (typed_in_copy, ["self_employment_income", "income_tax", NET], 2025),
    "3c typed course": (course_typed, ["current_education", "child_benefit", NET], 2026),
    "4 renumbered": (renumbered, ["self_employment_income", "income_tax", NET], 2026),
    "5 reset": (
        reset,
        ["unused_pension_annual_allowance", "pension_annual_allowance", "pension_annual_allowance_chargeable_amount"], 2019,
    ),
    "6 grant": (grant, ["ssmg_reported", "ssmg", NET], 2026),
}


@pytest.mark.parametrize("case", ["2a course cut"])
def test_exports(case):
    ways, names, year = CASES[case]
    lines = [f"DIAG {case} {year} {' ; '.join(names)}"]
    for way, make in ways().items():
        part = f" | {way}: {read(make, names, year)}"
        if len(lines) == 1 or len(lines[-1]) + len(part) > 340:
            lines.append(f"DIAG {case}")
        lines[-1] += part
    raise AssertionError("\n" + "\n".join(lines))
