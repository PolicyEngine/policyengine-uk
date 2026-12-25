"""Tax credits qualified for Scottish Child Payment until they ended (#3440).

SSI 2020/351 regulation 14(a) and (g) listed child tax credit and working tax
credit until SSI 2025/195 regulation 5(3) removed them on 23 June 2025. The last
awards ended on 5 April 2025.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

# Weekly rate times 52: £10, £25, £26.70. The rate changed during 2022-23 (#3438).
YEARLY = {2021: 520, 2023: 1_300, 2024: 1_388.40}
AWARDS = ["child_tax_credit", "working_tax_credit"]


def payments(year, families, region="SCOTLAND", reform=None):
    """``families`` is a list of (adult ages, child ages, benefit unit inputs).
    All families share one household."""
    people, benunits = {}, {}
    for f, (adults, children, inputs) in enumerate(families):
        members = []
        for i, age in enumerate([*adults, *children]):
            name = f"f{f}p{i}"
            people[name] = {"age": {year: age}}
            members.append(name)
        benunits[f"b{f}"] = {
            "members": members,
            **{key: {year: value} for key, value in inputs.items()},
        }
    situation = {
        "people": people,
        "benunits": benunits,
        "households": {"h": {"members": list(people), "region": {year: region}}},
    }
    simulation = Simulation(situation=situation, reform=reform)
    return simulation.calculate("scottish_child_payment", year)


def award(name, amount=2_000):
    return {"universal_credit": 0, **{a: 0 for a in AWARDS}, name: amount}


@pytest.mark.parametrize("name", AWARDS)
def test_lone_parent_on_tax_credits_in_2024_25(name):
    # £26.70 x 52 = £1,388.40.
    result = payments(2024, [([30], [5], award(name))])
    np.testing.assert_allclose(result, [0, 1_388.40], atol=0.01)


@pytest.mark.parametrize("name", AWARDS)
@pytest.mark.parametrize("year", [2025, 2026])
def test_no_payment_after_tax_credits_ended(name, year):
    np.testing.assert_allclose(payments(year, [([30], [5], award(name))]), 0)


@pytest.mark.parametrize("name", AWARDS)
@pytest.mark.parametrize("year", sorted(YEARLY))
def test_each_year_and_age(name, year):
    # A couple with children of 5 and 15, and one of 16, who is too old.
    # The limit was 6 in 2021-22 and 16 later.
    result = payments(year, [([30, 31], [5, 15, 16], award(name))])
    older = YEARLY[year] if year >= 2023 else 0
    np.testing.assert_allclose(result, [0, 0, YEARLY[year], older, 0], atol=0.01)


def test_nil_award_and_second_family_do_not_qualify():
    # Regulation 15(1)(b): an award of £0 is no award. The second family's
    # credit does not pass to the first family's child.
    families = [
        ([30], [5], award("child_tax_credit", 0)),
        ([40], [7], award("child_tax_credit", 1)),
    ]
    result = payments(2024, families)
    np.testing.assert_allclose(result, [0, 0, 0, 1_388.40], atol=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_only_in_scotland(region):
    result = payments(2024, [([30], [5], award("child_tax_credit"))], region)
    np.testing.assert_allclose(result, 0)


def test_a_reform_can_remove_child_tax_credit_from_the_list():
    path = (
        "gov.social_security_scotland.scottish_child_payment."
        "qualifying_benefits.child_tax_credit"
    )
    families = [([30], [5], award("child_tax_credit"))]
    result = payments(2024, families, reform={path: {"2024": False}})
    np.testing.assert_allclose(result, 0)


def test_drawn_families_in_2024_25():
    rng = np.random.default_rng(2024)
    families, expected = [], []
    for _ in range(60):
        adults = [int(a) for a in rng.integers(20, 60, rng.integers(1, 3))]
        children = [int(a) for a in rng.integers(0, 18, rng.integers(1, 5))]
        name = str(rng.choice([*AWARDS, "universal_credit", "none"]))
        inputs = {"universal_credit": 0, **{a: 0 for a in AWARDS}}
        inputs.update(income_support=0, pension_credit=0)
        if name != "none":
            inputs[name] = float(rng.integers(1, 9_000))
        families.append((adults, children, inputs))
        expected += [0] * len(adults)
        expected += [1_388.40 * (name != "none" and age < 16) for age in children]
    np.testing.assert_allclose(payments(2024, families), expected, atol=0.01)
