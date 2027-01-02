"""Hospital deeming under SI 2006/214 Sch 3 para 6 and SI 2012/2885 Sch 2 para 6."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_hospital_carer_order import (
    CARER,
    CARER_STOPPED,
    KIND,
    PREMIUM,
)

HB = "housing_benefit_severe_disability_premium"
CARED = "is_cared_for_by_carer_benefit_recipient"


def homes(year, reverse, *, child=False, gap=0, both=False, override=None):
    people, units, households = {}, {}, {}
    for prefix in ("a", "b"):
        paid = {"attendance_allowance": 2860, "state_pension": 16000}
        first = [
            {**paid, "age": 80, CARER_STOPPED: True},
            {**paid, "age": 78, KIND: "NOT_STATED"},
        ]
        families = [first]
        if child:
            first.append(
                {"age": 13, "dla_sc_category": "MIDDLE", KIND: "CARERS_ALLOWANCE"}
            )
        else:
            families.append(
                [
                    {**paid, "age": 80 - gap, CARER_STOPPED: both},
                    {**paid, "age": 78},
                ]
            )
        families.append(
            [CARER] if prefix == "a" else [{**CARER, "carers_allowance": 0}]
        )
        members = {}
        for i, family in enumerate(families):
            names = []
            for j, facts in enumerate(family):
                name = f"{prefix}{i}{j}"
                names.append(name)
                members[name] = {key: {year: value} for key, value in facts.items()}
                if override is not None:
                    members[name][CARED] = {year: override and i == 0 and j == 1}
            units[f"{prefix}{i}"] = {"members": names}
        if reverse:
            members = dict(reversed(members.items()))
        people.update(members)
        households[prefix] = {
            "members": list(members),
            "country": {year: "ENGLAND"},
            "region": {year: "LONDON"},
            "rent": {year: 10400},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "council_tax": {year: 3000},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": households}
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_child_has_the_resident_carer(reverse):
    sim = homes(2019, reverse, child=True)
    # One stopped carer, no current carer for either adult. £65.85 x 52.
    for name in (HB, PREMIUM):
        assert sim.calculate(name, 2019)[::2] == pytest.approx(
            [3424.2000, 3424.2000], abs=0.001
        )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("gap,both", [(0.25 / 365, False), (0, True), (0, False)])
def test_two_couples_share_one_resident(reverse, gap, both):
    sim = homes(2026, reverse, gap=gap, both=both)
    # £86.05 x 52 per partner without a carer. The first couple in age
    # order (entry order for a tie) uses the only current award.
    second_first = reverse and gap == 0
    rates = [int(second_first), 2 - both - second_first, 1, 2 - both]
    for name in (HB, PREMIUM):
        amounts = sim.calculate(name, 2026)[[0, 1, 3, 4]]
        assert amounts == pytest.approx([4474.6000 * n for n in rates], abs=0.001)


@pytest.mark.parametrize("override", [False, True])
def test_direct_answer_wins(override):
    sim = homes(2026, False, override=override, child=True)
    for name in (HB, PREMIUM):
        assert sim.calculate(name, 2026)[0] == pytest.approx(
            0.0000 if override else 4474.6000, abs=0.001
        )
