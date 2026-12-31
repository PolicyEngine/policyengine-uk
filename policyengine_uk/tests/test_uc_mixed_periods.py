"""UC reg 24(2) and NI reg 25(2) give priority to higher periods only."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.tests.test_uc_part_year import additions

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

MOBILITY = {"dla_m": 1575.60, "dla_m_category": "LOWER"}
STANDARD = {"pip_dl": 1994.20, "pip_dl_category": "STANDARD"}


def highest(amount):
    return {"dla_sc": amount, "dla_sc_category": "HIGHER"}


def test_dla_then_pip():
    # 13 weeks of highest care then 26 weeks of standard daily living.
    # 6 × £164.79 + 3 × £514.71 = £2,532.87.
    student = {"age": 16, "current_education": "UPPER_SECONDARY"}
    awards = student | highest(1489.80) | STANDARD
    assert additions(awards) == pytest.approx([988.7400, 1544.1300], abs=0.001)


@pytest.mark.parametrize(
    "awards, lower, higher",
    [
        (highest(2979.60) | MOBILITY, 988.7400, 3088.2600),
        (highest(2979.60) | STANDARD, 988.7400, 3088.2600),
        (highest(5959.20) | MOBILITY, 0.0000, 6176.5200),
        (highest(4469.40) | STANDARD, 494.3700, 4632.3900),
        (highest(5959.20) | {"pip_dl_category": "STANDARD"}, 0.0000, 6176.5200),
        (highest(2979.60) | STANDARD | {"is_blind": True}, 0.0000, 6176.5200),
        (
            STANDARD | {"meets_uc_higher_disabled_child_condition": True},
            0.0000,
            6176.5200,
        ),
        # Overlapping lower components count once, then add the next benefit.
        (
            {"dla_sc": 393.90, "dla_sc_category": "LOWER"}
            | {"dla_m": 787.80, "dla_m_category": "LOWER"}
            | STANDARD,
            1977.4800,
            0.0000,
        ),
        (
            highest(4469.40) | {"pip_dl": 2979.60, "pip_dl_category": "ENHANCED"},
            0.0000,
            6176.5200,
        ),
        (
            highest(2979.60)
            | MOBILITY
            | {"is_blind": False, "is_disabled_for_benefits": False, "pip_dl": 0},
            988.7400,
            3088.2600,
        ),
    ],
)
def test_priority_and_year_cap(awards, lower, higher):
    assert additions(awards) == pytest.approx([lower, higher], abs=0.001)


@pytest.mark.parametrize("penny", [-0.01, 0, 0.01])
def test_successive_awards_at_year_limit(penny):
    # Six higher months leave at most six lower months.
    awards = highest(2979.60) | STANDARD | {"pip_dl": 1994.20 + penny}
    lower = 988.7400 * min(1, (1994.20 + penny) / 1994.20)
    assert additions(awards) == pytest.approx([lower, 3088.2600], abs=0.001)


def test_scottish_transfer():
    awards = {
        "age": 17,
        "current_education": "UPPER_SECONDARY",
        "has_transferred_to_cdp": True,
        "cdp_care_category": "HIGHER",
        "cdp_care": 2979.60,
        "has_transferred_to_adp": True,
        "adp_daily_living_category": "STANDARD",
        "adp_daily_living": 1994.20,
    }
    assert additions(awards, "SCOTLAND") == pytest.approx(
        [988.7400, 3088.2600], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("weeks, expected", [(51, 38.0285), (52, 0.0000)])
def test_zero_rate_priority(weeks, expected, reverse):
    # £164.79 × 12 × (1 - weeks / 52), even when higher periods pay £0.
    reform = Reform.from_dict(
        {
            "gov.dwp.universal_credit.elements.child.severely_disabled.amount": {
                "2026-01-01.2026-12-31": 0
            }
        },
        country_id="uk",
    )
    awards = highest(114.60 * weeks) | MOBILITY
    people = {
        "parent": {"age": {2026: 35}, "is_benunit_head": {2026: True}},
        "first": {"age": {2026: 9}, **{k: {2026: v} for k, v in awards.items()}},
        "second": {"age": {2026: 8}, **{k: {2026: v} for k, v in STANDARD.items()}},
    }
    if reverse:
        people = dict(reversed(people.items()))
    members = list(people)
    sim = Simulation(
        situation={
            "people": {**people, "other": {"age": {2026: 40}}},
            "benunits": {"a": {"members": members}, "b": {"members": ["other"]}},
            "households": {
                "a": {"members": members, "region": {2026: "NORTHERN_IRELAND"}},
                "b": {"members": ["other"]},
            },
        },
        reform=reform,
    )
    condition = sim.calculate("meets_uc_higher_disabled_child_condition", 2026)
    assert condition.tolist() == [False, True, False, False]
    assert sim.calculate("uc_disability_elements", 2026).tolist() == pytest.approx(
        [expected + 988.7400, 0.0000], abs=0.001
    )
