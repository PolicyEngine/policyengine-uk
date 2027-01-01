"""Scottish working-age CTR, SSI 2012/303 and SSI 2021/249, reg 20."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def award(
    year=2026,
    *,
    student=None,
    partner=None,
    child=None,
    adult=None,
    benefits=None,
    claim=None,
    bill=1200,
    band="D",
    region="SCOTLAND",
):
    def inputs(**facts):
        return {name: {str(year): value} for name, value in facts.items()}

    people = {
        "student": inputs(
            **(
                {
                    "age": 45,
                    "in_HE": True,
                    "is_in_full_time_education": True,
                    "is_claimant_or_partner": True,
                }
                | (student or {})
            )
        )
    }
    if partner is not None:
        people["partner"] = inputs(
            **(
                {
                    "age": 43,
                    "in_HE": True,
                    "is_in_full_time_education": True,
                    "is_claimant_or_partner": True,
                }
                | partner
            )
        )
    if child is not None:
        people["child"] = inputs(age=6, is_claimant_or_partner=False, **child)
    units = {
        "claim": {
            "members": list(people),
            **inputs(
                would_claim_uc=False,
                council_tax_reduction_working_age_applicable_income=0,
                **(claim or {}),
            ),
        }
    }
    if adult is not None:
        people["other"] = inputs(
            **(
                {
                    "age": 24,
                    "council_tax_reduction_liable_person": False,
                    "is_claimant_or_partner": True,
                }
                | adult
            )
        )
        people["student"].update(inputs(council_tax_reduction_liable_person=True))
        units["other"] = {
            "members": ["other"],
            **inputs(
                **(
                    {
                        "would_claim_uc": False,
                        "universal_credit": 0,
                        "income_support": 0,
                        "jsa_income": 0,
                        "esa_income": 0,
                        "pension_credit": 0,
                    }
                    | (benefits or {})
                )
            ),
        }
    home = {
        "members": list(people),
        **inputs(region=region, council_tax=bill, council_tax_band=band),
    }
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": {"home": home}}
    )
    return sim.calculate("council_tax_reduction", year)[0]


@pytest.mark.parametrize(
    "year,lower,upper",
    [(2015, 186, 242), (2021, 209, 273), (2022, 224, 292), (2026, 282, 383)],
)
@pytest.mark.parametrize(
    "edge,penny,expected",
    [
        (0, -1, 240.0000),
        (0, 0, 120.0000),
        (0, 1, 120.0000),
        (1, -1, 120.0000),
        (1, 0, 0),
        (1, 1, 0),
    ],
)
def test_schedule_two(year, lower, upper, edge, penny, expected):
    # Schedule 2 para 4 gives 1200 / .75 = 1600. At 15% this gives 240,
    # at 7.5% it gives 120. Annualise weekly pence.
    annual = ((lower, upper)[edge] * 100 + penny) * 52 / 100
    assert award(year, adult={"employment_income": annual}) == expected


@pytest.mark.parametrize(
    "year,benefit,earnings,expected",
    [
        # Before the UC rule, 1200 / .75 x .15 = 240.
        (2021, "universal_credit", 0, 240.0000),
        (2022, "universal_credit", 0, 1200),
        (2026, "universal_credit", 0, 1200),
        # With earnings, 1200 / .75 x .15 = 240.
        (2026, "universal_credit", 500, 240.0000),
        (2026, "pension_credit", 0, 1200),
    ],
)
def test_second_adult_benefits(year, benefit, earnings, expected):
    assert (
        award(
            year,
            adult={
                "age": 70 if benefit == "pension_credit" else 24,
                "employment_income": earnings,
            },
            benefits={benefit: 3000},
        )
        == expected
    )


@pytest.mark.parametrize(
    # 2450 / .75 x .15 = 490 and 2000 / .75 x .15 = 400.
    "year,band,bill,expected",
    [(2021, "H", 2450, 490.0000), (2026, "E", 2000, 400.0000)],
)
def test_high_bands(year, band, bill, expected):
    assert award(year, band=band, bill=bill, adult={}) == expected


@pytest.mark.parametrize(
    "age,start,expected", [(20, 20, 1200), (21, 20, 1200), (21, 21, 0), (22, 20, 0)]
)
def test_further_education(age, start, expected):
    assert (
        award(
            student={
                "age": age,
                "in_HE": False,
                "in_FE": True,
                "age_started_or_accepted_current_education_or_training": start,
            }
        )
        == expected
    )


@pytest.mark.parametrize(
    "age,start,expected", [(18, 18, 1200), (19, 18, 1200), (19, 19, 0)]
)
def test_training(age, start, expected):
    assert (
        award(
            student={
                "age": age,
                "in_HE": False,
                "current_education": "TERTIARY",
                "is_in_approved_training": True,
                "age_started_or_accepted_current_education_or_training": start,
            }
        )
        == expected
    )


@pytest.mark.parametrize("year", [2021, 2022, 2026])
@pytest.mark.parametrize("qualifies", [False, True])
def test_one_liable_partner_has_196_days(year, qualifies):
    assert award(
        year, partner={"limited_capability_for_work_for_196_days": qualifies}
    ) == (1200 if qualifies else 0)


def test_short_spell_is_insufficient():
    assert (
        award(
            claim={
                "council_tax_reduction_applicant_has_limited_capability_for_work": True
            }
        )
        == 0
    )


@pytest.mark.parametrize("partner,expected", [(None, 1200), ({}, 0)])
def test_foster_placement(partner, expected):
    assert (
        award(
            partner=partner,
            child={
                "is_looked_after_by_local_authority": True,
                "scottish_council_tax_reduction_child_placement": "FOSTER_CARER",
            },
        )
        == expected
    )


@pytest.mark.parametrize(
    "element", ["WTC_disabled_element", "WTC_severely_disabled_element"]
)
@pytest.mark.parametrize("amount,expected", [(0, 0), (500, 1200)])
def test_tax_credit(element, amount, expected):
    assert (
        award(2023, partner={}, claim={"working_tax_credit": 1000, element: amount})
        == expected
    )


@pytest.mark.parametrize("amount,expected", [(0, 0), (4000, 1200)])
def test_unknown_incapacity_duration(amount, expected):
    assert award(2015, student={"incapacity_benefit": amount}) == expected


@pytest.mark.parametrize(
    "facts",
    [
        {"pays_rent_to_householder": True},
        {"has_other_council_tax_discount_disregard": True},
    ],
)
def test_no_second_adult(facts):
    assert award(adult=facts) == 0


def test_wales():
    assert award(region="WALES") == 1200


@pytest.mark.parametrize(
    "status,days,expected", [(1, False, 1200), (0, False, 0), (0, True, 1200)]
)
def test_incapacity_evidence(status, days, expected):
    assert (
        award(
            2015,
            student={
                "incapacity_benefit": 4000,
                "incapacity_benefit_long_term": status,
                "limited_capability_for_work_for_196_days": days,
            },
        )
        == expected
    )


@pytest.mark.parametrize("stage", ["UPPER_SECONDARY", "POST_SECONDARY"])
def test_non_advanced_course(stage):
    assert (
        award(student={"age": 20, "in_HE": False, "current_education": stage}) == 1200
    )


@pytest.mark.parametrize("benefit", ["income_support", "jsa_income", "esa_income"])
def test_legacy_benefit(benefit):
    assert award(2021, adult={}, benefits={benefit: 3000}) == 1200
