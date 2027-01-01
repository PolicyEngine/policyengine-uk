"""SSI 2023/16 regs 4 and 9. Each qualifying award pays once in November."""

import numpy as np
import pytest

from policyengine_uk import Simulation


def payments(year, homes):
    situation = {"people": {}, "benunits": {}, "households": {}}

    def dated(values):
        return {key: {year: value} for key, value in values.items()}

    for i, (people, family, _) in enumerate(homes):
        members = [f"p{i}_{j}" for j in range(len(people))]
        situation["people"].update(zip(members, map(dated, people)))
        situation["benunits"][f"b{i}"] = {"members": members, **dated(family)}
        situation["households"][f"h{i}"] = {
            "members": members,
            "region": {year: "SCOTLAND"},
        }
    return Simulation(situation=situation).calculate("winter_heating_payment", year)


SUPPORT = {"esa_includes_support_component": True}
ADULT = {"age": 45, **SUPPORT}
ENDED = {"esa_income_reported": 3000, "esa_income_report_closed": True}
NO_UC = {"would_claim_uc": False}
AWARD = {"esa_income": 4000}
REPORT = {"esa_income_reported": 2000, **SUPPORT}


def cases(year):
    if year == 2023:
        # Calculated positive UC still closes the award by default.
        return [
            ([ADULT], AWARD, 0.0000),
            ([ADULT], {**AWARD, "universal_credit": 0}, 55.0500),
        ]
    homes = [
        ([{**ADULT, "esa_income_report_closed": False}], AWARD, 59.7500),
        ([ADULT], AWARD, 0.0000),
        (
            [{**ADULT, "esa_income_report_closed": True}],
            {"esa_income": 1600, **NO_UC},
            0.0000,
        ),
        ([ADULT], {"esa_income": 1600, **NO_UC}, 59.7500),
        # Two reports without an explicit couple marker imply parent and child.
        ([{"age": 60, **REPORT}, {"age": 38, **REPORT}], NO_UC, 119.5000),
        (
            [
                {"age": age, **REPORT, "is_claimant_or_partner": True}
                for age in (60, 38)
            ],
            NO_UC,
            59.7500,
        ),
        # The family group entry cannot describe an independent claimant.
        (
            [
                {"age": 52},
                {"age": 49},
                {
                    "age": 25,
                    "esa_income_reported": 3000,
                    "esa_includes_support_component": False,
                },
            ],
            {"winter_heating_payment_esa_work_related_activity_group": True},
            0.0000,
        ),
    ]
    for in_week in (True, False):
        homes.append(
            (
                [
                    {"age": 54},
                    {"age": 51},
                    {
                        "age": 31,
                        "esa_income_reported": 3200,
                        "esa_includes_support_component": in_week,
                    },
                ],
                NO_UC,
                59.7500 if in_week else 0.0000,
            )
        )
    # An equal family amount is the ended report. A different amount
    # belongs to the remaining payee, whichever partner is elder.
    for elder, younger in ((ENDED, SUPPORT), (SUPPORT, ENDED)):
        for amount in (2999.99, 3000, 3000.01, 4000):
            homes.append(
                (
                    [{"age": 48, **elder}, {"age": 46, **younger}],
                    {"esa_income": amount, **NO_UC},
                    0.0000 if amount == 3000 else 59.7500,
                )
            )
    return homes


@pytest.mark.parametrize("year", [2023, 2025])
@pytest.mark.parametrize("reverse", [False, True])
def test_ended_awards_beside_unrelated_households(year, reverse):
    empty = ([{"age": 45}], {}, 0.0000)
    homes = [home for case in cases(year) for home in (case, empty)]
    if reverse:
        homes.reverse()
    expected = np.array([amount for _, _, amount in homes], dtype=np.float32)
    np.testing.assert_array_equal(payments(year, homes), expected)
