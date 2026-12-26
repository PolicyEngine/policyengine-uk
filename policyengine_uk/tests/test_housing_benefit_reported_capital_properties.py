"""Housing Benefit counts a family's own recorded savings.

The council counts the whole of the claimant's and partner's own capital (SI
2006/213 regs 25 and 44, SI 2006/214 regs 23 and 44; Northern Ireland: SR
2006/405 regs 22 and 41, SR 2006/406 regs 21 and 42), up to a £16,000 limit
(regs 43 and 43; NI regs 40 and 41). `benunit_reported_capital` records a
family's savings and investments; -1 means no record.

Rules, for homes of one to three families:

1. A family with a record has that amount, plus its share of land and property.
2. The records, less their families' own Lifetime ISAs, come off the home's
   savings and investments, which never include a Lifetime ISA. The families
   without a record share the rest by their claimants and partners.
3. A home with no record keeps the shares by claimants and partners.
4. A record in one home changes nothing in another home.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

YEAR = 2026
PROPERTY_SETTINGS = settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
# £7,200 rent less the lowest non-dependant deduction, £20.40 a week.
FULL_AWARD = 7_200 - 20.40 * 52


def parents_and_son(savings, own, pension=9_500, country="ENGLAND", **son):
    """Parents of 80 and 71 who rent from the council, with a grown son."""
    couple = {"age": {YEAR: 80}, "private_pension_income": {YEAR: pension}}
    benunits = {"parents": {"members": ["mother", "father"]}, "son": {"members": "son"}}
    for name, amount in own.items():
        benunits[name]["benunit_reported_capital"] = {YEAR: amount}
    return Simulation(
        situation={
            "people": {
                "mother": couple,
                "father": {**couple, "age": {YEAR: 71}},
                "son": {
                    "age": {YEAR: 40},
                    "employment_income": {YEAR: 30_000},
                    **{name: {YEAR: amount} for name, amount in son.items()},
                },
            },
            "benunits": benunits,
            "households": {
                "home": {
                    "members": ["mother", "father", "son"],
                    "country": {YEAR: country},
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                    "rent": {YEAR: 7_200},
                    "savings": {YEAR: savings},
                }
            },
        }
    )


def capital_and_award(sim):
    return [
        sim.calculate(name, YEAR)[0]
        for name in ("housing_benefit_assessable_capital", "housing_benefit")
    ]


def test_parents_with_all_the_savings_are_over_the_limit():
    """£20,000 is over £16,000. Two thirds of it, £13,333.33, is not."""
    sim = parents_and_son(20_000, {"parents": 20_000, "son": 0}, pension=9_000)
    assert sim.calculate("in_receipt_of_guarantee_credit", YEAR)[0] == 0
    assert capital_and_award(sim) == [20_000, 0]


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("own, award", [(16_000, FULL_AWARD), (16_000.01, 0)])
def test_pension_age_limit(country, own, award):
    """Pensions of £19,000 are above the £18,889 minimum guarantee, so no
    Guarantee Credit disregards the capital. With £624 of tariff income they
    stay below the £19,934.20 applicable amount."""
    sim = parents_and_son(own, {"parents": own, "son": 0}, country=country)
    assert capital_and_award(sim) == pytest.approx([own, award], abs=0.005)


@pytest.mark.parametrize(
    "own",
    [{"parents": 6_000, "son": 24_000}, {"son": 24_000}, {"parents": 6_000}],
    ids=["both", "son only", "parents only"],
)
def test_parents_with_less_than_their_share(own):
    """The parents have £6,000 of the home's £30,000. Two thirds, £20,000,
    would be over the limit."""
    sim = parents_and_son(30_000, own)
    assert capital_and_award(sim) == pytest.approx([6_000, FULL_AWARD], abs=0.005)
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 24_000


@pytest.mark.parametrize(
    "savings, award", [(16_000, FULL_AWARD), (16_000.01, 0), (25_000, 0)]
)
def test_a_sons_lifetime_isa_leaves_the_parents_savings_alone(savings, award):
    """The parents hold all the savings and have no record. The son has only
    a £12,000 Lifetime ISA, which pays out 75% before 60: £9,000."""
    sim = parents_and_son(savings, {"son": 9_000}, lifetime_isa_balance=12_000)
    assert capital_and_award(sim) == pytest.approx([savings, award], abs=0.005)
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 9_000


def test_a_sons_savings_beside_his_lifetime_isa_come_off_the_home():
    """The son has £14,000 of the home's £24,000, and the Lifetime ISA."""
    sim = parents_and_son(24_000, {"son": 23_000}, lifetime_isa_balance=12_000)
    assert capital_and_award(sim) == pytest.approx([10_000, FULL_AWARD], abs=0.005)
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 23_000


@pytest.mark.parametrize("savings, award", [(17_000, FULL_AWARD), (17_000.01, 0)])
def test_each_lifetime_isa_pays_out_whole_pence(savings, award):
    # The son has £1,000 and each partner a Lifetime ISA of £1,000.03, which
    # pays out £750.02: £2,500.04. The parents own the rest of the savings,
    # £16,000 or a penny more, with no entry.
    isa = {"lifetime_isa_balance": {YEAR: 1_000.03}, "employment_income": {YEAR: 0}}
    parent = {"private_pension_income": {YEAR: 9_500}}
    sim = Simulation(
        situation={
            "people": {
                "mother": {**parent, "age": {YEAR: 80}},
                "father": {**parent, "age": {YEAR: 71}},
                "son": {**isa, "age": {YEAR: 40}},
                "partner": {**isa, "age": {YEAR: 37}},
            },
            "benunits": {
                "parents": {"members": ["mother", "father"]},
                "son": {
                    "members": ["son", "partner"],
                    "benunit_reported_capital": {YEAR: 2_500.04},
                },
            },
            "households": {
                "home": {
                    "members": ["mother", "father", "son", "partner"],
                    "country": {YEAR: "ENGLAND"},
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                    "rent": {YEAR: 7_200},
                    "savings": {YEAR: savings},
                }
            },
        }
    )
    assert capital_and_award(sim) == pytest.approx([savings - 1_000, award], abs=0.004)


@pytest.mark.parametrize(
    "savings, own, award",
    [
        # £17,000 in shares that cost nothing to sell count in full (SI 2006/214
        # reg. 45(a)); less 10% they would be under the limit.
        (29_000, 17_000, 0),
        (29_000, 15_300, FULL_AWARD),
        # Of £20,000, £10,000 is a payment for a personal injury, which the
        # council disregards (SI 2006/214 Sch. 6 para. 17).
        (10_000, 10_000, FULL_AWARD),
        (20_000, 20_000, 0),
    ],
)
def test_an_entry_counts_as_it_stands(savings, own, award):
    sim = parents_and_son(savings, {"parents": own, "son": savings - own})
    assert capital_and_award(sim) == pytest.approx([own, award], abs=0.004)


def test_pension_age_tariff_income_reads_the_familys_own_savings():
    """£12,001 is five steps of £500 or part above £10,000: £260 a year.
    Income is £20,260, £325.80 above £19,934.20, and 65% of that is £211.77."""
    sim = parents_and_son(12_001, {"parents": 12_001, "son": 0}, pension=10_000)
    assert sim.calculate("housing_benefit_tariff_income", YEAR)[0] == 260
    assert capital_and_award(sim) == pytest.approx(
        [12_001, FULL_AWARD - 211.77], abs=0.005
    )


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("own, eligible", [(16_000, True), (16_000.01, False)])
def test_working_age_limit_and_tariff_income(country, own, eligible):
    """A lone tenant who keeps an existing award, and a lodger with nothing."""
    sim = Simulation(
        situation={
            "people": {
                "tenant": {
                    "age": {YEAR: 40},
                    "housing_benefit_reported": {YEAR: 1},
                },
                "lodger": {"age": {YEAR: 30}},
            },
            "benunits": {
                "tenant": {
                    "members": "tenant",
                    "would_claim_uc": {YEAR: False},
                    "benunit_reported_capital": {YEAR: own},
                },
                "lodger": {
                    "members": "lodger",
                    "would_claim_uc": {YEAR: False},
                    "benunit_reported_capital": {YEAR: 0},
                },
            },
            "households": {
                "home": {
                    "members": ["tenant", "lodger"],
                    "country": {YEAR: country},
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                    "rent": {YEAR: 6_000},
                    "savings": {YEAR: own},
                }
            },
        }
    )
    assert not sim.calculate("housing_benefit_pension_age_regulations_apply", YEAR)[0]
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[0] == np.float32(
        own
    )
    assert sim.calculate("housing_benefit_eligible", YEAR)[0] == eligible
    if eligible:
        # 40 steps of £250 above £6,000, at £1 a week.
        assert sim.calculate("housing_benefit_tariff_income", YEAR)[0] == 40 * 52


money = st.integers(0, 4_000_000).map(lambda pence: pence / 100)


@st.composite
def homes(draw):
    families = [
        {
            "ages": draw(
                st.lists(st.sampled_from([25, 45, 70, 82]), min_size=1, max_size=2)
            ),
            "children": draw(st.integers(0, 2)),
            "own": draw(st.one_of(st.just(-1), st.just(0), money)),
            "cash_isa": draw(st.one_of(st.just(0), money)),
            "lifetime_isas": draw(
                st.lists(
                    st.sampled_from([0, 0, 4_000, 1_000.03, 2_345.67]),
                    min_size=2,
                    max_size=2,
                )
            ),
            "child_isa": draw(st.sampled_from([0, 0, 1_500.55])),
        }
        for _ in range(draw(st.integers(1, 3)))
    ]
    return {
        "families": families,
        "savings": draw(money),
        "unit_and_investment_trusts": draw(st.sampled_from([0, 0, 7_000.35])),
        "directly_held_shares": draw(st.sampled_from([0, 0, 3_000.45])),
        "owned_land": draw(st.sampled_from([0, 0, 5_000.15])),
    }


def simulate(population):
    people, benunits, households = {}, {}, {}
    for h, home in enumerate(population):
        everyone = []
        for f, family in enumerate(home["families"]):
            names = []
            for i, age in enumerate(family["ages"]):
                names.append(f"adult_{h}_{f}_{i}")
                people[names[-1]] = {
                    "age": {YEAR: age},
                    "is_claimant_or_partner": {YEAR: True},
                    "cash_isa_balance": {YEAR: family["cash_isa"] if i == 0 else 0},
                    "lifetime_isa_balance": {YEAR: family["lifetime_isas"][i]},
                }
            for i in range(family["children"]):
                names.append(f"child_{h}_{f}_{i}")
                people[names[-1]] = {
                    "age": {YEAR: 5 + i},
                    "is_claimant_or_partner": {YEAR: False},
                    "cash_isa_balance": {YEAR: family["child_isa"] if i == 0 else 0},
                }
            # Without Universal Credit or Pension Credit, no passport or
            # Pension Credit assessment takes the place of the calculation.
            benunits[f"family_{h}_{f}"] = {
                "members": names,
                "would_claim_uc": {YEAR: False},
                "would_claim_pc": {YEAR: False},
                "benunit_reported_capital": {YEAR: family["own"]},
            }
            everyone += names
        households[f"home_{h}"] = {
            "members": everyone,
            **{k: {YEAR: v} for k, v in home.items() if k != "families"},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def isas(family):
    """The first adult's cash ISA and what each adult's Lifetime ISA pays out,
    each a whole number of pence."""
    return family["cash_isa"] + sum(
        round(balance * (1 if age >= 60 else 0.75), 2)
        for age, balance in zip(family["ages"], family["lifetime_isas"])
    )


def hb_capital(population):
    return simulate(population).calculate("housing_benefit_assessable_capital", YEAR)


def without_records(home):
    return {**home, "families": [{**f, "own": -1} for f in home["families"]]}


@PROPERTY_SETTINGS
@given(st.lists(homes(), min_size=5, max_size=30))
def test_savings_and_investments_count_as_for_universal_credit(population):
    # No Lifetime ISAs: Universal Credit takes a whole record off the home's
    # savings, the family's Lifetime ISA included.
    sim = simulate(
        [
            {
                **home,
                "owned_land": 0,
                "families": [{**f, "lifetime_isas": [0, 0]} for f in home["families"]],
            }
            for home in population
        ]
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_assessable_capital", YEAR),
        sim.calculate("uc_assessable_capital", YEAR),
    )


@PROPERTY_SETTINGS
@given(st.lists(homes(), min_size=5, max_size=30))
def test_the_only_family_without_a_record_keeps_its_own(population):
    """Each family's savings are known here, and every family but the first
    records them with its ISAs. What is left is the first family's own."""
    known, expected = [], []
    for home in population:
        families = []
        for family in home["families"]:
            own = max(0, family["own"]) + isas(family)
            families.append({**family, "own": own if families else -1})
            expected.append(own)
        savings = sum(max(0, family["own"]) for family in home["families"])
        known.append({"families": families, "savings": savings})
    np.testing.assert_allclose(hb_capital(known), expected, rtol=0, atol=0.004)


@PROPERTY_SETTINGS
@given(st.lists(homes(), min_size=5, max_size=30))
def test_a_record_counts_in_full_beside_a_share_of_the_land(population):
    capital = iter(hb_capital(population))
    for home in population:
        adults = sum(len(family["ages"]) for family in home["families"])
        for family in home["families"]:
            found = next(capital)
            if family["own"] >= 0:
                land = home["owned_land"] * 0.9 * len(family["ages"]) / adults
                assert found == pytest.approx(family["own"] + land, abs=0.011)


@PROPERTY_SETTINGS
@given(st.lists(homes(), min_size=5, max_size=30))
def test_a_home_without_a_record_shares_by_claimants_and_partners(population):
    capital = iter(hb_capital([without_records(home) for home in population]))
    for home in population:
        adults = sum(len(family["ages"]) for family in home["families"])
        # The ISAs count in their holders' families, not in this pool.
        pool = (
            home["savings"]
            + home["unit_and_investment_trusts"]
            + 0.9 * (home["directly_held_shares"] + home["owned_land"])
        )
        for family in home["families"]:
            # A Lifetime ISA pays out 75% before 60.
            own = isas(family)
            expected = pool * len(family["ages"]) / adults + own
            assert next(capital) == pytest.approx(expected, abs=0.03)


@PROPERTY_SETTINGS
@given(homes(), st.lists(homes(), min_size=1, max_size=10))
def test_a_record_changes_nothing_in_another_home(home, others):
    size = len(home["families"])
    others = [without_records(other) for other in others]
    np.testing.assert_array_equal(
        hb_capital([home, *others])[size:],
        hb_capital([without_records(home), *others])[size:],
    )


@pytest.mark.parametrize(
    "asset, savings, son_total, residual",
    [
        ("directly_held_shares", 16_500, 10_000, 15_500),
        ("lifetime_isa_balance", 25_000, 40_000, 15_000),
    ],
)
@pytest.mark.parametrize("case", ["ordinary", "charge_free", "parents_report"])
def test_same_entries_can_describe_two_owners(
    asset, savings, son_total, residual, case
):
    # Ordinary sale expenses or withdrawal charge: the son also owns £1,000
    # or £10,000 of savings. With no costs (including terminal illness for
    # the ISA), all the savings are the parents'. The inputs look identical.
    isa = {"lifetime_isa_balance": son_total} if asset == "lifetime_isa_balance" else {}
    sim = parents_and_son(savings, {"son": son_total}, **isa)
    if not isa:
        sim.set_input(asset, YEAR, [son_total])
    if case == "parents_report":
        sim.set_input("housing_benefit_reported_capital", YEAR, [savings, -1])
        expected = [savings, 0]
    else:
        # Correct for ordinary charges, a known overpayment without them.
        expected = [residual, FULL_AWARD]
    assert capital_and_award(sim) == pytest.approx(expected, abs=0.005)
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == son_total


@pytest.mark.parametrize(
    "total, capital, award",
    [
        (-1, 16_500, 0),
        (0, 0, FULL_AWARD),
        (10_500, 10_500, FULL_AWARD),
        (16_000, 16_000, FULL_AWARD),
        (16_000.01, 16_000.01, 0),
    ],
)
def test_complete_capital_replaces_land_and_savings_for_one_family(
    total, capital, award
):
    sim = parents_and_son(10_500, {"son": 0})
    sim.set_input("owned_land", YEAR, [10_000])
    sim.set_input("housing_benefit_reported_capital", YEAR, [total, -1])
    assert capital_and_award(sim) == pytest.approx([capital, award], abs=0.005)
    # The son's fallback remains one third of £9,000 in every case.
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 3_000
    assert list(sim.calculate("housing_benefit_reported_capital", YEAR + 1)) == [-1, -1]


def ni_tenant():
    # Two adults with no record split £25,850, plus the tenant's £250 ISA.
    people = {}
    for name, age, pay, cash, lifetime in [
        ("tenant", 76, 0, 250, 0),
        ("first", 36, 0, 0, 1_200),
        ("second", 35, 9_000, 250, 0),
        ("other", 36, 9_000, 0, 1_200),
    ]:
        people[name] = {
            "age": {2018: age},
            "employment_income": {2018: pay},
            "cash_isa_balance": {2018: cash},
            "lifetime_isa_balance": {2018: lifetime},
        }
    people["tenant"]["private_pension_income"] = {2018: 9_500}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                name: {
                    "members": members,
                    "benunit_reported_capital": {2018: amount},
                    "would_claim_uc": {2018: False},
                    "would_claim_pc": {2018: False},
                    "would_claim_housing_benefit": {2018: True},
                }
                for name, members, amount in [
                    ("tenant", ["tenant"], -1),
                    ("couple", ["first", "second"], 1_150),
                    ("other", ["other"], -5),
                ]
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {2018: "NORTHERN_IRELAND"},
                    "tenure_type": {2018: "RENT_FROM_COUNCIL"},
                    "rent": {2018: 10_000},
                    "savings": {2018: 25_850},
                }
            },
        }
    )


@pytest.mark.parametrize("reported", [False, True])
def test_two_missing_entries_share_savings_owned_by_one_adult(reported):
    sim = ni_tenant()
    # Without a complete entry the tenant gets seven extra £1 weekly
    # tariff steps. Each costs 65p of benefit for 52 weeks.
    if reported:
        sim.set_input("housing_benefit_reported_capital", 2018, [250, -1, -1])
    assert sim.calculate("housing_benefit_assessable_capital", 2018)[0] == (
        250 if reported else 13_175
    )
    assert sim.calculate("housing_benefit", 2018)[0] == pytest.approx(
        8_201.32 if reported else 8_201.32 - 7 * 52 * 0.65, abs=0.005
    )


def test_stored_complete_assessments_use_the_same_projection_index():
    from policyengine_uk.data.economic_assumptions import _uprating_index_map

    indices = _uprating_index_map()

    def paths(name):
        return [path for path, variables in indices.items() if name in variables]

    pension = paths("pension_credit_reported_capital")
    assert len(pension) == 1
    assert paths("housing_benefit_reported_capital") == pension
