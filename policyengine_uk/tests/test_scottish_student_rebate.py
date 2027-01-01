"""Scottish student households under SSI 2012/303 and SSI 2021/249."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

STUDENT = {"in_HE": True, "is_in_full_time_education": True}
PLACED = {
    "age": 6,
    "is_looked_after_by_local_authority": True,
    "scottish_council_tax_reduction_child_placement": "FOSTER_CARER",
}


def household(
    year,
    *others,
    foster=False,
    uc=0,
    bill=1200,
    income=25000,
    band="D",
    relevant=False,
    other_uc=0,
    credit=0,
    grandchild=None,
):
    def facts(**values):
        return {key: {str(year): value} for key, value in values.items()}

    people = {
        "owner": facts(
            age=40 if foster else 45,
            **STUDENT,
            council_tax_reduction_liable_person=True,
            is_relevant_person_for_council_tax_exemption=relevant,
        )
    }
    if foster:
        people["partner"] = facts(age=39, **STUDENT)
        people["child"] = facts(**PLACED)
    units = {
        "claim": {
            "members": list(people),
            **facts(
                would_claim_uc=False,
                council_tax_reduction_working_age_applicable_income=income,
            ),
        }
    }
    for index, resident in enumerate(others):
        key = str(index)
        people[key] = facts(
            council_tax_reduction_liable_person=False, **({"age": 24} | resident)
        )
        units[key] = {
            "members": [key],
            **facts(
                would_claim_uc=False,
                universal_credit=uc if not index else other_uc,
                pension_credit=credit if not index else 0,
            ),
        }
    if grandchild:
        people["grandchild"] = facts(**grandchild)
        units["0"]["members"].append("grandchild")
    home = {
        "members": list(people),
        **facts(region="SCOTLAND", council_tax=bill, council_tax_band=band),
    }
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": {"h": home}}
    )
    return tuple(
        sim.calculate(name, year)[0]
        for name in ("council_tax_reduction", "household_energy_payment")
    )


def test_student_lodger():
    # Reg 13(8) ignores this lodger. Schedule 2 gives 2350 / .75 x .15.
    lodger = {"age": 22, **STUDENT, "pays_rent_to_householder": True}
    assert household(2026, {}, lodger, bill=2350, income=16640, band="G") == (
        470.0000,
        100.0000,
    )


@pytest.mark.parametrize(
    "year,expected", [(2015, 1200.0000), (2021, 1200.0000), (2022, 0.0000)]
)
def test_placed_child(year, expected):
    # Reg 10 responsibility survives reg 11 until reg 7(8) takes effect.
    assert household(year, foster=True, income=0)[0] == expected


@pytest.mark.parametrize(
    "student",
    [
        {"age": 20, "in_FE": True, "is_in_full_time_education": True},
        STUDENT | {"is_blind": True},
        STUDENT | {"limited_capability_for_work_for_196_days": True},
    ],
)
def test_excepted_student(student):
    # Reg 20 excepts the other student. Schedule 2 gives 1200 / .75 x .25.
    assert household(2026, {}, student, uc=3000)[0] == 400.0000


@pytest.mark.parametrize(
    "grandchild,income",
    [({"age": 3}, 25000), ({"age": 17, "is_in_full_time_education": True}, 0)],
)
def test_second_adults_child(grandchild, income):
    # The child would remain without the daughter, and isn't a student whom
    # reg 20(2) excludes. Schedule 2 gives 1200 / .75 x .25.
    daughter = {"age": 36}
    award = household(2026, daughter, uc=3000, income=income, grandchild=grandchild)
    assert award[0] == 400.0000


def test_discounted_bill():
    # Schedule 2 para 4 restores 1762.50 / .75 = 2350 before applying 15%.
    assert (
        household(2026, {}, relevant=True, income=10575.60, bill=1762.50)[0] == 352.5000
    )


def test_student_with_own_uc():
    # A second student's own award prevents 100%. 1200 / .75 x .25 = 400.
    assert household(2026, {}, STUDENT, uc=3000, other_uc=2000)[0] == 400.0000


def test_earlier_supported_adult():
    # SSI 2012/303 Schedule 2. An excepted student leaves 1200 / .75 x .25.
    young = {"age": 20, "in_FE": True, "is_in_full_time_education": True}
    assert household(2021, {"age": 75}, young, credit=3000)[0] == 400.0000


def test_ordinary_student_leaves_full_rebate():
    # The full rebate uses the bill after discount.
    assert household(2026, {}, STUDENT, uc=3000)[0] == 1200.0000
