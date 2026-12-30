"""Who brings a deduction from Pension Credit housing costs, clause by clause.

State Pension Credit Regulations 2002 (SI 2002/1792), Schedule II, paragraphs 1, 2
and 14. For each clause there is a made-up household that it is about and one just
outside it, worked out by hand.

Unless a case says otherwise it is 2026-27 and the owner is 70, single, with a State
Pension of £200 a week and eligible costs of £150 a week. Without a deduction the
award is 238 - 200 + 150 = £188.00. The couple are 74 and 72 with £150 each:
363.25 - 300 + 150 = £213.25. Amounts are weekly: the deduction and the award.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_listing_order import (
    households,
    simulate as simulate_tables,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

HEAD = {"is_household_head": True}
OWNER = {"age": 70, "state_pension": 200 * 52, **HEAD}
OLD_BROTHER = {"age": 72, "state_pension": 300 * 52}
PAYS = {"pays_rent_to_householder": True}
RELATIVE = {"householder_relationship": "CLOSE_RELATIVE"}
BOARD = 50 * 52
LEFT_SCHOOL = {"current_education": "NOT_IN_EDUCATION"}
PUPIL = {
    "age": 18,
    "current_education": "UPPER_SECONDARY",
    "is_in_full_time_education": True,
}
STARTED_AT = "age_started_or_accepted_current_education_or_training"
COLLEGE = {**PUPIL, "age": 19, "current_education": "POST_SECONDARY"}
STUDENT = {
    "age": 25,
    "current_education": "TERTIARY",
    "is_in_full_time_education": True,
}
WITH_WAGES = {"weekly_hours": 20, "employment_income": 300 * 52}
# Universal Credit for somebody who also earns
UC_AND_WAGES = {"universal_credit_reported": 520, "employment_income": 100 * 52}
HEAD_ONLY = "HOUSEHOLD_HEAD_FAMILY"
OTHERS_ONLY = "OTHER_JOINT_OCCUPIERS"


def claimant(cost=150, person=None, extra=None, **family):
    return (
        {"owner": {**OWNER, **(person or {})}, **(extra or {})},
        {
            "claims_all_entitled_benefits": True,
            "pension_credit_eligible_housing_costs": cost * 52,
            **family,
        },
    )


def couple(husband=None, wife=None, **extra):
    people = {
        "owner": {"age": 74, "state_pension": 150 * 52, **HEAD, **(husband or {})},
        "wife": {"age": 72, "state_pension": 150 * 52, **(wife or {})},
        **extra,
    }
    return people, claimant()[1]


def sister(cost, extra=None, **person):
    people = {"sister": {"age": 68, "state_pension": 200 * 52, **person}}
    return {**people, **(extra or {})}, claimant(cost)[1]


def family(first, second=None, name="a", **inputs):
    people = {name: first} if second is None else {name: first, f"{name}2": second}
    return people, {"claims_all_entitled_benefits": False, **inputs}


def friend(name="a", **person):
    return family({"age": 45, **person}, name=name)


def worker(earnings, hours=35, **person):
    return friend(weekly_hours=hours, employment_income=earnings * 52, **person)


def exception(value):
    return {"pension_credit_non_dependant_exception": value}


def simulate(families, year, **home):
    people, units = {}, {}
    for number, (members, inputs) in enumerate(families):
        people.update(members)
        units[f"family {number}"] = {
            "members": list(members),
            **{name: {year: value} for name, value in inputs.items()},
        }
    return Simulation(
        situation={
            "people": {
                person: {name: {year: value} for name, value in inputs.items()}
                for person, inputs in people.items()
            },
            "benunits": units,
            "households": {
                "flat": {
                    "members": list(people),
                    **{
                        name: {year: value}
                        for name, value in {
                            "tenure_type": "OWNED_OUTRIGHT",
                            **home,
                        }.items()
                    },
                }
            },
        }
    )


def deductions_and_awards(sim, year):
    costs = sim.calculate("pension_credit_eligible_housing_costs", year)
    addition = sim.calculate("housing_costs_minimum_guarantee_addition", year)
    award = sim.calculate("pension_credit", year)
    return (costs - addition) / 52, award / 52


@pytest.mark.parametrize(
    "course, full_time, weekly",
    [
        ("TERTIARY", False, 38),
        ("POST_SECONDARY", False, 38),
        ("TERTIARY", True, 78),
        ("NOT_IN_EDUCATION", None, 38),
        ("NOT_IN_EDUCATION", True, 38),
        ("TERTIARY", None, 78),
    ],
)
def test_student_attendance(course, full_time, weekly):
    # At £600 a week the £119.85 deduction exhausts the £40 costs
    # unless paragraph 14(7)(c) applies. The base award is £238 - £200.
    son = dict(
        age=39, employment_income=31_200, weekly_hours=35, current_education=course
    )
    if full_time is not None:
        son["is_in_full_time_education"] = full_time
    sim = simulate(
        [claimant(40, {"age": 72}), family(son, would_claim_uc=False)],
        2026,
        region="LONDON",
    )
    assert sim.calculate("pension_credit", 2026)[0] == weekly * 52


@pytest.mark.parametrize("cost, full_time", [(40, True), (150, False)])
def test_attendance_of_one_son_counts_for_both(cost, full_time):
    # Two sons on a course, with an entry for one alone. The package takes an entry
    # for one person as an entry for everyone (issue #3350), so the other son counts
    # as not studying. His £119.85, and the first son's if he studies part-time,
    # exhaust the costs: £238 - £200, as without costs. By law only a part-time son
    # brings a deduction: £78 with £40 of costs, and £38 + £150 - £119.85 = £68.15.
    son = dict(
        age=39, employment_income=31_200, weekly_hours=35, current_education="TERTIARY"
    )
    first = {**son, "is_in_full_time_education": full_time}
    sim = simulate(
        [
            claimant(cost, {"age": 72}),
            family(first, would_claim_uc=False),
            family(son, name="b", would_claim_uc=False),
        ],
        2026,
        region="LONDON",
    )
    assert sim.calculate("pension_credit", 2026)[0] == 38 * 52


# name: (families, the owner's deduction, the owner's award)
PARAGRAPH_1 = {
    # 1(5)(a) "a partner of the claimant"
    "5a partner": ([couple()], 0, 213.25),
    "5a partner, and a friend": ([couple(), friend()], 20.40, 192.85),
    "5a second wife": (
        [couple(second={"age": 71, **exception("ADDITIONAL_SPOUSE")})],
        0,
        213.25,
    ),
    "5a sister instead": (
        [couple(), family({"age": 71, "state_pension": 300 * 52})],
        20.40,
        192.85,
    ),
    "5a wife who isn't the partner, in a unit of her own": (
        [claimant(), family({"age": 60})],
        20.40,
        167.60,
    ),
    # 1(5)(a) "any person under the age of 20 for whom the claimant ... is
    # responsible". A child addition of £81.07 for the pupil.
    "5a grandson of 18 at school": ([claimant(extra={"a": PUPIL})], 0, 269.07),
    "5a son of 19 who has left school": (
        [claimant(extra={"a": {"age": 19, **LEFT_SCHOOL}})],
        0,
        188,
    ),
    "5a son of 20": (
        [claimant(extra={"a": {"age": 20, **LEFT_SCHOOL}})],
        20.40,
        167.60,
    ),
    "5a daughter of 25": ([claimant(extra={"a": {"age": 25}})], 20.40, 167.60),
    # 1(5)(b) and (c)
    "5b charity's carer": (
        [claimant(), friend(age=35, **exception("CHARITY_CARER"))],
        0,
        188,
    ),
    "5b carer not from a charity": ([claimant(), friend(age=35)], 20.40, 167.60),
    "5c charity's carer and husband": (
        [
            claimant(),
            family({"age": 35, **exception("CHARITY_CARER")}, {"age": 36}),
        ],
        0,
        188,
    ),
    "5c charity's carer and brother": (
        [
            claimant(),
            friend(age=35, **exception("CHARITY_CARER")),
            friend(name="b", age=40),
        ],
        20.40,
        167.60,
    ),
    # 1(6), opening words, and (a)
    "6 sister pays rent": ([claimant(), friend(**PAYS, **RELATIVE)], 20.40, 167.60),
    "6 nephew pays rent": (
        [claimant(), friend(**PAYS, householder_relationship="NOT_CLOSE_RELATIVE")],
        0,
        188,
    ),
    "6a lodger": ([claimant(), friend(**PAYS)], 0, 188),
    "6a no commercial basis": (
        [claimant(), friend(**PAYS, householder_rent_agreement_type="NON_COMMERCIAL")],
        20.40,
        167.60,
    ),
    # The same with the board entered as rent. householder_relationship says that
    # the householder gets it.
    "6 son's board entered as rent": (
        [claimant(), worker(700, personal_rent=BOARD, **RELATIVE)],
        131.45,
        56.55,
    ),
    "6 idle son's board entered as rent": (
        [claimant(), friend(personal_rent=BOARD, **RELATIVE)],
        20.40,
        167.60,
    ),
    "6 board entered as rent, the householder a parent": (
        [claimant(), friend(personal_rent=BOARD, householder_relationship="PARENT")],
        20.40,
        167.60,
    ),
    "6 son's board entered as the family's rent": (
        [claimant(), family({"age": 45, **RELATIVE}, benunit_rent=BOARD)],
        20.40,
        167.60,
    ),
    # £50 entered as paid by a boarder is also £15 of income for the owner.
    "6 son's board and an unpaid balance": (
        [
            claimant(),
            family(
                {"age": 45, "rent_paid_as_boarder": BOARD, **RELATIVE},
                benunit_rent=BOARD + 520,
            ),
        ],
        20.40,
        152.60,
    ),
    "6 son and his wife, the board on her": (
        [
            claimant(),
            family({"age": 45, **RELATIVE}, {"age": 44, "personal_rent": BOARD}),
        ],
        20.40,
        167.60,
    ),
    "6 son who pays board heads the household": (
        [
            claimant(person={"is_household_head": False}),
            friend(personal_rent=BOARD, **RELATIVE, **HEAD),
        ],
        20.40,
        167.60,
    ),
    "6 son who pays board, and his son of 22": (
        [
            claimant(person={"is_claimant_or_partner": True}),
            family(
                {
                    "age": 45,
                    "is_claimant_or_partner": True,
                    "personal_rent": BOARD,
                    **RELATIVE,
                },
                {"age": 22, **LEFT_SCHOOL},
            ),
        ],
        40.80,
        147.20,
    ),
    "6 lodger, and the owner's grown-up son in the lodger's family": (
        [
            claimant(person={"is_claimant_or_partner": True}),
            family(
                {"age": 45, "is_claimant_or_partner": True, "personal_rent": BOARD},
                {"age": 22, **LEFT_SCHOOL, **RELATIVE},
            ),
        ],
        20.40,
        167.60,
    ),
    "6a no commercial basis, and an unpaid balance": (
        [
            claimant(),
            family(
                {
                    "age": 45,
                    "rent_paid_as_boarder": BOARD,
                    "householder_rent_agreement_type": "NON_COMMERCIAL",
                },
                benunit_rent=BOARD + 520,
            ),
        ],
        20.40,
        152.60,
    ),
    "6a lodger with a commercial agreement, entered as rent": (
        [
            claimant(),
            friend(personal_rent=BOARD, householder_rent_agreement_type="COMMERCIAL"),
        ],
        0,
        188,
    ),
    "6a nephew's board entered as rent": (
        [
            claimant(),
            friend(personal_rent=BOARD, householder_relationship="NOT_CLOSE_RELATIVE"),
        ],
        0,
        188,
    ),
    # 1(6)(b) is empty: a resident landlord, who heads the household, counts.
    "6b resident landlord": (
        [claimant(person={"is_household_head": False}), friend(**HEAD)],
        20.40,
        167.60,
    ),
    # 1(6)(c)
    "6c lodger and son of 22": (
        [
            claimant(person={"is_claimant_or_partner": True}),
            family(
                {"age": 45, "is_claimant_or_partner": True, **PAYS},
                {"age": 22, **LEFT_SCHOOL},
            ),
        ],
        0,
        188,
    ),
    "6c lodger and wife, he alone entered as payer": (
        [
            claimant(),
            family({"age": 45, **PAYS}, {"age": 44, "pays_rent_to_householder": False}),
        ],
        0,
        188,
    ),
    "6c lodger's son of 26 in a unit of his own": (
        [
            claimant(),
            friend(**PAYS),
            friend(name="b", age=26, **exception("LODGER_HOUSEHOLD")),
        ],
        0,
        188,
    ),
    "6c someone else of 26 beside a lodger": (
        [claimant(), friend(**PAYS), friend(name="b", age=26)],
        20.40,
        167.60,
    ),
    "6c sister pays rent, and her son of 26": (
        [claimant(), friend(**PAYS, **RELATIVE), friend(name="b", age=26)],
        40.80,
        147.20,
    ),
    "6 a close relative in the lodger's household": (
        [
            claimant(),
            friend(**PAYS),
            friend(name="b", age=26, **RELATIVE, **exception("LODGER_HOUSEHOLD")),
        ],
        20.40,
        167.60,
    ),
    # 1(7)(a)(i) and (b)
    "7a friend who holds nothing": ([claimant(), friend()], 20.40, 167.60),
    "7a(i) brother who co-owns": (
        [claimant(), friend(age=62, **exception("CO_OWNER"))],
        0,
        188,
    ),
    "7a(i) brother who owns nothing": ([claimant(), friend(age=62)], 20.40, 167.60),
    "7b co-owner and wife": (
        [claimant(), family({"age": 62, **exception("CO_OWNER")}, {"age": 60})],
        0,
        188,
    ),
    # 1(7)(a)(ii) and (b)
    "7a(ii) joint tenant": (
        [claimant(), family({"age": 62}, liable_for_share_of_household_rent=True)],
        0,
        188,
    ),
    "7a(ii) joint tenant with a share entered": (
        [claimant(), family({"age": 62}, share_of_household_rent=0.5)],
        0,
        188,
    ),
    "7b joint tenant and wife": (
        [
            claimant(),
            family({"age": 62}, {"age": 60}, liable_for_share_of_household_rent=True),
        ],
        0,
        188,
    ),
    "7a(ii) working son who heads the household": (
        [
            claimant(person={"is_household_head": False}),
            worker(700, **HEAD),
        ],
        131.45,
        56.55,
    ),
    # 1(8): "separately liable to make payments ... to the landlord"
    "8 neighbour with a tenancy of his own": (
        [claimant(), friend(age=62, personal_rent=90 * 52)],
        0,
        188,
    ),
    "8 neighbour who pays nobody": ([claimant(), friend(age=62)], 20.40, 167.60),
}

PARAGRAPH_2 = {
    "2(1) 16 hours": ([claimant(), worker(700, 16)], 131.45, 56.55),
    "2(1) 15 hours": ([claimant(), worker(700, 15)], 20.40, 167.60),
    "2(6) Income Support": (
        [claimant(), worker(200, 16, income_support_reported=520)],
        20.40,
        167.60,
    ),
    "2(7) maternity leave": (
        [claimant(), worker(0, statutory_maternity_pay=194 * 52)],
        20.40,
        167.60,
    ),
    "2(7) paternity leave": (
        [claimant(), worker(300, statutory_paternity_pay=194)],
        20.40,
        167.60,
    ),
    "2(7) Maternity Allowance": (
        [claimant(), worker(0, maternity_allowance_reported=194 * 52)],
        20.40,
        167.60,
    ),
    "2(7) off sick": (
        [claimant(), worker(200, statutory_sick_pay=100 * 52)],
        20.40,
        167.60,
    ),
    "2(7) no leave": ([claimant(), worker(300)], 64.35, 123.65),
}

PARAGRAPH_14 = {
    "1 costs below the deduction": ([claimant(cost=15), friend()], 15, 38),
    "1b brother of 72 with a pension": (
        [claimant(), family(OLD_BROTHER)],
        20.40,
        167.60,
    ),
    "1b boy of 17": ([claimant(), friend(age=17)], 0, 188),
    "2a below 192": ([claimant(), worker(191.99)], 20.40, 167.60),
    "2b 192": ([claimant(), worker(192)], 46.85, 141.15),
    "2b below 279": ([claimant(), worker(278.99)], 46.85, 141.15),
    "2c 279": ([claimant(), worker(279)], 64.35, 123.65),
    "2c below 365": ([claimant(), worker(364.99)], 64.35, 123.65),
    "2d 365": ([claimant(), worker(365)], 105.20, 82.80),
    "2d below 485": ([claimant(), worker(484.99)], 105.20, 82.80),
    "2e 485": ([claimant(), worker(485)], 119.85, 68.15),
    "2e below 605": ([claimant(), worker(604.99)], 119.85, 68.15),
    "1a 605": ([claimant(), worker(605)], 131.45, 56.55),
    # 14(3) and (4)
    "3 couple, one works": (
        [
            claimant(),
            family(worker(700)[0]["a"], {"age": 44}),
        ],
        131.45,
        56.55,
    ),
    "3 brother and sister": (
        [claimant(), worker(700), friend(name="b")],
        150,
        38,
    ),
    "3 couple, he is on Pension Credit": (
        [
            claimant(),
            family({"age": 72, "pension_credit_reported": 520}, {"age": 71}),
        ],
        20.40,
        167.60,
    ),
    "4 couple, 190 and 100": (
        [
            claimant(),
            family(
                worker(190, 16)[0]["a"],
                {"age": 44, "employment_income": 100 * 52},
            ),
        ],
        64.35,
        123.65,
    ),
    "4 two friends, 190 and 100": (
        [claimant(), worker(190, 16), friend(name="b", employment_income=100 * 52)],
        40.80,
        147.20,
    ),
    # 14(5): a joint occupier whose costs aren't entered
    "5 the owner alone enters costs": (
        [claimant(75), family({"age": 68, **exception("CO_OWNER")}), friend("b")],
        20.40,
        92.60,
    ),
    # 14(6)
    "6a wife is blind": ([couple(wife={"is_blind": True}), friend()], 0, 213.25),
    "6a owner is blind": (
        [claimant(person={"is_blind": True}), worker(700)],
        0,
        188,
    ),
    "6a owner isn't blind": ([claimant(), worker(700)], 131.45, 56.55),
    "6a friend is blind": ([claimant(), friend(is_blind=True)], 20.40, 167.60),
    "6b(i) Attendance Allowance": (
        [claimant(person={"aa_category": "LOWER"}), friend()],
        0,
        188,
    ),
    "6b(i) Attendance Allowance for the friend": (
        [claimant(), friend(aa_category="HIGHER")],
        20.40,
        167.60,
    ),
    "6b(ii) DLA care": (
        [claimant(person={"dla_sc_category": "LOWER"}), friend()],
        0,
        188,
    ),
    "6b(ii) DLA mobility": (
        [claimant(person={"dla_m_category": "HIGHER"}), friend()],
        20.40,
        167.60,
    ),
    "6b(iii) PIP daily living": (
        [claimant(person={"pip_dl_category": "STANDARD"}), friend()],
        0,
        188,
    ),
    "6b(iii) PIP mobility": (
        [claimant(person={"pip_m_category": "STANDARD"}), friend()],
        20.40,
        167.60,
    ),
    "6b(iiia) ADP daily living": (
        [claimant(person={"adp_daily_living": 4_000}), friend()],
        0,
        188,
    ),
    "6b(iiia) ADP mobility": (
        [claimant(person={"adp_mobility": 4_000}), friend()],
        20.40,
        167.60,
    ),
    "6b(iv) Armed Forces Independence Payment": (
        [claimant(person={"armed_forces_independence_payment": 5_000}), friend()],
        0,
        188,
    ),
    # 14(7)(a) and (b)
    "7a home elsewhere": (
        [claimant(), friend(**exception("HOME_ELSEWHERE"))],
        0,
        188,
    ),
    "7b trainee with an allowance": (
        [claimant(), friend(age=20, **exception("YOUTH_TRAINING_ALLOWANCE"))],
        0,
        188,
    ),
    "7b apprentice": (
        [claimant(), worker(250, 30, age=20, **LEFT_SCHOOL)],
        46.85,
        141.15,
    ),
    # 14(7)(c)
    "7c student of 22 with a job": (
        [claimant(), worker(250, 20, age=22, in_HE=True)],
        0,
        188,
    ),
    "7c enrolled at 30, no more entered": (
        [claimant(), friend(age=30, current_education="TERTIARY")],
        0,
        188,
    ),
    "7c full-time course at 30, no more entered": (
        [claimant(), friend(age=30, is_in_full_time_education=True)],
        0,
        188,
    ),
    "7c student over pension age": (
        [claimant(), family({**OLD_BROTHER, "in_HE": True})],
        20.40,
        167.60,
    ),
    "7c daughter and her son of 18 at school": (
        [claimant(), family({"age": 45, "is_parent": True}, PUPIL)],
        40.80,
        147.20,
    ),
    # At 19 he is a pupil only if he started the course before that age.
    "7c daughter and her son of 19 at school since 17": (
        [
            claimant(),
            family(
                {"age": 45, "is_parent": True},
                {**PUPIL, "age": 19, STARTED_AT: 17},
            ),
        ],
        40.80,
        147.20,
    ),
    "7c daughter and her son of 19 at school, no start entered": (
        [claimant(), family({"age": 45, "is_parent": True}, {**PUPIL, "age": 19})],
        20.40,
        167.60,
    ),
    # No entry says that he is a pupil. The model's guess doesn't.
    "7c daughter and her son of 18, no more entered": (
        [claimant(), family({"age": 45, "is_parent": True}, {"age": 18})],
        20.40,
        167.60,
    ),
    # The definition is about his own age and course, so it is the same for a pupil
    # who heads a family or is somebody's partner.
    "7c pupil of 18 with no parent in the home": (
        [claimant(), family(PUPIL)],
        20.40,
        167.60,
    ),
    "7c at college since 17, now 19, alone": (
        [claimant(), family({**COLLEGE, STARTED_AT: 17})],
        20.40,
        167.60,
    ),
    "7c at college since 19, alone": (
        [claimant(), family({**COLLEGE, STARTED_AT: 19})],
        0,
        188,
    ),
    "7c student and partner of 18 at school": (
        [claimant(), family(STUDENT, PUPIL)],
        20.40,
        167.60,
    ),
    "7c student and partner of 18 at school with wages": (
        [claimant(), family(STUDENT, {**PUPIL, **WITH_WAGES})],
        64.35,
        123.65,
    ),
    "7c the same with costs of 40": (
        [claimant(40), family(STUDENT, {**PUPIL, **WITH_WAGES})],
        40,
        38,
    ),
    "7c student and partner of 18 at university with wages": (
        [claimant(), family(STUDENT, {**STUDENT, "age": 18, **WITH_WAGES})],
        0,
        188,
    ),
    "7c worker and partner of 18 at school": (
        [claimant(), family(worker(500, age=22, **LEFT_SCHOOL)[0]["a"], PUPIL)],
        119.85,
        68.15,
    ),
    # Someone with Universal Credit of their own is no qualifying young person. Under
    # 19 only advanced education counts, and from 19 any full-time course does.
    "7c pupil of 18 on Universal Credit with wages": (
        [claimant(), family({**PUPIL, **UC_AND_WAGES})],
        20.40,
        167.60,
    ),
    "7c pupil of 19 on Universal Credit with wages": (
        [claimant(), family({**COLLEGE, STARTED_AT: 17, **UC_AND_WAGES})],
        0,
        188,
    ),
    "7c trainee of 18 on Universal Credit with wages": (
        [
            claimant(),
            friend(
                age=18,
                is_in_approved_training=True,
                is_in_full_time_education=True,
                **UC_AND_WAGES,
            ),
        ],
        20.40,
        167.60,
    ),
    # Training outside a school, college or university is no course of study
    "7c trainee of 18 who isn't in education, with wages": (
        [
            claimant(),
            family(
                {
                    **LEFT_SCHOOL,
                    "age": 18,
                    "is_in_full_time_education": True,
                    **WITH_WAGES,
                }
            ),
        ],
        64.35,
        123.65,
    ),
    "7c full-time course of 18 with no level entered": (
        [
            claimant(),
            family({"age": 18, "is_in_full_time_education": True, **WITH_WAGES}),
        ],
        0,
        188,
    ),
    "7c apprentice of 18 entered as at college": (
        [
            claimant(),
            family({**COLLEGE, "age": 18, "is_apprentice": True, **WITH_WAGES}),
        ],
        64.35,
        123.65,
    ),
    "7c on a higher national certificate at 18": (
        [claimant(), family({**COLLEGE, "age": 18, "in_HE": True})],
        0,
        188,
    ),
    "7c left school and went to university this year": (
        [
            claimant(),
            family(
                {**STUDENT, "age": 18, "is_before_child_benefit_terminal_date": True}
            ),
        ],
        0,
        188,
    ),
    "7h pupil of 18 on Universal Credit": (
        [claimant(), family({**PUPIL, "universal_credit_reported": 520})],
        0,
        188,
    ),
    # 14(7)(d)
    "7d 24 on JSA": ([claimant(), friend(age=24, jsa_income_reported=520)], 0, 188),
    "7d 24 on JSA, in the owner's family": (
        [claimant(extra={"a": {"age": 24, "jsa_income_reported": 520}})],
        0,
        188,
    ),
    "7d 25 on JSA": (
        [claimant(), friend(age=25, jsa_income_reported=520)],
        20.40,
        167.60,
    ),
    # 14(7)(dd): test_shared_owner has a calculated claim.
    "7dd owner reports Housing Benefit": (
        [claimant(person={"housing_benefit_reported": 520}), friend()],
        0,
        188,
    ),
    # 14(7)(f)
    "7f brother on Pension Credit": (
        [claimant(), family({"age": 72, "pension_credit_reported": 520})],
        0,
        188,
    ),
    # 14(7)(h) and (9)
    "7h 24 on Universal Credit": (
        [claimant(), friend(age=24, universal_credit_reported=520)],
        0,
        188,
    ),
    "7h 24 on Universal Credit with an occupational pension": (
        [
            claimant(),
            friend(
                age=24, universal_credit_reported=520, private_pension_income=80 * 52
            ),
        ],
        0,
        188,
    ),
    "7h 24 on Universal Credit with wages": (
        [
            claimant(),
            friend(age=24, universal_credit_reported=520, employment_income=100 * 52),
        ],
        20.40,
        167.60,
    ),
    "7h 25 on Universal Credit": (
        [claimant(), friend(age=25, universal_credit_reported=520)],
        20.40,
        167.60,
    ),
    # 14(8): £360 a week is £5 below the next band.
    "8a and PIP": (
        [claimant(), worker(360, pip_dl_category="STANDARD")],
        64.35,
        123.65,
    ),
    "8a and DLA": (
        [claimant(), worker(360, dla_sc_category="HIGHER", dla_m_category="HIGHER")],
        64.35,
        123.65,
    ),
    "8a and AFIP": (
        [claimant(), worker(360, armed_forces_independence_payment=5_000)],
        64.35,
        123.65,
    ),
    "8 and £10 interest": (
        [claimant(), worker(360, savings_interest_income=520)],
        105.20,
        82.80,
    ),
    "8 and £10 from an annuity": (
        [claimant(), worker(360, private_pension_income=520)],
        105.20,
        82.80,
    ),
}


def cases(**groups):
    return [
        pytest.param(*case, id=f"{group} {name}")
        for group, table in groups.items()
        for name, case in table.items()
    ]


@pytest.mark.parametrize(
    "families, deduction, award",
    cases(paragraph_1=PARAGRAPH_1, paragraph_2=PARAGRAPH_2, paragraph_14=PARAGRAPH_14),
)
def test_clause(families, deduction, award):
    result = deductions_and_awards(simulate(families, 2026), 2026)
    assert [amounts[0] for amounts in result] == pytest.approx(
        [deduction, award], abs=0.006
    )


# £120 a week is below the Savings Credit threshold of the earlier years.
POORER = claimant(person={"state_pension": 120 * 52})
NO_UC = {"claims_universal_credit": False}
ON_ESA = {"age": 24, "esa_income_reported": 90 * 52}
IN_SUPPORT_GROUP = {"esa_includes_support_component": True}


# The guarantee is £155.60 in 2016-17, £159.35 in 2017-18 and £218.15 in 2024-25.
@pytest.mark.parametrize(
    "year, families, deduction, award",
    [
        # 14(7)(g): under 25 on income-related ESA. An award with the support
        # component brings a deduction, in every year. The component that the model
        # assumes doesn't settle it.
        (2024, [claimant(), family(ON_ESA, **NO_UC)], 0, 168.15),
        (
            2024,
            [claimant(), family({**ON_ESA, **IN_SUPPORT_GROUP}, **NO_UC)],
            19.30,
            148.85,
        ),
        # The entered award says that he is on ESA and not on Universal Credit.
        (2024, [claimant(), family({**ON_ESA, **IN_SUPPORT_GROUP})], 19.30, 148.85),
        (2024, [claimant(), family(ON_ESA)], 0, 168.15),
        # In 2026-27 income-related ESA ends and the model moves him to Universal
        # Credit, without earnings.
        (2026, [claimant(), family({**ON_ESA, **IN_SUPPORT_GROUP})], 0, 188),
        (
            2024,
            [claimant(), family({"age": 24, **IN_SUPPORT_GROUP}, esa_income=90 * 52)],
            19.30,
            148.85,
        ),
        (
            2024,
            [
                claimant(),
                family({"age": 40}, {**ON_ESA, **IN_SUPPORT_GROUP}, **NO_UC),
            ],
            19.30,
            148.85,
        ),
        (
            2024,
            [claimant(extra={"a": {**ON_ESA, **IN_SUPPORT_GROUP}})],
            19.30,
            148.85,
        ),
        (
            2024,
            [
                claimant(),
                family({**ON_ESA, "esa_includes_support_component": False}, **NO_UC),
            ],
            0,
            168.15,
        ),
        (2024, [claimant(), family({**ON_ESA, "age": 25}, **NO_UC)], 19.30, 148.85),
        (
            2017,
            [POORER, family({**ON_ESA, **IN_SUPPORT_GROUP}, **NO_UC)],
            14.80,
            174.55,
        ),
        (2017, [POORER, family(ON_ESA, **NO_UC)], 0, 189.35),
        (
            2016,
            [POORER, family({**ON_ESA, **IN_SUPPORT_GROUP}, **NO_UC)],
            14.65,
            170.95,
        ),
        (2016, [POORER, family(ON_ESA, **NO_UC)], 0, 185.60),
        # Paragraph 2(6) doesn't name income-related ESA: £200 of wages and £90
        # of ESA are in the band from £256.
        (
            2024,
            [
                claimant(),
                family(
                    {
                        "age": 45,
                        "esa_income_reported": 90 * 52,
                        "weekly_hours": 16,
                        "employment_income": 200 * 52,
                    },
                    **NO_UC,
                ),
            ],
            60.95,
            107.20,
        ),
        # 14(7)(c): a student's partner of 18 at school.
        (2016, [POORER, family(STUDENT, PUPIL)], 14.65, 170.95),
        # 14(7)(c) and (cc) until December 2018: a student with a job.
        (
            2016,
            [
                claimant(person={"age": 64, "state_pension": 120 * 52}),
                worker(250, 20, age=22, in_HE=True),
            ],
            0,
            185.60,
        ),
    ],
)
def test_clause_in_other_years(year, families, deduction, award):
    result = deductions_and_awards(simulate(families, year), year)
    assert [amounts[0] for amounts in result] == pytest.approx(
        [deduction, award], abs=0.006
    )


# 1(6): the owner's son of 41 pays her £50 a week for his board. She is 78 with a
# State Pension of £160, so the award is 227.10 - 160 + 150 = £217.10 in 2025-26
# without a deduction. Board entered as paid by a boarder counts as income: half of
# what is over £20, so £15.
@pytest.mark.parametrize("tenure", ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"])
@pytest.mark.parametrize(
    "his_entry, family_entry, her_income",
    [
        ({"rent_paid_as_boarder": BOARD}, {}, 15),
        ({"personal_rent": BOARD}, {}, 0),
        ({}, {"benunit_rent": BOARD}, 0),
        ({"rent_paid_as_boarder": BOARD}, {"benunit_rent": BOARD + 520}, 15),
    ],
)
@pytest.mark.parametrize("weekly_wage, deduction", [(700, 126.65), (0, 19.65)])
def test_board_of_a_grown_up_son(
    tenure, his_entry, family_entry, her_income, weekly_wage, deduction
):
    son = {"age": 41, "employment_income": weekly_wage * 52, **RELATIVE, **his_entry}
    son["weekly_hours"] = 37 if weekly_wage else 0
    owner = claimant(person={"age": 78, "state_pension": 160 * 52})
    sim = simulate([owner, family(son, **family_entry)], 2025, tenure_type=tenure)
    result = deductions_and_awards(sim, 2025)
    assert [amounts[0] for amounts in result] == pytest.approx(
        [deduction, 217.10 - her_income - deduction], abs=0.006
    )


# 14(2) and (4): "not less than £266.00". The parts are stored in 32 bits, and what
# they stand for has to add up to the limit. In pence a year.
@pytest.mark.parametrize("her_wage", [60.37 * 5_200, 3_139.25 * 100])
@pytest.mark.parametrize(
    "limit, below, above",
    [(266, 45.15, 62.00), (348, 62.00, 101.35), (577, 115.45, 126.65)],
)
def test_joint_income_on_a_limit(limit, below, above, her_wage):
    owner = claimant(person={"age": 78, "state_pension": 160 * 52})
    her_wage = round(her_wage)
    # A penny a week under, a penny a year under, on the limit, a penny over
    for pence, deduction in [(-52, below), (-1, below), (0, above), (1, above)]:
        his_wage = limit * 5_200 + pence - her_wage
        pair = family(
            {"age": 41, "weekly_hours": 37, "employment_income": his_wage / 100},
            {"age": 41, "weekly_hours": 8, "employment_income": her_wage / 100},
            would_claim_uc=False,
        )
        result = deductions_and_awards(simulate([owner, pair], 2025), 2025)
        assert result[0][0] == pytest.approx(deduction, abs=0.006), pence


def test_one_persons_many_incomes_on_a_limit():
    # 14(2): £13,832.00 a year in five parts is £266 a week.
    parts = {
        "employment_income": 10_692.76,
        "savings_interest_income": 1_003.33,
        "private_pension_income": 1_111.17,
        "dividend_income": 607.07,
        "property_income": 417.67,
    }
    man = family({"age": 41, "weekly_hours": 37, **parts}, would_claim_uc=False)
    result = deductions_and_awards(simulate([claimant(), man], 2025), 2025)
    assert result[0][0] == pytest.approx(62.00, abs=0.006)


@pytest.mark.parametrize(
    "families, deductions, awards",
    [
        # 1(7)(a): two owners who each enter costs
        ([claimant(150), sister(50)], [0, 0], [188, 88]),
        # 1(6)(a): a lodger who pays the head brings no deduction for her sister.
        ([claimant(75), sister(75), friend(**PAYS)], [0, 0], [113, 113]),
        # 14(5): by costs
        ([claimant(100), sister(50), friend()], [13.60, 6.80], [124.40, 81.20]),
        ([claimant(75), sister(75), friend()], [10.20, 10.20], [102.80, 102.80]),
        # 14(5): only among those the friend lives with
        (
            [
                claimant(75),
                sister(75),
                family({"age": 45}, non_dependant_normally_resides_with=HEAD_ONLY),
            ],
            [20.40, 0],
            [92.60, 113],
        ),
        (
            [
                claimant(75),
                sister(75),
                family({"age": 45}, non_dependant_normally_resides_with=OTHERS_ONLY),
            ],
            [0, 20.40],
            [113, 92.60],
        ),
        # A grown-up son in his mother's family counts for both owners.
        (
            [claimant(75), sister(75, extra={"son": {"age": 40}})],
            [10.20, 10.20],
            [102.80, 102.80],
        ),
        # 1(5)(a): at 19 he isn't his mother's non-dependant, but he is his
        # aunt's, and hers alone.
        (
            [
                claimant(75),
                sister(75, extra={"son": {"age": 19, **LEFT_SCHOOL}}),
            ],
            [20.40, 0],
            [92.60, 113],
        ),
        # 14(6): a blind owner's part of the deduction isn't moved to her sister.
        (
            [claimant(75, person={"is_blind": True}), sister(75), friend()],
            [0, 10.20],
            [113, 102.80],
        ),
        # 14(7)(dd): the owner reports Housing Benefit. It has a deduction for a
        # friend of both, and none for a friend who lives with her sister only.
        (
            [
                claimant(75, person={"housing_benefit_reported": 520}),
                sister(75),
                friend(),
            ],
            [0, 0],
            [113, 113],
        ),
        (
            [
                claimant(75, person={"housing_benefit_reported": 520}),
                sister(75),
                family({"age": 45}, non_dependant_normally_resides_with=OTHERS_ONLY),
            ],
            [0, 20.40],
            [113, 92.60],
        ),
        # 1(7)(b): the joint tenant's sister of 60, in a family of her own
        (
            [
                claimant(150),
                (
                    sister(50, age=62, state_pension=0)[0],
                    {
                        "claims_all_entitled_benefits": False,
                        "pension_credit_eligible_housing_costs": 50 * 52,
                        "liable_for_share_of_household_rent": True,
                    },
                ),
                friend(age=60),
            ],
            [15.30, 5.10],
            [172.70, 0],
        ),
    ],
)
def test_two_joint_occupiers(families, deductions, awards):
    result = deductions_and_awards(simulate(families, 2026), 2026)
    assert result[0][:2] == pytest.approx(deductions, abs=0.006)
    assert result[1][:2] == pytest.approx(awards, abs=0.006)


@pytest.mark.parametrize("owner_is_head", [True, False])
def test_tenancy_does_not_depend_on_the_head(owner_is_head):
    # 1(8): a neighbour of 62 rents from the landlord and the owner doesn't,
    # whichever of them heads the household.
    owner = claimant(person={"is_household_head": owner_is_head})
    if owner_is_head:
        sim = simulate([owner, friend(age=62, personal_rent=90 * 52)], 2026)
    else:
        sim = simulate(
            [owner, friend(age=62, **HEAD)],
            2026,
            rent=90 * 52,
            tenure_type="RENT_FROM_HA",
        )
    assert deductions_and_awards(sim, 2026)[0][0] == pytest.approx(0)


def test_self_contained_flat_is_another_household():
    # 1(8): they share no more than the front door.
    owner, daughter = claimant(), friend()
    sim = Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in person.items()}
                for name, person in {**owner[0], **daughter[0]}.items()
            },
            "benunits": {
                "owner": {
                    "members": ["owner"],
                    **{key: {2026: value} for key, value in owner[1].items()},
                },
                "daughter": {"members": ["a"]},
            },
            "households": {"flat": {"members": ["owner"]}, "attic": {"members": ["a"]}},
        }
    )
    deduction, award = deductions_and_awards(sim, 2026)
    assert [deduction[0], award[0]] == pytest.approx([0, 188], abs=0.006)


@pytest.mark.parametrize("tenant_age, deduction", [(50, 14.65), (72, 0)])
def test_only_a_pension_age_housing_benefit_claim_lets_someone_out(
    tenant_age, deduction
):
    # 14(7)(dd) names regulation 55 of the pension-age regulations. The joint
    # tenant's claim takes a deduction for the friend, and the owner has no claim.
    tenant = family(
        {"age": tenant_age, "housing_benefit_reported": 60 * 52},
        name="tenant",
        liable_for_share_of_household_rent=True,
        would_claim_housing_benefit=True,
        **NO_UC,
    )
    owner = claimant(would_claim_housing_benefit=False)
    sim = simulate(
        [owner, tenant, friend()], 2016, rent=200 * 52, tenure_type="RENT_FROM_HA"
    )
    assert sim.calculate("housing_benefit_non_dep_deductions", 2016)[1] > 0
    assert deductions_and_awards(sim, 2016)[0][0] == pytest.approx(deduction, abs=0.006)


@pytest.mark.parametrize(
    "lives_with, deductions", [(HEAD_ONLY, [0, 0]), (OTHERS_ONLY, [0, 20.40])]
)
def test_housing_benefit_of_one_joint_tenant(lives_with, deductions):
    # 14(7)(dd): the owner claims Housing Benefit for her half of the rent and
    # her sister doesn't. A deduction there counts only for a friend who lives
    # with the owner.
    owner = claimant(75, would_claim_housing_benefit=True)
    joint_tenant = sister(75)
    joint_tenant[1].update(
        liable_for_share_of_household_rent=True, would_claim_housing_benefit=False
    )
    visitor = family({"age": 45}, non_dependant_normally_resides_with=lives_with)
    sim = simulate(
        [owner, joint_tenant, visitor],
        2026,
        rent=200 * 52,
        tenure_type="RENT_FROM_HA",
    )
    assert sim.calculate("housing_benefit", 2026)[0] > 0
    assert deductions_and_awards(sim, 2026)[0][:2] == pytest.approx(
        deductions, abs=0.006
    )


def test_whole_simulation_in_the_tax_credit_years():
    # Every means-tested benefit was open in 2015-16, and the chain of calculations
    # from net income to the deductions is at its longest: about 1,100 nested calls.
    tables = households(2020, 150, False)
    before = simulate_tables(tables, 2015)
    for number, unit in enumerate(tables["benunit"].values()):
        if max(tables["person"][name]["age"] for name in unit["members"]) >= 66:
            unit["pension_credit_eligible_housing_costs"] = [300, 2_000, 7_800][
                number % 3
            ]
    after = simulate_tables(tables, 2015)
    assert np.isfinite(after.calculate("household_net_income", 2015)).all()
    addition = after.calculate("housing_costs_minimum_guarantee_addition", 2015)
    costs = after.calculate("pension_credit_eligible_housing_costs", 2015)
    assert ((addition > 0) & (addition < costs - 1)).any()
    change = after.calculate("pension_credit", 2015) - before.calculate(
        "pension_credit", 2015
    )
    assert change.max() > 0
    assert change.min() > -0.01
