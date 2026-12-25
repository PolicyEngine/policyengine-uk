"""Scottish Child Payment's changes within a year (issue #3438).

SSI 2020/351 regulation 20 and 18(b): £10 a week for children under 6, paid from
16 February 2021 (regulations 24 and 25: the day after the 14 weeks from 9
November 2020); £20 from 1 April 2022; £25 and under 16 from 14 November 2022
(SSI 2022/336). The model's year has 52 weeks.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

UNDER_SIX = {
    2019: 0,
    2020: 70,  # 7 x £10
    2021: 520,  # 52 x £10
    2022: 1_140,  # 32 x £20 + 20 x £25
    2023: 1_300,  # 52 x £25
    2024: 1_388.40,
    2025: 1_411.80,
    2026: 1_466.40,
}
SIX_TO_FIFTEEN = {**UNDER_SIX, 2020: 0, 2021: 0, 2022: 500}  # 20 x £25
SCP = "gov.social_security_scotland.scottish_child_payment"


def simulate(year, families, region="SCOTLAND", reform=None, together=False):
    """``families`` is a list of (member inputs, benefit unit inputs)."""
    people, benunits, households = {}, {}, {}
    for f, (members, inputs) in enumerate(families):
        names = [f"f{f}p{i}" for i in range(len(members))]
        for name, member in zip(names, members):
            people[name] = {key: {year: value} for key, value in member.items()}
        benunits[f"b{f}"] = {
            "members": names,
            **{key: {year: value} for key, value in inputs.items()},
        }
        households[f"h{f}"] = {"members": names, "region": {year: region}}
    if together:
        households = {"h": {"members": list(people), "region": {year: region}}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def payments(year, families, **options):
    return simulate(year, families, **options).calculate("scottish_child_payment", year)


def ages(*values):
    return [{"age": value} for value in values]


ON_UC = {"universal_credit": 5_000}


@pytest.mark.parametrize("year", sorted(UNDER_SIX))
def test_exact_ages_in_each_year(year):
    young, older = UNDER_SIX[year], SIX_TO_FIFTEEN[year]
    result = payments(year, [(ages(30, 31, 0, 5, 6, 15, 16), ON_UC)])
    np.testing.assert_allclose(result, [0, 0, young, young, older, older, 0], atol=0.01)


@pytest.mark.parametrize("year", [2020, 2022])
def test_a_second_family_does_not_share_the_award(year):
    families = [(ages(30, 5, 10), {"universal_credit": 0}), (ages(40, 4, 11), ON_UC)]
    expected = [0, 0, 0, 0, UNDER_SIX[year], SIX_TO_FIFTEEN[year]]
    result = payments(year, families, together=True)
    np.testing.assert_allclose(result, expected, atol=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("year", [2020, 2022])
def test_only_in_scotland(region, year):
    result = payments(year, [(ages(30, 5, 10), ON_UC)], region=region)
    np.testing.assert_allclose(result, 0)


def test_take_up_applies_to_the_whole_year():
    members = [{"age": 30}, {"age": 10, "would_claim_scp": False}, {"age": 10}]
    np.testing.assert_allclose(payments(2022, [(members, ON_UC)]), [0, 0, 500])


def test_eligibility_flags_cover_part_years():
    simulation = simulate(2022, [(ages(30, 5, 10, 16), ON_UC)])
    assert simulation.calculate("is_scp_eligible", 2022).tolist() == [
        False,
        True,
        True,
        False,
    ]


def test_reforms_of_the_year():
    family = [(ages(30, 5, 10), ON_UC)]
    # No November change: 52 weeks at £20 for under-sixes.
    result = payments(2022, family, reform={f"{SCP}.later_terms.weeks": {"2022": 0}})
    np.testing.assert_allclose(result, [0, 1_040, 0])
    # £40 from November: 32 x £20 + 20 x £40 = £1,440, and 20 x £40 = £800.
    result = payments(2022, family, reform={f"{SCP}.later_terms.amount": {"2022": 40}})
    np.testing.assert_allclose(result, [0, 1_440, 800])
    # £30 until November: 32 x £30 + 20 x £25 = £1,460.
    result = payments(2022, family, reform={f"{SCP}.amount": {"2022": 30}})
    np.testing.assert_allclose(result, [0, 1_460, 500])


def test_baby_bonus_reform_keeps_the_november_change():
    from policyengine_uk.reforms.scotland import scottish_child_payment_reform

    family = [(ages(30, 0, 5, 10), ON_UC)]
    result = payments(
        2022, family, reform=scottish_child_payment_reform.scottish_child_payment_reform
    )
    np.testing.assert_allclose(result, [0, 1_140, 1_140, 500])


def test_baby_bonus_covers_only_the_weeks_the_scheme_pays():
    path = "gov.contrib.scotland.scottish_child_payment"
    reform = {
        f"{path}.in_effect": {"2020-01-01.2030-12-31": True},
        f"{path}.under_one": {"2020-01-01.2030-12-31": 40},
    }
    family = [(ages(30, 0, 5), ON_UC)]
    # 2020-21: 7 x £40 = £280, and 7 x £10. 2022-23: 52 x £40 = £2,080.
    result = payments(2020, family, reform=reform)
    np.testing.assert_allclose(result, [0, 280, 70], atol=0.01)
    result = payments(2022, family, reform=reform)
    np.testing.assert_allclose(result, [0, 2_080, 1_140], atol=0.01)


@pytest.mark.parametrize("year", [2020, 2021, 2022, 2023])
def test_drawn_families(year):
    rng = np.random.default_rng(year)
    families, expected = [], []
    for _ in range(80):
        adults = rng.integers(20, 60, rng.integers(1, 3)).tolist()
        children = rng.integers(0, 19, rng.integers(1, 5)).tolist()
        award = float(rng.choice([0, 0.01, 1, 9_000]))
        inputs = {"universal_credit": award}
        for name in ("child_tax_credit", "working_tax_credit", "income_support"):
            inputs[name] = 0
        families.append((ages(*adults, *children), inputs))
        expected += [0] * len(adults)
        for age in children:
            rate = UNDER_SIX if age < 6 else SIX_TO_FIFTEEN if age < 16 else {}
            expected.append(rate.get(year, 0) * (award > 0))
    np.testing.assert_allclose(payments(year, families), expected, atol=0.01)
