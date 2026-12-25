"""Throwaway look at made-up households, one for each clause."""

import pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

HEAD = {"is_household_head": True}
OWNER = {"age": 70, "state_pension": 200 * 52, **HEAD}
IDLE = {"age": 45}
WORK = {"age": 45, "weekly_hours": 35, "employment_income": 700 * 52}
PAYS = {"pays_rent_to_householder": True}
SCHOOL = {
    "age": 18,
    "current_education": "UPPER_SECONDARY",
    "is_in_full_time_education": True,
}


def own(cost=150, people=None, **more):
    return (
        {"owner": OWNER, **(people or {})},
        {
            "claims_all_entitled_benefits": True,
            "pension_credit_eligible_housing_costs": cost * 52,
            **more,
        },
    )


def fam(people, **more):
    return people, {"claims_all_entitled_benefits": False, **more}


COUPLE = (
    {
        "owner": {"age": 74, "state_pension": 150 * 52, **HEAD},
        "spouse": {"age": 72, "state_pension": 150 * 52},
    },
    own()[1],
)
ROLES = "is_claimant_or_partner"
# name: (families, deduction by hand, year)
CASES = {
    "5a couple alone": ([COUPLE], 0),
    "5a couple and friend": ([COUPLE, fam({"a": IDLE})], 20.40),
    "5a own grandson 18 at school": ([own(people={"a": SCHOOL})], 0),
    "5a own daughter 25": ([own(people={"a": {"age": 25}})], 20.40),
    "5a own son 19 left education": (
        [own(people={"a": {"age": 19, "current_education": "NOT_IN_EDUCATION"}})],
        0,
    ),
    "5a second wife": (
        [
            (
                {
                    **COUPLE[0],
                    "wife2": {"age": 71, "state_pension": 150 * 52},
                },
                COUPLE[1],
            )
        ],
        0,
    ),
    "6a lodger": ([own(), fam({"a": {**IDLE, **PAYS}})], 0),
    "6a lodger not commercial": (
        [
            own(),
            fam(
                {
                    "a": {
                        **IDLE,
                        **PAYS,
                        "householder_rent_agreement_type": "NON_COMMERCIAL",
                    }
                }
            ),
        ],
        20.40,
    ),
    "6 sister pays rent": (
        [
            own(),
            fam({"a": {**IDLE, **PAYS, "householder_relationship": "CLOSE_RELATIVE"}}),
        ],
        20.40,
    ),
    "6c lodger and wife": (
        [own(), fam({"a": {**IDLE, **PAYS}, "b": {"age": 44}})],
        0,
    ),
    "6c lodger and son 22": (
        [
            own(),
            fam(
                {
                    "a": {**IDLE, **PAYS, ROLES: True},
                    "b": {
                        "age": 22,
                        "current_education": "NOT_IN_EDUCATION",
                        ROLES: False,
                    },
                }
            ),
        ],
        0,
    ),
    "7ai co-owner enters no costs": ([own(), fam({"a": {"age": 62}})], 0),
    "7aii joint tenant": (
        [own(), fam({"a": {"age": 62}}, liable_for_share_of_household_rent=True)],
        0,
    ),
    "7b joint tenant and wife": (
        [
            own(),
            fam(
                {"a": {"age": 62}, "b": {"age": 60}},
                liable_for_share_of_household_rent=True,
            ),
        ],
        0,
    ),
    "8 pays landlord separately": (
        [own(), fam({"a": {"age": 62}}, benunit_rent=90 * 52)],
        0,
    ),
    "14(1) 17": ([own(), fam({"a": {"age": 17}, "m": {"age": 45, **PAYS}})], 0),
    "14(1) 15 hours": ([own(), fam({"a": {**WORK, "weekly_hours": 15}})], 20.40),
    "14(1) 16 hours": ([own(), fam({"a": {**WORK, "weekly_hours": 16}})], 131.45),
    "2(7) maternity leave": (
        [
            own(),
            fam(
                {
                    "a": {
                        "age": 30,
                        "weekly_hours": 35,
                        "statutory_maternity_pay": 194 * 52,
                    }
                }
            ),
        ],
        20.40,
    ),
    "2(6) income support 16 hours": (
        [
            own(),
            fam(
                {
                    "a": {
                        "age": 45,
                        "weekly_hours": 16,
                        "employment_income": 200 * 52,
                        "income_support_reported": 520,
                    }
                }
            ),
        ],
        20.40,
    ),
    "14(3) couple, one works": ([own(), fam({"a": WORK, "b": {"age": 44}})], 131.45),
    "14(4) couple 190 + 100": (
        [
            own(),
            fam(
                {
                    "a": {"age": 35, "weekly_hours": 16, "employment_income": 190 * 52},
                    "b": {"age": 34, "employment_income": 100 * 52},
                }
            ),
        ],
        64.35,
    ),
    "14(4) two friends 190, 100": (
        [
            own(),
            fam(
                {"a": {"age": 35, "weekly_hours": 16, "employment_income": 190 * 52}}
            ),
            fam({"b": {"age": 34, "employment_income": 100 * 52}}),
        ],
        40.80,
    ),
    "14(5) friend lives with the head only": (
        [
            own(75),
            (
                {"sister": {"age": 68, "state_pension": 200 * 52}},
                own(75)[1],
            ),
            fam(
                {"a": IDLE}, non_dependant_normally_resides_with="HOUSEHOLD_HEAD_FAMILY"
            ),
        ],
        20.40,
    ),
    "6a lodger pays the head, sister co-owns": (
        [
            own(75),
            ({"sister": {"age": 68, "state_pension": 200 * 52}}, own(75)[1]),
            fam({"a": {**IDLE, **PAYS, "householder_rent_agreement_type": "COMMERCIAL"}}),
        ],
        0,
    ),
    "14(6)(a) blind owner": (
        [({"owner": {**OWNER, "is_blind": True}}, own()[1]), fam({"a": WORK})],
        0,
    ),
    "14(6)(a) blind son": ([own(), fam({"a": {**IDLE, "is_blind": True}})], 20.40),
    "14(6)(b) owner on AA": (
        [({"owner": {**OWNER, "aa_category": "LOWER"}}, own()[1]), fam({"a": IDLE})],
        0,
    ),
    "14(7)(c) 22 in HE": ([own(), fam({"a": {"age": 22, "in_HE": True}})], 0),
    "14(7)(c) 30 enrolled only": (
        [own(), fam({"a": {"age": 30, "current_education": "TERTIARY"}})],
        0,
    ),
    "14(7)(c) brother 72 in HE": (
        [own(), fam({"a": {"age": 72, "state_pension": 300 * 52, "in_HE": True}})],
        20.40,
    ),
    "14(7)(c) daughter with pupil 18": (
        [
            own(),
            fam({"m": {**IDLE, "is_parent": True}, "a": SCHOOL}),
        ],
        40.80,
    ),
    "14(7)(d) 24 on JSA": (
        [own(), fam({"a": {"age": 24, "jsa_income_reported": 520}})],
        0,
    ),
    "14(7)(d) 25 on JSA": (
        [own(), fam({"a": {"age": 25, "jsa_income_reported": 520}})],
        20.40,
    ),
    "14(7)(f) brother 72 on PC and wife 71": (
        [
            own(),
            fam(
                {
                    "a": {"age": 72, "pension_credit_reported": 520},
                    "b": {"age": 71},
                }
            ),
        ],
        20.40,
    ),
    "14(7)(h) 24 UC no earnings": (
        [own(), fam({"a": {"age": 24, "universal_credit_reported": 520}})],
        0,
    ),
    "14(7)(h) 24 UC earns 100": (
        [
            own(),
            fam(
                {
                    "a": {
                        "age": 24,
                        "universal_credit_reported": 520,
                        "weekly_hours": 8,
                        "employment_income": 100 * 52,
                    }
                }
            ),
        ],
        20.40,
    ),
    "14(8)(a) 360 and PIP": (
        [
            own(),
            fam(
                {
                    "a": {
                        "age": 40,
                        "weekly_hours": 35,
                        "employment_income": 360 * 52,
                        "pip_dl_category": "STANDARD",
                    }
                }
            ),
        ],
        64.35,
    ),
}
ESA = {"age": 24, "esa_income_reported": 90 * 52}
CASES_2024 = {
    "14(7)(g) 24 ESA, group unknown": ([own(), fam({"a": ESA})], 0),
    "14(7)(g) 24 ESA support": (
        [own(), fam({"a": {**ESA, "esa_includes_support_component": True}})],
        0,
    ),
    "14(7)(g) 24 ESA not support": (
        [own(), fam({"a": {**ESA, "esa_includes_support_component": False}})],
        0,
    ),
}


def look(families, year):
    people, units = {}, {}
    for n, (members, inputs) in enumerate(families):
        people.update(members)
        units[f"f{n}"] = {
            "members": list(members),
            **{k: {year: v} for k, v in inputs.items()},
        }
    sim = Simulation(
        situation={
            "people": {
                p: {k: {year: v} for k, v in i.items()} for p, i in people.items()
            },
            "benunits": units,
            "households": {
                "flat": {
                    "members": list(people),
                    "tenure_type": {year: "OWNED_OUTRIGHT"},
                }
            },
        }
    )
    costs = sim.calculate("pension_credit_eligible_housing_costs", year)
    added = sim.calculate("housing_costs_minimum_guarantee_addition", year)
    award = sim.calculate("pension_credit", year)
    return [[round(float(x), 2) for x in y / 52] for y in (costs - added, award)]


@pytest.mark.parametrize("year, cases", [(2026, CASES), (2024, CASES_2024)])
def test_look(year, cases):
    lines = []
    for name, (families, hand) in cases.items():
        try:
            deduction, award = look(families, year)
            sign = "ok" if abs(deduction[0] - hand) < 0.011 else "XX"
            lines.append(f"{sign} {name} | hand {hand} | model {deduction} | {award}")
        except Exception as e:  # noqa: BLE001
            lines.append(f"?? {name} | {type(e).__name__} {str(e)[:150]}")
    raise AssertionError("\n".join(lines))
