"""2026–27 London payroll reports where the means test omits a relief."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "council, pay, withheld, hours, loss, relative, fact, main, control",
    [
        ("WESTMINSTER", 14570, 300, 35, 0, None, {}, 338.48, 548.32),
        ("WESTMINSTER", 17570, 600, 25, 0, 40, {}, 474.32, 498.32),
        ("WESTMINSTER", 14000, 785, 25, -950, None, {}, 610.56, 572.36),
        ("MERTON", 22570, 1500, 20, 0, 5, {"childcare_expenses": 9100}, 538.27, 438.27),
        (
            "KINGSTON_UPON_THAMES",
            16000,
            100,
            35,
            0,
            None,
            {
                "pip_dl_category": "STANDARD",
                "is_disabled_for_benefits": True,
                "uc_limited_capability_for_WRA": False,
            },
            1879.76,
            245.20,
        ),
        (
            "MERTON",
            16000,
            100,
            35,
            0,
            None,
            {"uc_limited_capability_for_WRA": True},
            362.40,
            245.20,
        ),
    ],
)
@pytest.mark.parametrize("protected", [True, False])
def test_missing_relief_keeps_estimate(
    council, pay, withheld, hours, loss, relative, fact, main, control, protected
):
    # Merton supplies the Westminster controls with Schedule 7 in force.
    if not protected:
        fact = {}
        if council == "WESTMINSTER":
            council = "MERTON"
    people = {
        "worker": {
            "age": 40,
            "employment_income": pay,
            "employment_income_tax_paid": withheld,
            "weekly_hours": hours,
            "self_employment_income": loss,
        }
    }
    if relative:
        people["relative"] = {"age": relative}
    people["relative" if relative == 5 else "worker"].update(fact)
    sim = situation(council, people, [list(people)])
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        main if protected else control, abs=0.01
    )


def situation(council, people, families):
    return Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                str(i): {
                    "members": members,
                    "is_married": {2026: False},
                    "would_claim_uc": {2026: False},
                    "would_claim_council_tax_reduction": {2026: True},
                }
                for i, members in enumerate(families)
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {2026: "LONDON"},
                    "local_authority": {2026: council},
                    "council_tax": {2026: 2146.76},
                }
            },
        }
    )


@pytest.mark.parametrize("separate", [True, False])
@pytest.mark.parametrize(
    "fact",
    [
        {"pip_dl": 4000},
        {"uc_limited_capability_for_WRA": True},
        {"childcare_expenses": 1},
    ],
)
def test_only_own_family_blocks_report(separate, fact):
    people = {
        "worker": {
            "age": 40,
            "employment_income": 8000,
            "employment_income_tax_paid": 500,
        },
        "adult": {"age": 38, **fact},
    }
    families = [["worker"], ["adult"]] if separate else [list(people)]
    sim = situation("KINGSTON_UPON_THAMES", people, families)
    # No estimated tax below the personal allowance.
    assert sim.calculate("council_tax_reduction_tax_deduction", 2026)[
        0
    ] == pytest.approx(500 if separate else 0, abs=0.01)


@pytest.mark.parametrize(
    "assessment, expected", [(None, 655.08), (False, 426.28), (True, 655.08)]
)
def test_another_familys_assessment_does_not_override_disability_default(
    assessment, expected
):
    # The £1,144 estimated tax matches the missing £22 x 52 enhanced premium.
    # Pay less £457.60 NI and £1,929.20 disregards, against £7,300.80
    # plus the premium, leaves £7,458.40 excess. An explicit negative
    # assessment removes the premium and the £1,144 estimate.
    worker = {
        "age": 40,
        "weekly_hours": 35,
        "employment_income": 18290,
        "employment_income_tax_paid": 0,
        "is_disabled_for_benefits": True,
    }
    if assessment is not None:
        worker["uc_limited_capability_for_WRA"] = assessment
    sim = Simulation(
        situation={
            "people": {
                "worker": {k: {2026: v} for k, v in worker.items()},
                "other": {
                    "age": {2026: 45},
                    "uc_limited_capability_for_WRA": {2026: True},
                },
            },
            "benunits": {
                name: {
                    "members": [name],
                    "would_claim_uc": {2026: False},
                    "would_claim_council_tax_reduction": {2026: True},
                }
                for name in ("worker", "other")
            },
            "households": {
                name: {
                    "members": [name],
                    "region": {2026: "LONDON"},
                    "local_authority": {2026: "MERTON"},
                    "council_tax": {2026: 2146.76},
                }
                for name in ("worker", "other")
            },
        }
    )
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )
    if assessment is None:
        sim.set_input("uc_limited_capability_for_WRA", 2026, [False, True])
        sim.delete_arrays("council_tax_reduction_tax_deduction", 2026)
        assert sim.calculate("council_tax_reduction_tax_deduction", 2026)[
            0
        ] == pytest.approx(457.60, abs=0.01)
