"""The High Income Child Benefit Charge falls on the parent or their partner.

ITEPA 2003 s. 681B: the person charged is entitled to the Child Benefit
(condition A) or is the partner of that person (condition B), whichever has
the higher adjusted net income. A child is neither. s. 681C: 1% for each £100
above £50,000 to 2023-24, and each £200 above £60,000 from 2024-25, with the
benefit, the percentage and the charge each rounded down.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

# The weekly rate for an only child, SI 2006/965 reg 2(1)(a).
ONLY_CHILD = {
    2015: 20.70,
    2016: 20.70,
    2017: 20.70,
    2018: 20.70,
    2019: 20.70,
    2020: 21.05,
    2021: 21.15,
    2022: 21.80,
    2023: 24.00,
    2024: 25.60,
    2025: 26.05,
    2026: 27.05,
}


def simulate(year, families, variables, reform=None, scenario=None):
    """One simulation of many households: each is (region, benefit units), and
    a benefit unit is a list of people's inputs. Returns each variable's
    values, and (household, benefit unit, person) for each person."""
    people, benunits, households, index = {}, {}, {}, []
    for h, (region, units) in enumerate(families):
        members = []
        for b, unit in enumerate(units):
            names = [f"p{h}_{b}_{i}" for i in range(len(unit))]
            for i, (name, inputs) in enumerate(zip(names, unit)):
                people[name] = {k: {year: v} for k, v in inputs.items()}
                index.append((h, b, i))
            benunits[f"b{h}_{b}"] = {"members": names}
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    sim = Simulation(situation=situation, reform=reform, scenario=scenario)
    return {v: np.asarray(sim.calculate(v, year)) for v in variables}, index


NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")


def parent(pay, age=40):
    return dict(
        age=age,
        employment_income=pay,
        is_parent=True,
        is_claimant_or_partner=True,
    )


def daughter(pay, **inputs):
    """Aged 17 and at school."""
    return dict(
        age=17,
        employment_income=pay,
        current_education="UPPER_SECONDARY",
        is_claimant_or_partner=False,
        **inputs,
    )


def test_a_childs_income_brings_no_charge():
    """2026-27, Child Benefit £27.05 x 52 = £1,406.60.

    A parent on £30,000 whose daughter earns £90,000: no charge. A parent on
    £70,000 with the same daughter: 50% of £1,406 = £703, on the parent. The
    model used to charge the daughter £1,406 in both."""
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[parent(30_000), daughter(90_000)]]),
            ("LONDON", [[parent(70_000), daughter(90_000)]]),
        ],
        ["CB_HITC", "child_benefit"],
    )
    assert result["child_benefit"] == pytest.approx([1_406.60] * 2, abs=0.01)
    assert result["CB_HITC"].tolist() == [0, 0, 703, 0]


def test_a_childs_income_does_not_keep_a_family_opted_out():
    """An opted-out family resumes payment when the charge is under 100%. The
    parent's income of £30,000 brings none, whatever the daughter earns."""
    people = {
        "parent": {k: {2026: v} for k, v in parent(30_000).items()},
        "daughter": {k: {2026: v} for k, v in daughter(90_000).items()},
    }
    members = list(people)
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "b": {"members": members, "child_benefit_opts_out": {2026: True}}
            },
            "households": {"h": {"members": members}},
        }
    )
    assert sim.calculate("child_benefit", 2026)[0] == pytest.approx(1_406.60, abs=0.01)


@pytest.mark.parametrize("year", ONLY_CHILD)
def test_random_families_match_the_statute(year):
    start, step = (50_000, 100) if year < 2024 else (60_000, 200)
    benefit = int(round(ONLY_CHILD[year] * 52, 2))
    rng = np.random.default_rng(year)
    # Zero, a loss, the exact threshold, a pound under and on the first step,
    # the exact end of the taper, and anything between and beyond.
    edges = [0, -5_000, start, start + step - 1, start + step, start + 100 * step]

    def income():
        if rng.random() < 0.5:
            return int(rng.choice(edges))
        return int(rng.integers(0, 150_000))

    families, charged = [], {}
    for h in range(100):
        units = []
        for b in range(1 + h % 2):
            # Different ages, so that equal incomes have one answer.
            parents = [parent(0, age=45), parent(0, age=35)][: rng.integers(1, 3)]
            pay = [income() for _ in parents]
            for p, amount in zip(parents, pay):
                p.pop("employment_income")
                source = "property_income" if amount >= 0 else "self_employment_income"
                p[source] = amount
            top = max(pay)
            points = min(max(top - start, 0) // step, 100)
            charged[h, b] = (pay.index(top), benefit * points // 100)
            units.append(parents + [daughter(income() if rng.random() < 0.7 else 0)])
        families.append((NATIONS[h % 4], units))
    result, index = simulate(year, families, ["CB_HITC", "adjusted_net_income"])
    for (h, b, i), charge in zip(index, result["CB_HITC"]):
        who, amount = charged[h, b]
        assert charge == (amount if i == who else 0), (families[h][1][b], i)


def test_a_much_younger_partner_entered_without_a_role_is_charged():
    """Aged 52 on £20,000 and 30 on £90,000 with a child of 5: the model takes
    the younger for a grown-up child, but still charges them all of £1,406."""
    result, _ = simulate(
        2026,
        [
            (
                "LONDON",
                [
                    [
                        dict(age=52, employment_income=20_000),
                        dict(age=30, employment_income=90_000),
                        dict(age=5),
                    ]
                ],
            )
        ],
        ["CB_HITC"],
    )
    assert result["CB_HITC"].tolist() == [0, 1_406, 0]


def test_a_grown_up_child_is_not_charged_when_the_parents_are_known():
    """A daughter of 24 on £90,000. With the parent of 50 on £70,000 marked as
    the claimant, the parent pays 50%, £703. With two parents flagged, on
    £62,000 and £20,000, the first pays 10%, £140."""
    grown_up = dict(age=24, employment_income=90_000)
    young = dict(age=5)
    marked = [
        parent(70_000, age=50),
        dict(grown_up, is_claimant_or_partner=False),
        dict(young, is_claimant_or_partner=False),
    ]
    flagged = [
        dict(age=50, employment_income=62_000, is_parent=True),
        dict(age=48, employment_income=20_000, is_parent=True),
        grown_up,
        young,
    ]
    for unit, expected in ((marked, [703, 0, 0]), (flagged, [140, 0, 0, 0])):
        result, _ = simulate(2026, [("LONDON", [unit])], ["CB_HITC"])
        assert result["CB_HITC"].tolist() == expected


def test_claimants_supplied_for_one_household_leave_another_alone():
    """The second household supplies no claimant. Its 19-year-old at school
    earns £90,000 and is still not charged; the parent, on £30,000, owes
    nothing."""
    pupil = dict(
        age=19,
        employment_income=90_000,
        current_education="UPPER_SECONDARY",
        age_started_or_accepted_current_education_or_training=17,
    )
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[parent(70_000), daughter(0)]]),
            ("LONDON", [[dict(age=50, employment_income=30_000), pupil]]),
        ],
        ["CB_HITC"],
    )
    assert result["CB_HITC"].tolist() == [703, 0, 0, 0]


def test_the_elder_is_charged_when_incomes_are_equal():
    result, _ = simulate(
        2026,
        [("LONDON", [[parent(90_000, age=35), parent(90_000, age=40), daughter(0)]])],
        ["CB_HITC"],
    )
    assert result["CB_HITC"].tolist() == [0, 1_406, 0]


def test_the_claimant_is_charged_when_incomes_are_equal():
    """2026-27, £70,000 each and a child of 5. The younger partner reports the
    Child Benefit, and neither income exceeds the other, so only they are
    liable (s. 681B(3)(b) and (4)(c)): 50% of £1,406. A daughter of 17 on the
    same income, who is neither claimant nor partner, never is."""
    claimant = dict(parent(70_000, 35), child_benefit_reported=1_406)
    # The same income in two parts, which 32-bit sums can hold a little off.
    partner = dict(parent(27_859.89, 40), dividend_income=42_140.11)
    child = {"age": 5, "is_claimant_or_partner": False}
    families = [
        ("LONDON", [[claimant, partner, child]]),
        ("SCOTLAND", [[partner, claimant, child]]),
        ("WALES", [[child, partner, claimant]]),
        ("NORTHERN_IRELAND", [[daughter(70_000), partner, claimant, child]]),
    ]
    result, index = simulate(2026, families, ["CB_HITC", "age"])
    charged = result["CB_HITC"] > 0
    assert result["age"][charged].tolist() == [35] * 4
    # The last family also gets £17.90 x 52 for the second child: half of
    # £2,337 is £1,168.50, and the charge drops the pence.
    assert result["CB_HITC"][charged].tolist() == [703, 703, 703, 1_168]


def test_the_household_income_reform_charges_a_parent():
    """The reform counts the parent's £30,000 and not the pupil's £34,000.
    That is below £60,000, so there is no charge."""
    result, _ = simulate(
        2026,
        [("LONDON", [[parent(30_000), daughter(34_000)]])],
        ["CB_HITC"],
        scenario=Scenario(
            applied_before_data_load=True,
            parameter_changes={
                "gov.contrib.conservatives.cb_hitc_household": {"2025": True}
            },
        ),
    )
    assert result["CB_HITC"].tolist() == [0, 0]


def test_joint_charge_on_the_parent_excludes_the_pupil():
    """(£70,000 - £60,000) / £200 gives 50% of £1,406, or £703."""
    result, _ = simulate(
        2026,
        [("LONDON", [[parent(70_000), daughter(34_000)]])],
        ["CB_HITC"],
        scenario=Scenario(
            applied_before_data_load=True,
            parameter_changes={
                "gov.contrib.conservatives.cb_hitc_household": {"2025": True}
            },
        ),
    )
    assert result["CB_HITC"] == pytest.approx([703, 0], abs=0.01)


@pytest.mark.parametrize("key", ("2026", "2026-01-01.2100-12-31"))
def test_the_household_income_reform_from_2026_charges_and_opts_out_alike(key):
    """Two parents on £50,000 who opt out of payment above the full charge. On
    their joint £100,000 the family is not paid. With no opt-out it is paid
    £1,406.60 and charged £1,406. In 2025-26 nothing changes: £26.05 x 52."""
    couple = [parent(50_000), parent(50_000), {"age": 5}]
    path = "gov.contrib.conservatives.cb_hitc_household"
    for opts_out, benefit, charge in ((True, 0, 0), (False, 1_406.60, 1_406)):
        people = {
            f"p{i}": {k: {2025: v} for k, v in m.items()} for i, m in enumerate(couple)
        }
        situation = {
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "child_benefit_opts_out": {2025: opts_out},
                }
            },
            "households": {"home": {"members": list(people)}},
        }
        for person in people.values():
            if "employment_income" in person:
                person["employment_income"][2026] = 50_000
        simulation = Simulation(situation=situation, reform={path: {key: True}})
        paid = [simulation.calculate("child_benefit", y)[0] for y in (2025, 2026)]
        charged = [simulation.calculate("CB_HITC", y).sum() for y in (2025, 2026)]
        assert paid == pytest.approx([1_354.60, benefit], abs=0.01)
        assert charged == [0, charge]


def test_any_adult_can_be_charged_when_nobody_is_flagged_as_a_parent():
    """A grandparent, two parents and a child, entered without roles. The model
    takes the two eldest for the couple, which leaves out the parent on
    £90,000. Marked as parents, the same two are the couple."""
    ages = ((58, 10_000), (40, 20_000), (38, 90_000))
    plain = [dict(age=age, employment_income=pay) for age, pay in ages]
    marked = [plain[0], *(dict(m, is_parent=True) for m in plain[1:])]
    for adults in (plain, marked):
        result, _ = simulate(2026, [("LONDON", [[*adults, {"age": 5}]])], ["CB_HITC"])
        assert result["CB_HITC"].tolist() == [0, 0, 1_406, 0]


def test_a_couples_grown_up_child_is_not_charged_without_flags():
    """The member of 22 is over 20 years younger than both of the couple, 45 and
    43, so is taken for their child."""
    pay = ((45, 20_000), (43, 10_000), (22, 90_000))
    family = [dict(age=age, employment_income=amount) for age, amount in pay]
    result, _ = simulate(2026, [("LONDON", [[*family, {"age": 5}]])], ["CB_HITC"])
    assert result["CB_HITC"].tolist() == [0, 0, 0, 0]


def test_a_reform_to_the_threshold_reads_the_parent():
    """With the taper from £20,000 to £40,000, £30,000 is charged 50%: £703."""
    band = "gov.hmrc.income_tax.charges.CB_HITC.phase_out_"
    result, _ = simulate(
        2026,
        [("LONDON", [[parent(30_000), daughter(90_000)]])],
        ["CB_HITC"],
        reform={band + "start": {"2026": 20_000}, band + "end": {"2026": 40_000}},
    )
    assert result["CB_HITC"].tolist() == [703, 0]


@pytest.mark.parametrize(
    "claimant_age, age, inputs, charge",
    [
        (25, 15, {}, 0),
        # At 16 the September rule normally still qualifies the young person.
        (25, 16, {}, 0),
        (25, 16, {"is_before_first_september_following_16th_birthday": False}, 1_406),
        (25, 17, {}, 1_406),
        (25, 18, {}, 1_406),
        (25, 19, {}, 1_406),
        (32, 17, {}, 1_406),
        (33, 17, {}, 0),
        (34, 17, {}, 0),
        (25, 17, {"current_education": "UPPER_SECONDARY"}, 0),
        (25, 17, {"is_claimant_or_partner": True}, 1_406),
        (25, 17, {"is_claimant_or_partner": False}, 0),
        (25, 17, {"is_hbai_dependent_child": True}, 0),
    ],
)
def test_young_partner_charge(claimant_age, age, inputs, charge):
    """At £90,000 a partner pays the full £27.05 × 52 rounded down."""
    claimant = dict(age=claimant_age, employment_income=20_000)
    if "is_claimant_or_partner" in inputs:
        claimant["is_claimant_or_partner"] = True
    other = dict(age=age, employment_income=90_000, **inputs)
    other.setdefault("current_education", "NOT_IN_EDUCATION")
    result, _ = simulate(
        2026,
        [("LONDON", [[claimant, other, {"age": 0}]])],
        ["CB_HITC"],
    )
    assert result["CB_HITC"] == pytest.approx([0, charge, 0], abs=0.01)


def test_another_familys_roles_do_not_exclude_a_young_partner():
    """The second family's partner pays the full £1,406 on £90,000."""
    partner = dict(
        age=17, employment_income=90_000, current_education="NOT_IN_EDUCATION"
    )
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[parent(30_000), daughter(0)]]),
            ("LONDON", [[dict(age=25, employment_income=20_000), partner, {"age": 0}]]),
        ],
        ["CB_HITC"],
    )
    assert result["CB_HITC"] == pytest.approx([0, 0, 0, 1_406, 0], abs=0.01)
