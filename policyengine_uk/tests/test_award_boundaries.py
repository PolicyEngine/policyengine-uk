"""Cash awards and statutory boundaries for disability premiums and childcare."""

import pytest

from policyengine_uk import Simulation


PIP = {"age": 40, "pip_m_category": "STANDARD"}


@pytest.mark.parametrize(
    "couple,base,weekly", [(False, 2429.59, 44.85), (True, 4275.07, 64)]
)
@pytest.mark.parametrize("barred", [True, False])
def test_welsh_claimant(couple, base, weekly, barred):
    # Sch 3 para 13(9). The taper is 65% of the applicable amount change.
    people = [dict(PIP, private_pension_income=12000, housing_benefit_reported=1)]
    if couple:
        people.append({"age": 40})
    sim = family(
        2026,
        "WALES",
        people,
        7000,
        would_claim_uc=False,
        housing_benefit_claimant_has_limited_capability_for_work=barred,
        council_tax_reduction_applicant_has_limited_capability_for_work=not barred,
    )
    assert sim.calculate("housing_benefit", 2026)[0] == pytest.approx(
        base + (0 if barred else weekly * 52 * 0.65), abs=0.02
    )
    assert sim.calculate("council_tax_reduction_working_age_adult_premiums", 2026)[
        0
    ] == pytest.approx(weekly * 52 if barred else 0, abs=0.02)


def test_premium_commencements():
    # Annual amounts use the April snapshot. Check the underlying legal dates too.
    from pathlib import Path

    import yaml
    from policyengine_core.parameters import Parameter

    root = Path(__file__).parents[1] / "parameters/gov"
    for path, before, start in [
        ("dwp/disability_premia/ni_pip_qualifies.yaml", "2016-06-19", "2016-06-20"),
        (
            "local_authorities/scotland/council_tax_reduction/working_age/disability_premium_bars_partner_limited_capability.yaml",
            "2022-11-02",
            "2022-11-03",
        ),
    ]:
        data = yaml.safe_load((root / path).read_text())
        data["values"] = {str(date): value for date, value in data["values"].items()}
        rule = Parameter("commencement", data=data)
        assert not rule(before)
        assert rule(start)


@pytest.mark.parametrize("year,qualifies", [(2015, False), (2016, False), (2017, True)])
def test_ni_pip_premium(year, qualifies):
    sim = family(
        year,
        "NORTHERN_IRELAND",
        [
            dict(PIP, private_pension_income=12000, housing_benefit_reported=1),
            dict(age=40),
        ],
        7000,
        would_claim_uc=False,
    )
    assert bool(sim.calculate("disability_premium", year)[0]) == qualifies
    if year == 2015:
        # £7,000 less 65% of the excess over the couple allowance.
        assert sim.calculate("housing_benefit", year)[0] == pytest.approx(
            3126.13, abs=0.02
        )


@pytest.mark.parametrize(
    "hours,older,younger,charge,award",
    [
        (15, 9100, None, 0, 280.50),
        (16, 9100, None, 9100, 6773.48),
        (30, 0, 15600, 9100, 6773.48),
        (30, 6500, 9100, 15600, 10000),
    ],
)
def test_paid_childcare(hours, older, younger, charge, award):
    # Regs 6, 27, 28. At 16 hours add £17.10 x 52 and the charge
    # to disregards, then apply the 65% taper up to the rent.
    people = [
        dict(
            age=40,
            weekly_hours=hours,
            employment_income=30000,
            housing_benefit_reported=1,
        ),
        dict(
            age=16,
            current_education="UPPER_SECONDARY",
            dla_m_category="LOWER",
            childcare_expenses=older,
        ),
    ]
    if younger is not None:
        people.append(dict(age=8, childcare_expenses=younger))
    sim = family(2024, "NORTH_EAST", people, 10000, would_claim_uc=False)
    assert sim.calculate("housing_benefit", 2024)[0] == pytest.approx(award, abs=0.02)
    assert (
        sim.calculate("housing_benefit_applicable_income_childcare_element", 2024)[0]
        == charge
    )


def test_childcare_continuation():
    sim = family(
        2024,
        "NORTH_EAST",
        [
            dict(age=40, weekly_hours=15, employment_income=30000),
            dict(
                age=16,
                current_education="UPPER_SECONDARY",
                dla_m_category="LOWER",
                childcare_expenses=9100,
            ),
        ],
        housing_benefit_childcare_work_exception=True,
    )
    assert (
        sim.calculate("housing_benefit_applicable_income_childcare_element", 2024)[0]
        == 9100
    )


def test_another_familys_assessment_preserves_own_bar():
    s = Simulation(
        situation={
            "people": {
                k: {
                    "age": {2026: 40},
                    "pip_m_category": {2026: "STANDARD"},
                    "uc_limited_capability_for_work": {2026: k == "b"},
                }
                for k in "ab"
            },
            "benunits": {
                "a": {
                    "members": ["a"],
                    "housing_benefit_claimant_has_limited_capability_for_work": {
                        2026: True
                    },
                    "council_tax_reduction_applicant_has_limited_capability_for_work": {
                        2026: True
                    },
                },
                "b": {"members": ["b"]},
            },
            "households": {
                k: {"members": [k], "region": {2026: "WALES"}} for k in "ab"
            },
        }
    )
    for name in (
        "disability_premium",
        "council_tax_reduction_working_age_adult_premiums",
    ):
        assert not s.calculate(name, 2026).any()


@pytest.mark.parametrize("year,amount", [(2022, 13815), (2026, 15415)])
def test_london_student_with_disabled_partner(year, amount):
    # Student Support Regulations reg 80B, London maximum.
    student = dict(
        age=35,
        current_education="TERTIARY",
        maintenance_loan_living_arrangement="AWAY_IN_LONDON",
    )
    sim = family(year, "LONDON", [student, PIP])
    assert sim.calculate("maintenance_loan", year)[0] == amount


def family(year, region, people, rent=0, **claims):
    def inputs(fields):
        return {key: {year: value} for key, value in fields.items()}

    members = {str(i): inputs(p) for i, p in enumerate(people)}
    home = dict(region=region, rent=rent, tenure_type="RENT_FROM_COUNCIL")
    return Simulation(
        situation={
            "people": members,
            "benunits": {"family": {"members": list(members), **inputs(claims)}},
            "households": {"home": {"members": list(members), **inputs(home)}},
        }
    )


@pytest.mark.parametrize(
    "components", [dict(dla_sc=1500, dla_m=-2000), dict(pip_dl=1500, pip_m=-2000)]
)
def test_component_cancellation(components):
    sim = family(2026, "LONDON", [dict(age=35), dict(age=8, **components)])
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        (424.90 + 303.94 + 164.79) * 12, abs=0.02
    )


@pytest.mark.parametrize(
    "council,case,premiums,reduction",
    [
        ("MERTON", "applicant", 1632.80, 719.76),
        ("MERTON", "partner", 4960.80, 861.72),
        ("MERTON", "single", 1144.00, 1500.00),
        ("KINGSTON_UPON_THAMES", "applicant", 1632.80, 719.76),
        ("MERTON", "assessed", 1632.80, 202.40),
    ],
)
def test_london_disability_premium_and_esa(council, case, premiums, reduction):
    # Merton 2026-27 Sch 3 paras 10(8), 12, 17, 20 and 24. Kingston uses
    # the same model rates (#2881). Support gives £22 single or £31.40
    # couple enhanced premium. Only a partner on ESA leaves the applicant
    # the £64 ordinary premium, in place of the £50.35 support component.
    applicant = dict(age=40, is_council_tax_reduction_applicant=True)
    worker = dict(age=40, employment_income=12000)
    if case == "partner":
        applicant.update(pip_dl_category="STANDARD")
        worker.update(esa_contrib=5000)
    else:
        worker.update(pip_dl_category="STANDARD")
        if case == "assessed":
            applicant.update(
                esa_contrib_use_assessed_award=True,
                esa_contrib_assessed_conditions_met=True,
                esa_contrib_assessed_support_group_weeks=52,
            )
        else:
            applicant.update(esa_contrib=5000)

    # £1,500 less 20% of excess over 52 × (£150.15 + £31.40 + component
    # or ordinary premium). Income is £12,000 - 52 × £20 plus £5,000
    # or 52 × (£95.55 + £50.35). The single applicant has no excess.
    sim = family(
        2026,
        "LONDON",
        [applicant] if case == "single" else [applicant, worker],
        rent=9000,
        would_claim_uc=False,
        would_claim_council_tax_reduction=True,
    )
    sim.set_input("local_authority", 2026, [council])
    sim.set_input("council_tax", 2026, [1500])
    assert sim.calculate("council_tax_reduction_premiums", 2026)[0] == pytest.approx(
        premiums, abs=0.01
    )
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        reduction, abs=0.01
    )
