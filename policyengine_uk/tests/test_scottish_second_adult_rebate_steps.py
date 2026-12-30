"""Scottish working-age CTR, regulation 20 and Schedule 2."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DISREGARD = {"has_other_council_tax_discount_disregard": True}
LODGER = {"age": 28, "pays_rent_to_householder": True}


def home(
    *others,
    student=None,
    income=25000,
    bill=2350,
    band="D",
    uc=0,
    couple=False,
    year=2026,
    pension_credit=0,
):
    def inputs(facts):
        return {key: {str(year): value} for key, value in facts.items()}

    people = {
        "student": inputs(
            {
                "age": 45,
                "in_HE": True,
                "is_in_full_time_education": True,
                "is_claimant_or_partner": True,
                "council_tax_reduction_liable_person": True,
            }
            | (student or {})
        )
    }
    units = {"claim": {"members": ["student"], **inputs({"would_claim_uc": False})}}
    if income is not None:
        units["claim"].update(
            inputs({"council_tax_reduction_working_age_applicable_income": income})
        )
    for i, facts in enumerate(others):
        name = f"resident{i}"
        people[name] = inputs(
            {
                "age": 24,
                "is_claimant_or_partner": True,
                "council_tax_reduction_liable_person": False,
            }
            | facts
        )
        if i and couple:
            units["resident0"]["members"].append(name)
        else:
            units[name] = {
                "members": [name],
                **inputs(
                    {
                        "would_claim_uc": False,
                        "universal_credit": uc if not i else 0,
                        "pension_credit": pension_credit if not i else 0,
                    }
                ),
            }
    dwelling = {
        "members": list(people),
        **inputs({"region": "SCOTLAND", "council_tax": bill, "council_tax_band": band}),
    }
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": {"h": dwelling}}
    )
    return sim.calculate("council_tax_reduction", year)[0]


@pytest.mark.parametrize("year", [2015, 2026])
@pytest.mark.parametrize("ignored", [False, True])
def test_lodger(year, ignored):
    # Reg 13(7)-(8), formerly 14(6)-(7). If disregarded, 2350 / .75 x .15 = 470.
    lodger = LODGER | (DISREGARD if ignored else {})
    assert home({}, lodger, year=year) == (470.0000 if ignored else 0)


@pytest.mark.parametrize(
    "resident,expected",
    [
        ({"age": 30, "employment_income": 12000}, 367.50),
        ({"age": 30, "employment_income": 20000}, 0),
        ({"age": 40} | DISREGARD, np.float32(2450 / 3)),
        (LODGER, 0),
    ],
)
def test_supported_daughter(resident, expected):
    # Ignore the daughter's UC. £12,000 < 52 x £282, £20,000 >= 52 x £383.
    # A disregarded brother prevents 100%. 2450 / .75 x .25 = 816.6667.
    uc = 3000 if resident.get("age") == 40 else 8400
    assert home({}, resident, uc=uc, bill=2450, band="H", income=16640) == expected


@pytest.mark.parametrize("couple,expected", [(True, 0), (False, 240.0000)])
def test_disregarded_partner(couple, expected):
    # Para 3 includes the £22,000 only for a couple. Otherwise 1200 / .75 x .15 = 240.
    wife = {"age": 26, "employment_income": 22000} | DISREGARD
    assert home({"age": 26}, wife, couple=couple, bill=1200) == expected


@pytest.mark.parametrize("group", ["support", "work_related"])
@pytest.mark.parametrize("assessment,bill,expected", [(0, 3000, 3000), (13, 2400, 0)])
def test_assessed_esa(group, assessment, bill, expected):
    # A full year after assessment establishes the spell for annual CTR.
    facts = {
        "age": 35,
        "esa_contrib_use_assessed_award": True,
        "esa_contrib_assessed_conditions_met": True,
        "esa_contrib_assessed_assessment_phase_weeks": assessment,
        f"esa_contrib_assessed_{group}_group_weeks": 52 - assessment,
    }
    assert home(LODGER, student=facts, bill=bill, band="G", income=None) == expected


@pytest.mark.parametrize("days", [195, 196])
def test_spell(days):
    facts = {"limited_capability_for_work_for_196_days": days >= 196}
    assert home(student=facts, income=0) == (2350 if days == 196 else 0)


@pytest.mark.parametrize("age,expected", [(19, 0), (21, 3000), (22, 0)])
def test_unknown_start(age, expected):
    course = (
        {"current_education": "TERTIARY", "is_in_approved_training": True}
        if age == 19
        else {"in_FE": True}
    )
    facts = {"age": age, "in_HE": False} | course
    assert home(student=facts, bill=3000, income=0) == expected


@pytest.mark.parametrize(
    "year,lower,upper",
    [
        (2015, 186, 242),
        (2016, 191, 249),
        (2017, 196, 255),
        (2018, 200, 261),
        (2019, 205, 268),
        (2020, 209, 273),
        (2021, 209, 273),
        (2022, 224, 292),
        (2023, 237, 308),
        (2024, 256, 333),
        (2025, 269, 365),
        (2026, 282, 383),
        (2027, 282, 383),
        (2028, 282, 383),
        (2029, 282, 383),
        (2030, 282, 383),
    ],
)
@pytest.mark.parametrize("penny", [-1, 0, 1])
def test_weekly_steps(year, lower, upper, penny):
    # Schedule 2 para 1(b). At either limit the lower rate already applies.
    # Para 4 restores 1200 / .75 = 1600. At 15% this gives 240, at 7.5% 120.
    for limit, below, at in [(lower, 240.0000, 120.0000), (upper, 120.0000, 0)]:
        # Enter gross income directly so earnings responses cannot move it.
        gross = (100 * limit + penny) * 52 / 100
        adult = {"council_tax_reduction_non_dep_gross_income": gross}
        assert home(adult, year=year, bill=1200) == (below if penny < 0 else at)


@pytest.mark.parametrize(
    "second,expected",
    # Only the disregarded occupant leaves one counted adult. 1200 / .75 x .25 = 400.
    [(None, 1200), (DISREGARD, 400.0000), ({"employment_income": 1000}, 180)],
)
def test_other_occupant(second, expected):
    residents = [{}] if second is None else [{}, second]
    assert home(*residents, bill=1200, uc=3000) == expected


@pytest.mark.parametrize("earnings,expected", [(0, 1200), (12000, 90)])
def test_joint_uc(earnings, expected):
    # With earnings, count the joint award once. £16,000 gives 7.5%.
    assert (
        home({}, {"employment_income": earnings}, bill=1200, uc=4000, couple=True)
        == expected
    )


@pytest.mark.parametrize("year", [2015, 2026])
@pytest.mark.parametrize("credit,expected", [(0, 0), (1000, 352.50)])
def test_pension_credit(year, credit, expected):
    # £14,000 plus £8,000 exceeds both upper limits. Only £8,000 counts
    # when the pensioner receives Pension Credit.
    pensioner = {"age": 75, "council_tax_reduction_non_dep_gross_income": 14000}
    worker = {"council_tax_reduction_non_dep_gross_income": 8000}
    assert home(pensioner, worker, pension_credit=credit, year=year) == expected


@pytest.mark.parametrize("couple,expected", [(True, 0), (False, 470.0000)])
def test_student_with_income(couple, expected):
    # Outside a couple the student's income is ignored. 2350 / .75 x .15 = 470.
    student = {
        "in_HE": True,
        "is_in_full_time_education": True,
        "employment_income": 24000,
    }
    assert home({}, student, couple=couple) == expected


@pytest.mark.parametrize("age", [18, 19])
@pytest.mark.parametrize("further,expected", [(True, 1200), (False, 0)])
def test_course_level(age, further, expected):
    facts = {"age": age, "in_HE": False, "in_FE": further}
    assert home(student=facts, bill=1200, income=0) == expected


@pytest.mark.parametrize("liable,expected", [(False, 0), (True, 1200)])
def test_partners_spell(liable, expected):
    from policyengine_uk.tests.test_scottish_student_ctr import award

    # The 17-year-old cannot apply. An adult liable partner can.
    partner = {
        "age": 25 if liable else 17,
        "council_tax_reduction_liable_person": liable,
        "limited_capability_for_work_for_196_days": True,
    }
    student = {"council_tax_reduction_liable_person": True}
    assert award(student=student, partner=partner) == expected


@pytest.mark.parametrize("year,expected", [(2021, 180), (2022, 1200)])
def test_joint_benefit_cutover(year, expected):
    assert home({}, {}, year=year, bill=1200, uc=4000, couple=True) == expected
