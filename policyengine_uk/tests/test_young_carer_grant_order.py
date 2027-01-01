"""Young Carer Grant application order, SSI 2019/324 regs 4, 7, 10 and 12."""

import numpy as np
import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year, pair, third, amount, winners",
    [
        # May 2024, 2025 and 2026 precede the partners' June and July claims.
        (2026, [(16, 20100601), (16, 20100701)], (18, 20080501, 0), 405.1000, "c"),
        (
            2026,
            [(16, 20100601), (16, 20100701)],
            (18, 20080501, 20250501),
            405.1000,
            "c",
        ),
        # 7 April and 7 May precede 1 October. Both partners get reg 12's rate.
        (2025, [(16, 20090407), (16, 20090507)], (16, 20091001, 0), 390.2500, "ab"),
        # A May anniversary precedes the October estimate, even when reported.
        (2025, [(18, 0), (18, 0)], (17, 20080501, 20240501), 390.2500, "a"),
        (2025, [(18, 0), (18, 0)], (17, 20080501, 0), 390.2500, "a"),
        (2026, [(19, 0), (18, 0)], (18, 20080501, 0), 405.1000, "a"),
        # Age 19 qualifies from 16 November. A tie retains oldest-first.
        (2025, [(19, 0), (19, 0)], (15, 20091101, 0), 390.2500, "a"),
        (2025, [(19, 0), (19, 0)], (15, 20091115, 0), 390.2500, "a"),
        (2025, [(19, 0), (19, 0)], (15, 20091116, 0), 390.2500, "a"),
        (2025, [(19, 0), (19, 0)], (15, 20091117, 0), 390.2500, "ab"),
        # Everyone must wait until 21 October. The oldest wins the tie.
        (2019, [(17, 0), (17, 0)], (18, 20011001, 0), 300.0000, "c"),
    ],
)
def test_application_order(year, pair, third, amount, winners, reverse):
    # Outside the two-partner exception the model pays the oldest eligible
    # carer, breaking equal ages by entry order. "a" is the first listed.
    people = {}
    for name, (age, born, last) in zip(
        "abcd", [(*pair[reverse], 0), (*pair[not reverse], 0), third, (17, 0, 0)]
    ):
        people[name] = {
            "age": {year: age},
            "date_of_birth": {year: born},
            "young_carer_grant_last_application": {year: last},
            "care_hours": {year: 16},
            "is_claimant_or_partner": {year: True},
        }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "pair": {
                    "members": ["a", "b"],
                    "partners_care_for_same_severely_disabled_person": {year: False},
                },
                "third": {"members": ["c"]},
                "single": {"members": ["d"]},
            },
            "households": {
                "home": {"members": ["a", "b", "c"], "region": {year: "SCOTLAND"}},
                "next": {"members": ["d"], "region": {year: "SCOTLAND"}},
            },
        }
    )
    if reverse and winners == "a" and pair[0][0] > pair[1][0]:
        winners = "b"
    np.testing.assert_allclose(
        sim.calculate("young_carer_grant", year),
        [amount if name in winners + "d" else 0.0000 for name in people],
        atol=0.001,
        rtol=0,
    )
