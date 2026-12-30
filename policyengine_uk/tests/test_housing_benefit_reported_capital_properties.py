"""Housing Benefit counts a family's own recorded savings.

The council counts the whole of the claimant's and partner's own capital (SI
2006/213 regs 25 and 44, SI 2006/214 regs 23 and 44; Northern Ireland: SR
2006/405 regs 22 and 41, SR 2006/406 regs 21 and 42), up to a £16,000 limit
(regs 43 and 43; NI regs 40 and 41). `benunit_reported_capital` records a
family's savings and investments; -1 means no record.

Rules, for homes of one to three families:

1. A complete record replaces the family's whole assessment.
2. Financial records leave only the balance for families without records.
   All claimants and partners still share property.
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
    # £30,000 less either record leaves the other family's savings.
    assert capital_and_award(sim) == pytest.approx([6_000, FULL_AWARD], abs=0.01)
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 24_000


@pytest.mark.parametrize(
    "savings, award", [(16_000, FULL_AWARD), (16_000.01, 0), (25_000, 0)]
)
def test_a_sons_lifetime_isa_leaves_the_parents_savings_alone(savings, award):
    """The parents hold all the savings and have no record. The son has only
    a £12,000 Lifetime ISA, which pays out 75% before 60: £9,000."""
    sim = parents_and_son(savings, {"son": 9_000}, lifetime_isa_balance=12_000)
    assert capital_and_award(sim) == pytest.approx([savings, award], abs=0.01)
    sim = parents_and_son(
        savings, {"parents": savings, "son": 9_000}, lifetime_isa_balance=12_000
    )
    assert capital_and_award(sim) == pytest.approx([savings, award], abs=0.005)
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 9_000


def test_a_sons_savings_and_lifetime_isa_leave_the_parents_share_alone():
    """The son has £14,000 of the home's £24,000, and the Lifetime ISA."""
    sim = parents_and_son(24_000, {"son": 23_000}, lifetime_isa_balance=12_000)
    assert capital_and_award(sim) == pytest.approx(
        [24_000 - (23_000 - 9_000), FULL_AWARD], abs=0.01
    )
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
    # The son's family has no earnings. Check both the UC passport and
    # the financial entry with UC take-up turned off.
    assert sim.calculate("housing_benefit_on_passporting_benefit", YEAR)[1]
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 0
    sim.set_input("would_claim_uc", YEAR, [False, False])
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_assessable_capital", YEAR),
        np.array([savings - (2_500.04 - 2 * 750.02), 2_500.04], dtype=np.float32),
    )
    sim.set_input("housing_benefit_reported_capital", YEAR, [savings - 1_000, -1])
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
def test_reported_savings_and_investments_count_as_for_universal_credit(population):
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
    records = sim.calculate("benunit_reported_capital", YEAR)
    uc = sim.calculate("uc_assessable_capital", YEAR)
    actual = sim.calculate("housing_benefit_assessable_capital", YEAR)
    # A record below the holder's ISA cannot put that ISA back in the pool.
    expected = expected_capital(population, financial_only=True)
    np.testing.assert_array_equal(actual[records >= 0], uc[records >= 0])
    np.testing.assert_allclose(actual, expected, rtol=0, atol=0.01)


def expected_capital(population, financial_only=False):
    expected = []
    for home in population:
        families = home["families"]
        adults = sum(len(f["ages"]) for f in families)
        missing = sum(len(f["ages"]) for f in families if f["own"] < 0)
        # The draw offers only £5,000.15 land and £3,000.45 shares or zero.
        # 90% gives £4,500.135 and £2,700.405, both rounded up at half a penny.
        property_value = 4_500.14 if home["owned_land"] and not financial_only else 0
        balances = [f["cash_isa"] if financial_only else isas(f) for f in families]
        pool = (
            home["savings"]
            + home["unit_and_investment_trusts"]
            + (2_700.41 if home["directly_held_shares"] else 0)
            - sum(max(0, f["own"] - isa) for f, isa in zip(families, balances))
        )
        for family, isa in zip(families, balances):
            count = len(family["ages"])
            amount = family["own"]
            if amount < 0:
                amount = isa + max(0, pool) * count / missing
            expected.append(amount + property_value * count / adults)
    return expected


@PROPERTY_SETTINGS
@given(st.lists(homes(), min_size=5, max_size=30))
def test_the_only_family_without_a_record_keeps_its_own_savings_and_isas(population):
    # One family has no record. All others report their own financial assets.
    known, expected = [], []
    for home in population:
        families = []
        for family in home["families"]:
            own = max(0, family["own"]) + isas(family)
            families.append({**family, "own": own if families else -1})
            expected.append(own)  # All other savings are accounted for.
        savings = sum(max(0, family["own"]) for family in home["families"])
        known.append({"families": families, "savings": savings})
    np.testing.assert_allclose(hb_capital(known), expected, rtol=0, atol=0.004)


@PROPERTY_SETTINGS
@given(st.lists(homes(), min_size=5, max_size=30))
def test_financial_records_add_each_familys_property_share(population):
    np.testing.assert_allclose(
        hb_capital(population), expected_capital(population), rtol=0, atol=0.01
    )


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
    "asset, savings, son_total, remainder",
    [
        ("directly_held_shares", 16_500, 10_000, 15_500),
        ("lifetime_isa_balance", 25_000, 40_000, 15_000),
    ],
)
@pytest.mark.parametrize("case", ["ordinary", "charge_free", "parents_report"])
def test_same_entries_can_describe_two_owners(
    asset, savings, son_total, remainder, case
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
        # £16,500 + £9,000 - £10,000 or £25,000 - (£40,000 - £30,000).
        expected = [remainder, FULL_AWARD]
    assert capital_and_award(sim) == pytest.approx(expected, abs=0.005)
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == son_total


@pytest.mark.parametrize(
    "total, capital, award",
    [
        (-1, 16_500, 0),  # £10,500 plus two thirds of £9,000.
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
    # The son's zero plus one third of £9,000 in every case.
    assert sim.calculate("housing_benefit_assessable_capital", YEAR)[1] == 3_000
    assert list(sim.calculate("housing_benefit_reported_capital", YEAR + 1)) == [-1, -1]


def ni_tenant():
    # Four adults share £25,850. The tenant also owns a £250 ISA.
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
    # £25,850 / 2 + £250 = £13,175. Seven £1 steps cost 65% of £364.
    if reported:
        sim.set_input("housing_benefit_reported_capital", 2018, [250, -1, -1])
    assert sim.calculate("housing_benefit_assessable_capital", 2018)[0] == (
        250 if reported else 13_175
    )
    assert sim.calculate("housing_benefit", 2018)[0] == pytest.approx(
        8_201.32 if reported else 8_201.32 - 0.65 * 7 * 52, abs=0.01
    )


@pytest.mark.parametrize(
    "year,country,age,adults,feature",
    [
        (2016, "NORTHERN_IRELAND", 40, 2, "loss"),
        (2016, "WALES", 76, 1, "loss"),
        (2016, "ENGLAND", 76, 2, "student"),
        (2017, "NORTHERN_IRELAND", 76, 1, "loss"),
        (2017, "NORTHERN_IRELAND", 40, 1, "student"),
        (2018, "WALES", 76, 2, "none"),
        (2018, "ENGLAND", 40, 2, "land"),
        (2020, "SCOTLAND", 40, 1, "land_loss"),
        (2021, "NORTHERN_IRELAND", 40, 2, "land_loss"),
        (2024, "WALES", 76, 2, "loss"),
        (2030, "ENGLAND", 40, 2, "land_loss"),
        (2026, "ENGLAND", 40, 1, "child"),
    ],
)
def test_other_records_leave_only_unreported_savings_to_share(
    year, country, age, adults, feature
):
    """Reconstruct the review's household types with simple hand sums."""
    land = "land" in feature
    child = feature == "child"
    units = 2 if land or child else 3
    people, families = {}, {}
    for i in range(units):
        members = []
        for j in range(adults if i == 0 else 1):
            name = f"adult_{i}_{j}"
            members.append(name)
            people[name] = {
                "age": {year: age if i == 0 else 30},
                "self_employment_income": {
                    year: -1000 if "loss" in feature and i == 0 else 0
                },
                "current_education": {
                    year: "TERTIARY"
                    if feature == "student" and i == 1
                    else "NOT_IN_EDUCATION"
                },
                "housing_benefit_reported": {year: int(i == 0)},
            }
        if child and i == 0:
            members.append("child")
            people["child"] = {"age": {year: 7}}
        families[f"family_{i}"] = {
            "members": members,
            "would_claim_uc": {year: False},
            "would_claim_pc": {year: False},
            "would_claim_housing_benefit": {year: True},
            # Without this an unreported family in Northern Ireland before 2018
            # gets Jobseeker's Allowance, and its savings are then ignored.
            "claims_all_entitled_benefits": {year: False},
        }
    # The child's £2,000 is included in the £16,500 household balance.
    savings = 16_500 if child else 18_000
    home = {
        "members": list(people),
        "country": {year: country},
        "rent": {year: 9_000},
        "tenure_type": {year: "RENT_FROM_COUNCIL"},
        "savings": {year: savings},
        "owned_land": {year: 10_000 if land else 0},
    }
    situation = {"people": people, "benunits": families, "households": {"home": home}}
    baseline = Simulation(situation=situation)
    pool = savings + (9_000 if land else 0)
    expected = np.array([adults] + [1] * (units - 1)) * pool / (adults + units - 1)
    records = [[-1] * (units - 1) + [0]]
    if land:
        records.append([18_000, 0])
    for entries in records:
        sim = Simulation(situation=situation)
        sim.set_input("benunit_reported_capital", year, entries)
        # The last family reports zero. Divide savings among the rest,
        # and the £9,000 land value among all adults.
        weights = np.array([adults] + [1] * (units - 1))
        missing = weights * (np.array(entries) < 0)
        amounts = np.maximum(entries, 0) + savings * missing / max(1, missing.sum())
        if land:
            amounts += 9_000 * weights / weights.sum()
        capital = "housing_benefit_assessable_capital"
        np.testing.assert_array_equal(baseline.calculate(capital, year), expected)
        np.testing.assert_allclose(
            sim.calculate(capital, year), amounts, rtol=0, atol=0.01
        )
        # An explicit complete assessment gives the same award.
        award = sim.calculate("housing_benefit", year)
        complete = Simulation(situation=situation)
        complete.set_input("benunit_reported_capital", year, entries)
        complete.set_input("housing_benefit_reported_capital", year, amounts)
        np.testing.assert_allclose(
            award, complete.calculate("housing_benefit", year), rtol=0, atol=0.01
        )
    if child:
        sim.set_input("benunit_reported_capital", year, [14_500, 0])
        assert sim.calculate("housing_benefit_assessable_capital", year)[0] == 14_500


def test_stored_complete_assessments_use_the_same_projection_index():
    from policyengine_uk.data.economic_assumptions import _uprating_index_map

    indices = _uprating_index_map()

    def paths(name):
        return [path for path, variables in indices.items() if name in variables]

    pension = paths("pension_credit_reported_capital")
    assert len(pension) == 1
    assert paths("housing_benefit_reported_capital") == pension


def test_property_only_reform_ignores_financial_report():
    prefix = "gov.dwp.housing_benefit.means_test.capital."
    reform = {
        prefix + key: {"2026-01-01.2100-12-31": sources}
        for key, sources in (("sources", ["owned_land"]), ("person_sources", []))
    }
    situation = {
        "people": {"tenant": {"age": {YEAR: 80}}},
        "benunits": {
            "family": {
                "members": ["tenant"],
                "would_claim_pc": {YEAR: False},
                "benunit_reported_capital": {YEAR: 20_000},
            }
        },
        "households": {
            "home": {
                "members": ["tenant"],
                "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                "rent": {YEAR: 7_200},
                "savings": {YEAR: 20_000},
            }
        },
    }
    assert capital_and_award(Simulation(situation=situation)) == pytest.approx(
        [20_000, 0], abs=0.01
    )
    sim = Simulation(situation=situation, reform=reform)
    assert capital_and_award(sim) == pytest.approx([0, 7_200], abs=0.01)


@pytest.mark.parametrize("savings, tariff", [(6_000, 0), (10_000, 0), (10_000.01, 52)])
def test_pension_tariff_on_the_remainder(savings, tariff):
    sim = parents_and_son(savings + 9_000, {"son": 9_000})
    assert sim.calculate("housing_benefit_tariff_income", YEAR)[0] == pytest.approx(
        tariff, abs=0.01
    )


@pytest.mark.parametrize(
    "asset,savings,holding",
    [
        ("directly_held_shares", 16_500, 10_000),
        ("lifetime_isa_balance", 25_000, 40_000),
    ],
)
def test_parents_financial_report_settles_charge_free_case(asset, savings, holding):
    sim = parents_and_son(savings, {"parents": savings, "son": holding})
    sim.set_input(asset, YEAR, [0, 0, holding] if "isa" in asset else [holding])
    assert capital_and_award(sim) == pytest.approx([savings, 0], abs=0.01)


def test_mixed_homes_in_memory():
    """Identical homes except the second couple's £6,000 report."""
    from policyengine_core.data import Dataset

    class Homes(Dataset):
        def __init__(self):
            pass

        def load_dataset(self):
            return {
                "person_id": {YEAR: [1, 2, 3, 4, 5, 6]},
                "person_benunit_id": {YEAR: [1, 1, 2, 3, 3, 4]},
                "person_household_id": {YEAR: [1, 1, 1, 2, 2, 2]},
                "benunit_id": {YEAR: [1, 2, 3, 4]},
                "household_id": {YEAR: [1, 2]},
                "household_weight": {YEAR: [1.0, 1.0]},
                "region": {YEAR: ["WALES"] * 2},
                "council_tax": {YEAR: [0, 0]},
                "rent": {YEAR: [7_200] * 2},
                "tenure_type": {YEAR: ["RENT_FROM_COUNCIL"] * 2},
                "age": {YEAR: [80, 71, 40] * 2},
                "would_claim_uc": {YEAR: [False] * 4},
                "would_claim_pc": {YEAR: [False] * 4},
                "benunit_reported_capital": {YEAR: [-1, -1, 6_000, -1]},
                "savings": {YEAR: [30_000] * 2},
                "owned_land": {YEAR: [10_000] * 2},
            }

    sim = Simulation(dataset=Homes())
    # £39,000 in thirds, then £6,000 and £24,000 plus land in thirds.
    assert sim.calculate("housing_benefit_assessable_capital", YEAR) == pytest.approx(
        [26_000, 13_000, 12_000, 27_000], abs=0.01
    )


def pensioner(name, savings, reported=None, **home):
    """A single tenant of 80 with £7,800 of rent and no Pension Credit."""
    benunit = {"members": [name], "would_claim_pc": {YEAR: False}}
    if reported is not None:
        benunit["benunit_reported_capital"] = reported
    return {
        "people": {name: {"age": {YEAR: 80}}},
        "benunits": {name: benunit},
        "households": {
            name: {
                "members": [name],
                "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                "rent": {YEAR: 7_800},
                "savings": savings,
                **{key: {YEAR: amount} for key, amount in home.items()},
            }
        },
    }


def test_a_report_of_last_year_does_not_divide_later_savings():
    """£20,000 of savings and £900 of land count, whatever last year's zero."""
    sim = Simulation(
        situation=pensioner(
            "tenant", {YEAR: 20_000}, reported={YEAR - 1: 0}, owned_land=1_000
        )
    )
    assert capital_and_award(sim) == pytest.approx([20_900, 0], abs=0.01)


def test_a_son_who_reported_last_year_leaves_the_couple_their_share():
    """Two thirds of £26,100. The son's £10,000 is a year older."""
    sim = parents_and_son(26_100, {})
    sim.set_input("savings", YEAR - 1, [26_100])
    sim.set_input("benunit_reported_capital", YEAR - 1, [-1, 10_000])
    assert capital_and_award(sim) == pytest.approx([17_400, 0], abs=0.01)


@pytest.mark.parametrize("asset", ["savings", "cash_isa_balance"])
def test_last_years_report_leaves_a_home_with_land_as_it_was(asset):
    """£15,000 and £900 of land. The carried report would add a year's growth."""
    adult = {"private_pension_income": {YEAR: 9_500}}
    money = {YEAR - 1: 15_000, YEAR: 15_000}
    home = {"savings": money} if asset == "savings" else {}
    isa = {"cash_isa_balance": money} if asset != "savings" else {}
    sim = Simulation(
        situation={
            "people": {
                "mother": {**adult, **isa, "age": {YEAR: 80}},
                "father": {**adult, "age": {YEAR: 71}},
            },
            "benunits": {
                "couple": {
                    "members": ["mother", "father"],
                    "benunit_reported_capital": {YEAR - 1: 15_000},
                }
            },
            "households": {
                "home": {
                    "members": ["mother", "father"],
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                    "rent": {YEAR: 7_200},
                    "owned_land": {YEAR: 1_000},
                    **home,
                }
            },
        }
    )
    assert capital_and_award(sim) == pytest.approx([15_900, 7_200], abs=0.01)


def test_later_savings_in_one_home_never_empty_a_report_in_another():
    """The first tenant's £20,000 of last year stays over the limit."""
    first = pensioner("first", {YEAR - 1: 20_000}, reported={YEAR - 1: 20_000})
    second = pensioner("second", {YEAR: 2_000})
    alone = Simulation(situation=first).calculate("housing_benefit", YEAR)
    both = Simulation(situation={key: {**first[key], **second[key]} for key in first})
    assert alone[0] == 0
    assert both.calculate("housing_benefit", YEAR) == pytest.approx([0, 7_800])
