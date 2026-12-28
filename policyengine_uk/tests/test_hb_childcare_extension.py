"""Housing Benefit Regulations 2006, regulation 28(1), (11) and (14)."""

import pytest

from policyengine_uk import Simulation


def households(cases):
    def inputs(fields):
        return {key: {2024: value} for key, value in fields.items()}

    people, families, homes = {}, {}, {}
    for i, (region, members, claims) in enumerate(cases):
        ids = []
        for member in members:
            name = f"person{len(people)}"
            people[name] = inputs(member)
            ids.append(name)
        families[f"family{i}"] = dict(
            members=ids, **inputs(dict(would_claim_uc=False, **claims))
        )
        homes[f"home{i}"] = dict(
            members=ids,
            **inputs(dict(region=region, rent=12000, tenure_type="RENT_FROM_COUNCIL")),
        )
    return Simulation(
        situation=dict(people=people, benunits=families, households=homes)
    )


def test_younger_child_keeps_charges():
    worker = dict(age=40, employment_income=30000, housing_benefit_reported=1)
    full_time = dict(worker, weekly_hours=37)
    # Awards before the rent ceiling. Restoring £9,100 saves £5,915
    # at 65%. ESA adds £6,000 and the partner's SMP adds £8,000
    # to assessable income. Disability adds £60.60 + £10 weekly.
    examples = [
        (
            [
                full_time,
                dict(age=38, esa_contrib=6000, esa_includes_support_component=True),
            ],
            5951.83,
        ),
        (
            [full_time, dict(age=38, is_disabled_for_benefits=True)],
            5951.83 + 0.65 * (6000 + 70.60 * 52),
        ),
        (
            [dict(age=40, statutory_maternity_pay=24000, housing_benefit_reported=1)],
            11003.50,
        ),
        ([full_time, dict(age=38, statutory_maternity_pay=8000)], 4651.83),
        # Basic tax and NI on pay above £12,570, £25 weekly lone
        # parent disregard and no additional hours disregard.
        (
            [worker],
            12000
            - 0.65 * (30000 - 17430 * 0.28 - 25 * 52 - 9100 - (90.50 + 80.01) * 52),
        ),
    ]
    cases, expected = [], []
    for region in ("NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        for adults, award in examples:
            # Scottish starter rate saves 1% on £2,306; intermediate
            # rate costs 1% on earnings above £26,561.
            if region == "SCOTLAND":
                award += 0.65 * (
                    0.01 * (3439 if "employment_income" in adults[0] else 0) - 23.06
                )
            for status in (dict(dla_m_category="LOWER"), dict(is_blind=True), None):
                members = adults + [dict(age=8, childcare_expenses=9100)]
                if status:
                    members.append(
                        dict(age=16, current_education="UPPER_SECONDARY", **status)
                    )
                cases.append((region, members, {}))
                # Without the older child the £80.01 weekly premium goes.
                expected.append(
                    min(12000, award if status else award - 0.65 * 80.01 * 52)
                )
    sim = households(cases)
    assert sim.calculate("housing_benefit", 2024) == pytest.approx(expected, abs=0.02)
    assert (
        sim.calculate("housing_benefit_applicable_income_childcare_element", 2024)
        == 9100
    ).all()


def test_only_extended_charges_require_work():
    worker = dict(age=40, employment_income=30000, weekly_hours=37)
    cases = []
    for partner, claims in [
        ({}, {}),
        (dict(esa_includes_support_component=True), {}),
        (dict(esa_contrib=6000, esa_includes_support_component=False), {}),
        (dict(uc_limited_capability_for_work=True), {}),
        (dict(is_disabled_for_benefits=True), {}),
        ({}, dict(disability_premium=3151.20)),
        ({}, dict(housing_benefit_has_main_phase_esa=True)),
    ]:
        members = [
            worker,
            dict(age=38, **partner),
            dict(age=8, childcare_expenses=3000),
            dict(
                age=16,
                current_education="UPPER_SECONDARY",
                dla_m_category="LOWER",
                childcare_expenses=2000,
            ),
        ]
        cases.append(("NORTH_EAST", members, claims))
    sim = households(cases)
    assert (
        sim.calculate(
            "housing_benefit_applicable_income_childcare_element", 2024
        ).tolist()
        == [3000] + [5000] * 6
    )


@pytest.mark.parametrize(
    "pay", ["statutory_maternity_pay", "statutory_paternity_pay", None]
)
def test_parental_leave_after_remunerative_work(pay):
    # Adoption leave has no separate statutory-pay variable.
    cases = []
    for qualifies in (False, True):
        partner = dict(age=38, housing_benefit_on_qualifying_parental_leave=qualifies)
        if pay:
            partner[pay] = 8000
        members = [
            dict(age=40, employment_income=30000, weekly_hours=37),
            partner,
            dict(
                age=16,
                current_education="UPPER_SECONDARY",
                dla_m_category="LOWER",
                childcare_expenses=2000,
            ),
        ]
        cases.append(("WALES", members, {}))
    sim = households(cases)
    assert sim.calculate(
        "housing_benefit_applicable_income_childcare_element", 2024
    ).tolist() == [0, 2000]
