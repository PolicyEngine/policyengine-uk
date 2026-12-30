import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_pension_credit_housing_deductions import home

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

LINKED = "hospital_linked_stays_exceed_52_weeks"
CONTINUOUS = "is_hospital_patient_for_over_52_weeks"


@pytest.mark.parametrize("patient", [LINKED, CONTINUOUS])
@pytest.mark.parametrize("rent", [100, 10])
def test_shared_owner_patient(patient, rent):
    sim = home({"age": 45, patient: True}, rent=rent, cost=30)
    # Schedule II 14(7)(e) applies even when HB makes no deduction.
    # Full rent and (£238 guarantee - £200 pension + £30 costs) x 52.
    assert sim.calculate("housing_benefit", 2026)[0] == rent * 52
    assert sim.calculate("pension_credit", 2026)[0] == 3536.0000


def temporary_home(linked, couple=False, council="MAIDSTONE"):
    people = {
        "parent": {"age": {2026: 54}, "is_household_head": {2026: True}},
        "son": {
            "age": {2026: 33},
            "current_education": {2026: "NOT_IN_EDUCATION"},
            LINKED: {2026: linked},
        },
    }
    if couple:
        people["partner"] = dict(people["son"])
        for person in people.values():
            person["is_claimant_or_partner"] = {2026: True}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "parent_unit": {
                    "members": ["parent"],
                    "would_claim_housing_benefit": {2026: True},
                    "in_specified_or_temporary_accommodation": {2026: True},
                },
                "son_unit": {
                    "members": list(people)[1:],
                    "claims_all_entitled_benefits": {2026: False},
                    "would_claim_uc": {2026: False},
                },
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {
                        2026: "SOUTH_EAST"
                        if council in ("MAIDSTONE", "OXFORD")
                        else "LONDON"
                    },
                    "local_authority": {2026: council},
                    "brma": {2026: "MAIDSTONE"},
                    "tenure_type": {2026: "RENT_PRIVATELY"},
                    "rent": {2026: 6240},
                    "council_tax": {2026: 1820},
                }
            },
        }
    )


@pytest.mark.parametrize(
    "weeks,couple",
    [
        (4, False),  # C: day 365 on 11 August, home 8 September.
        (1, False),  # D: home 7 April, next admission after a long gap.
        (0, False),  # E: always home before the next benefit week.
        (26, True),  # Alternating absences. One partner always at home.
        (52, False),  # Already past day 364, away all year.
    ],
)
def test_annual_exemption(weeks, couple):
    # With 26 weeks or fewer the entry is false, a control that repeats main.
    linked = weeks > 26
    sim = temporary_home(linked, couple)
    # Regs 74 and 79. Annual approximation charges either 52 x £20.40
    # or nothing. For partners the higher deduction applies.
    deduction = 0.0000 if linked else 1060.8000
    deductions = sim.calculate("housing_benefit_non_dep_deductions", 2026)
    assert deductions[0] == pytest.approx(deduction, abs=0.001)
    assert sim.calculate("housing_benefit", 2026)[0] == pytest.approx(
        6240 - deduction, abs=0.001
    )


def test_oxford_short_stays():
    # Footnote 16 excludes four-night stays. £5.20 x 52.
    sim = temporary_home(False, council="OXFORD")
    assert sim.calculate("oxford_council_tax_reduction_non_dep_deductions", 2026)[
        0
    ] == pytest.approx(270.4000, abs=0.001)


def test_hospital_input_guidance():
    variables = temporary_home(False).tax_benefit_system.variables
    guidance = variables[LINKED].documentation
    assert "more than half of the benefit weeks" in guidance
    assert "next benefit week" in guidance
    assert "26 weeks" in guidance
    assert "Oxford" in guidance and "substantial" in guidance
    assert "holds for each of them" in guidance
    assert "when both partners are exempt" in guidance
    assert "English and Scottish pensioner" in guidance
    assert LINKED in variables[CONTINUOUS].documentation
    assert "less than half of what the model takes" in guidance


@pytest.mark.parametrize(
    "weeks,weekly,hours,due",
    [
        (15, 208, 16, 46.85),  # Works after 37 exempt weeks.
        (24, 520, 39, 119.85),  # Works after 28 exempt weeks.
    ],
)
def test_guidance_for_work_after_the_return(weeks, weekly, hours, due):
    # Reg 74(1) and (2): the deduction due goes by the weeks at work. The model
    # goes by the year's average pay and hours.
    model = {}
    for linked in (False, True):
        sim = temporary_home(linked)
        sim.set_input("employment_income", 2026, [0, weeks * weekly])
        sim.set_input("weekly_hours", 2026, [0, weeks * hours / 52])
        model[linked] = sim.calculate("housing_benefit_non_dep_deductions", 2026)[0]
    # £20.40 for 4.6 hours a week, £46.85 for £240 and 18 hours.
    charged = {15: 20.40, 24: 46.85}[weeks] * 52
    assert model[False] == pytest.approx(charged, abs=0.01)
    assert model[True] == 0
    law = weeks * due
    # The text says false, and false is nearer.
    assert law >= charged / 2
    assert abs(model[False] - law) < abs(model[True] - law)


@pytest.mark.parametrize(
    "area,weekly",
    [("kingston_upon_thames", 5.6400), ("newham", 7.5400), ("oxford", 5.2000)],
)
@pytest.mark.parametrize("linked", [False, True])
def test_local_full_year_exemption(area, weekly, linked):
    sim = temporary_home(linked, council=area.upper())
    name = f"{area}_council_tax_reduction_non_dep_deductions"
    expected = 0.0000 if linked else weekly * 52
    assert sim.calculate(name, 2026)[0] == pytest.approx(expected, abs=0.001)
