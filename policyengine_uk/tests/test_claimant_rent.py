"""Two claims on one bill, for every combination of liable people."""

from fractions import Fraction
from functools import cache
from itertools import product
from math import floor
from unittest.mock import patch

import numpy as np
import pytest
from hypothesis import example, given, settings, strategies as st

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEAR = 2026
RENT = 12_000
PAYERS = list(product((False, True), repeat=4))


def eligible_rents(reverse):
    people, benunits, households = {}, {}, {}
    step = -1 if reverse else 1
    for h, liable in enumerate(PAYERS):
        members = [f"{role}_{h}" for role in ("tenant", "adult", "parent", "young")]
        for i in range(4)[::step]:
            people[members[i]] = {
                "age": {YEAR: (40, 26, 45, 18)[i]},
                "is_household_head": {YEAR: i == 1},
                "is_claimant_or_partner": {YEAR: i in (0, 2)},
                "is_child_or_qualifying_young_person_for_universal_credit": {
                    YEAR: i == 3
                },
                "is_liable_for_household_rent": {YEAR: liable[i]},
            }
        for unit, pair in enumerate((members[:2], members[2:])):
            benunits[f"unit_{h}_{unit}"] = {"members": pair[::step]}
        households[f"home_{h}"] = {
            "members": members[::step],
            "rent": {YEAR: RENT},
            "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
        }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    return {
        scheme: np.asarray(sim.calculate(f"{scheme}_eligible_rent", YEAR)).reshape(
            -1, 2
        )
        for scheme in ("uc", "housing_benefit")
    }


def test_claimant_rent_is_bounded_by_the_bill_and_independent_of_order():
    forward = eligible_rents(reverse=False)
    backward = eligible_rents(reverse=True)
    for scheme, rents in forward.items():
        np.testing.assert_array_equal(rents, backward[scheme])
        assert (rents.sum(axis=1) <= RENT).all()
        # UC Sch 4 paras 2 and 35 list the qualifying young person too.
        # HB regs 8 and 12B(4) cover only the claimants here. The other
        # adult's debt stays in the divisor whichever scheme is used.
        expected = []
        for tenant, adult, parent, young in PAYERS:
            count = tenant + adult + parent + young
            share = RENT / count if count else 0
            listed = parent + (young and scheme == "uc")
            expected.append([share * tenant, share * listed])
        np.testing.assert_allclose(rents, expected, atol=0.001)


@cache
def property_system():
    return CountryTaxBenefitSystem()


@pytest.fixture(scope="module", autouse=True)
def release_property_system():
    # The system keeps its last simulation alive. Drop it once this
    # module's tests are done, instead of for the rest of the test process.
    yield
    property_system.cache_clear()


def shared_home(people, families, rent=RENT):
    """One tenancy, with people and families in the given order."""

    def dated(values):
        return {key: {YEAR: value} for key, value in values.items()}

    # Give each generated household independent parameters without
    # importing every variable again for every Hypothesis example.
    with patch(
        "policyengine_uk.simulation.CountryTaxBenefitSystem",
        side_effect=property_system().clone,
    ):
        return Simulation(
            situation={
                "people": {name: dated(values) for name, values in people.items()},
                "benunits": {
                    name: {"members": members, **dated(inputs)}
                    for name, (members, inputs) in families.items()
                },
                "households": {
                    "home": {
                        "members": list(people),
                        **dated(dict(rent=rent, tenure_type="RENT_FROM_COUNCIL")),
                    }
                },
            }
        )


def rents(sim):
    return np.array(
        [
            sim.calculate(f"{scheme}_eligible_rent", YEAR)
            for scheme in ("uc", "housing_benefit")
        ],
        dtype=float,
    )


@settings(max_examples=16, deadline=None)
@given(
    flags=st.lists(st.booleans(), min_size=2, max_size=5),
    named=st.booleans(),
    whole_bill=st.booleans(),
)
@example(flags=[False, True, False], named=False, whole_bill=False)
@example(flags=[True, True], named=True, whole_bill=True)
def test_one_bill_with_supplied_shares(flags, named, whole_bill):
    # UC Sch 4 para 35(4) and HB reg 12B(4). Each single owes one equal part.
    people, families = {}, {}
    for i, flag in enumerate(flags):
        name = f"tenant{i}"
        people[name] = dict(age=40, is_household_head=i == 0)
        if named:
            people[name]["is_liable_for_household_rent"] = True
        families[name] = (
            [name],
            dict(
                liable_for_share_of_household_rent=flag,
                share_of_household_rent=1 / len(flags),
                benunit_is_rent_liable=True,
            ),
        )
        # The same tenancy may be entered in full for both families.
        if whole_bill:
            families[name][1]["benunit_rent"] = RENT
    amounts = rents(shared_home(people, families))
    assert (amounts.sum(axis=1) <= RENT + 0.005).all()
    np.testing.assert_allclose(amounts, RENT / len(flags), atol=0.005)


@settings(max_examples=16, deadline=None)
@given(
    direct=st.integers(1, RENT - 1),
    lodging=st.integers(0, 5000),
    agreement=st.sampled_from(["UNKNOWN", "COMMERCIAL"]),
    board=st.booleans(),
    family_totals=st.booleans(),
)
@example(
    direct=9000, lodging=2000, agreement="COMMERCIAL", board=False, family_totals=False
)
@example(direct=9000, lodging=2000, agreement="UNKNOWN", board=True, family_totals=True)
def test_lodging_is_counted_only_for_its_payer(
    direct, lodging, agreement, board, family_totals
):
    # UC reg 25 and Sch 4 para 35(4), HB reg 12B(4). The landlord receives
    # the full bill. A payment between tenants belongs only to the payer.
    people = {
        "host": dict(
            age=45,
            is_household_head=True,
            is_liable_for_household_rent=True,
            personal_rent=RENT - direct,
        ),
        "tenant": dict(
            age=40,
            is_liable_for_household_rent=True,
            personal_rent=direct + lodging,
            householder_rent_agreement_type=agreement,
        ),
    }
    people["tenant"]["rent_paid_as_boarder" if board else "rent_paid_as_lodger"] = (
        lodging
    )
    families = {name: ([name], {}) for name in people}
    if family_totals:
        for name in people:
            families[name][1]["benunit_rent"] = people[name].pop("personal_rent")
    sim = shared_home(people, families)
    uc, hb = rents(sim)
    np.testing.assert_allclose(uc, [RENT / 2, RENT / 2 + lodging], atol=0.005)
    np.testing.assert_allclose(hb, [RENT - direct, direct + lodging], atol=0.005)
    assert bool(sim.calculate("pays_rent_to_householder", YEAR)[1]) == (lodging > 0)


@settings(max_examples=16, deadline=None)
@given(
    paid=st.integers(0, 5200),
    relative=st.booleans(),
    personal=st.booleans(),
)
@example(paid=2600, relative=True, personal=False)
@example(paid=0, relative=False, personal=False)
@example(paid=5200, relative=True, personal=True)
def test_excluded_lodging_includes_arrears(paid, relative, personal):
    # HB reg 9 and UC reg 25 and Sch 2 para 5 exclude the liability in full.
    people = {
        "host": dict(age=60, is_household_head=True),
        "lodger": dict(
            age=30,
            rent_paid_as_lodger=paid,
            householder_rent_agreement_type="COMMERCIAL"
            if relative
            else "NON_COMMERCIAL",
        ),
    }
    if relative:
        people["lodger"]["householder_relationship"] = "CLOSE_RELATIVE"
    families = {}
    for name, amount in (("host", RENT), ("lodger", 5200)):
        if personal:
            people[name]["personal_rent"] = amount
        families[name] = [name], {} if personal else dict(benunit_rent=amount)
    np.testing.assert_allclose(rents(shared_home(people, families)), [[RENT, 0]] * 2)


@settings(max_examples=16, deadline=None)
@given(
    order=st.permutations(("pat", "lee", "kim")),
    named=st.booleans(),
    claimants=st.booleans(),
)
@example(order=["pat", "kim", "lee"], named=True, claimants=True)
def test_rents_are_independent_of_member_and_family_order(order, named, claimants):
    def results(members, reverse):
        people = {"alex": dict(age=50, is_household_head=True)}
        payments = {"pat": 3000, "lee": 2000, "kim": 1000}
        # Supply the couple when all three adults are the same age.
        ages = {"pat": 45, "lee": 40, "kim": 25}
        for name in members:
            people[name] = dict(
                age=40 if claimants else ages[name],
                rent_paid_as_lodger=payments[name],
                householder_rent_agreement_type="COMMERCIAL",
            )
        for name, person in people.items():
            if named:
                person["is_liable_for_household_rent"] = name == "alex"
            if claimants:
                person["is_claimant_or_partner"] = name != "kim"
        families = {"host": (["alex"], {}), "lodgers": (list(members), {})}
        if reverse:
            people = {name: people[name] for name in [*members, "alex"]}
            families = dict(reversed(families.items()))
        sim = shared_home(people, families)
        return rents(sim)[:, ::-1] if reverse else rents(sim)

    forward = results(["pat", "lee", "kim"], False)
    np.testing.assert_array_equal(results(order, True), forward)
    np.testing.assert_array_equal(forward, [[RENT, 5000]] * 2)


@settings(max_examples=16, deadline=None)
@given(
    payments=st.lists(st.integers(100, 8000), min_size=2, max_size=4),
    working=st.booleans(),
)
@example(payments=[3000, 1000, 8000], working=False)
@example(payments=[2371, 6999], working=True)
def test_shared_deductions_follow_personal_rents(payments, working):
    # HB reg 74(1), (2) and (5). Each joint occupier makes a separate claim.
    people = {
        f"tenant{i}": dict(
            age=40,
            is_household_head=i == 0,
            personal_rent=amount,
            is_liable_for_household_rent=True,
        )
        for i, amount in enumerate(payments)
    }
    people["sam"] = dict(age=30, is_liable_for_household_rent=False)
    if working:
        people["sam"].update(weekly_hours=20, employment_income=12480)
    bill = sum(payments)
    sim = shared_home(people, {name: ([name], {}) for name in people}, bill)
    deductions = sim.calculate("housing_benefit_non_dep_deductions", YEAR)
    charge = 4685 if working else 2040
    parts = [charge * rent for rent in payments]
    # The exact shares exhaust the bill. Each half penny rounds up
    # independently, so four claims can add two pence a week.
    rounded = [(2 * part + bill) // (2 * bill) for part in parts]
    np.testing.assert_allclose(
        deductions, np.array([*rounded, 0]) * 52 / 100, atol=0.005
    )
    rounding = sum(pence * bill - part for pence, part in zip(rounded, parts))
    assert round(sum(deductions) * 100 / 52) * bill == charge * bill + rounding


@settings(max_examples=16, deadline=None)
@given(payments=st.lists(st.integers(1, 30_000), min_size=3, max_size=3))
@example(payments=[9_370, 6_369, 3_001])
def test_commercial_lodger_deduction_by_rent_share(payments):
    # HB regs 3(2)(e)(i) and 74(2)(b), (5). Sam pays A, so only B and C
    # share the weekly deduction for earnings of £12,480 ÷ 52 = £240.
    bill = sum(payments)
    people, families = {}, {}
    for name, rent in zip(("a", "b", "c"), payments):
        people[name] = dict(
            age=40, is_household_head=name == "a", is_liable_for_household_rent=True
        )
        families[name] = (
            [name],
            dict(
                share_of_household_rent=rent / bill,
                liable_for_share_of_household_rent=name != "a",
            ),
        )
    people["sam"] = dict(
        age=30,
        is_liable_for_household_rent=False,
        rent_paid_as_lodger=2_000,
        householder_rent_agreement_type="COMMERCIAL",
        weekly_hours=20,
        employment_income=12_480,
    )
    families["sam"] = (["sam"], {})
    sim = shared_home(people, families, bill)
    deductions = sim.calculate("housing_benefit_non_dep_deductions", YEAR)
    shared = sum(payments[1:])
    weekly_pence = [
        floor(Fraction(4_685 * rent, shared) + Fraction(1, 2)) for rent in payments[1:]
    ]
    np.testing.assert_allclose(
        deductions, np.array([0, *weekly_pence, 0]) * 52 / 100, rtol=0, atol=0.005
    )
