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
NOUC = {"claims_universal_credit": False}


def with_owner(**more):
    return ({"owner": {**OWNER, **more}}, own()[1])


def friend(**more):
    return fam({"a": {"age": 45, **more}})


SISTER = ({"sister": {"age": 68, "state_pension": 200 * 52}}, own(75)[1])
LODGER = {"age": 45, "rent_paid_as_lodger": 80 * 52}
BAND3 = {"age": 40, "weekly_hours": 35, "employment_income": 360 * 52}
CASES = {
    "6c lodger and wife, by payment": (
        [own(), fam({"a": LODGER, "b": {"age": 44}})],
        0,
    ),
    "6c lodger and son 22, by payment": (
        [
            with_owner(is_claimant_or_partner=True),
            fam(
                {
                    "a": {**LODGER, ROLES: True},
                    "b": {"age": 22, "current_education": "NOT_IN_EDUCATION"},
                }
            ),
        ],
        0,
    ),
    "6c lodger and son 26 in a family of his own": (
        [own(), fam({"a": LODGER}), fam({"b": {"age": 26}})],
        0,
    ),
    "6c sister pays, her son 26": (
        [
            own(),
            fam({"a": {**LODGER, "householder_relationship": "CLOSE_RELATIVE"}}),
            fam({"b": {"age": 26}}),
        ],
        40.80,
    ),
    "14(7)(h) 24 idle, no claim": ([own(), fam({"a": {"age": 24}})], 0),
    "14(7)(h) 24 idle, UC closed to them": (
        [own(), fam({"a": {"age": 24}}, **NOUC)],
        20.40,
    ),
    "14(7)(h) 25 idle": ([own(), fam({"a": {"age": 25}})], 20.40),
    "14(7)(d) 24 own son on JSA": (
        [own(people={"a": {"age": 24, "jsa_income_reported": 520}})],
        0,
    ),
    "14(7)(h) 24 own son on UC": (
        [own(people={"a": {"age": 24, "universal_credit_reported": 520}})],
        0,
    ),
    "14(7)(c) lone pupil 18": ([own(), fam({"a": SCHOOL})], 0),
    "14(7)(c) pupil 18, only current_education": (
        [
            own(),
            fam(
                {
                    "m": {**IDLE, "is_parent": True},
                    "a": {"age": 18, "current_education": "UPPER_SECONDARY"},
                }
            ),
        ],
        40.80,
    ),
    "14(7)(c) student 22 works 20 hours": (
        [
            own(),
            friend(age=22, in_HE=True, weekly_hours=20, employment_income=250 * 52),
        ],
        0,
    ),
    "14(5) friend lives with the sister only": (
        [
            own(75),
            SISTER,
            fam(
                {"a": IDLE},
                non_dependant_normally_resides_with="OTHER_JOINT_OCCUPIERS",
            ),
        ],
        0,
    ),
    "14(5) friend of both": ([own(75), SISTER, fam({"a": IDLE})], 10.20),
    "14(5) 100 and 50": ([own(100), (SISTER[0], own(50)[1]), friend()], 13.60),
    "14(5) nephew in the sister's family": (
        [
            own(75),
            ({**SISTER[0], "n": {"age": 40}}, own(75)[1]),
        ],
        10.20,
    ),
    "14(6) DLA care low": ([with_owner(dla_sc_category="LOWER"), friend()], 0),
    "14(6) DLA mobility only": ([with_owner(dla_m_category="HIGHER"), friend()], 20.40),
    "14(6) PIP living": ([with_owner(pip_dl_category="STANDARD"), friend()], 0),
    "14(6) PIP mobility only": (
        [with_owner(pip_m_category="STANDARD"), friend()],
        20.40,
    ),
    "14(6) AFIP": (
        [with_owner(armed_forces_independence_payment=5000), friend()],
        0,
    ),
    "14(6) ADP living, Scotland": (
        [with_owner(adp_daily_living=4000), friend()],
        0,
    ),
    "14(6) AA for the friend": ([own(), friend(aa_category="HIGHER")], 20.40),
    "14(6) partner blind": (
        [
            (
                {**COUPLE[0], "spouse": {**COUPLE[0]["spouse"], "is_blind": True}},
                COUPLE[1],
            ),
            friend(),
        ],
        0,
    ),
    "14(8) 360 and AFIP": (
        [
            own(),
            fam({"a": {**BAND3, "armed_forces_independence_payment": 5000}}),
        ],
        64.35,
    ),
    "14(8) 360 and DLA care": (
        [own(), fam({"a": {**BAND3, "dla_sc_category": "HIGHER"}})],
        64.35,
    ),
    "14(8) 360 and 10 interest": (
        [own(), fam({"a": {**BAND3, "savings_interest_income": 10 * 52}})],
        105.20,
    ),
    "2(7) sick, 35 hours": (
        [
            own(),
            friend(
                weekly_hours=35, employment_income=200 * 52, statutory_sick_pay=100 * 52
            ),
        ],
        20.40,
    ),
    "14(7)(dd) HB reported, friend": (
        [with_owner(housing_benefit_reported=520), friend()],
        0,
    ),
}
ESA = {"age": 24, "esa_income_reported": 90 * 52}
CASES_2024 = {
    "14(7)(g) 24 ESA, group unknown": ([own(), fam({"a": ESA}, **NOUC)], 0),
    "14(7)(g) 24 ESA support": (
        [own(), fam({"a": {**ESA, "esa_includes_support_component": True}}, **NOUC)],
        0,
    ),
    "14(7)(g) 24 ESA not support": (
        [own(), fam({"a": {**ESA, "esa_includes_support_component": False}}, **NOUC)],
        0,
    ),
    "14(7)(g) 25 ESA not support": (
        [
            own(),
            fam(
                {"a": {**ESA, "age": 25, "esa_includes_support_component": False}},
                **NOUC,
            ),
        ],
        19.30,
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
