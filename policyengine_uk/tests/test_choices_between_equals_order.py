"""Age and headship break specific ties in #3339.

These tests cover winter payees, Marriage Allowance elections and Childcare
Grant. Partners across the qualifying-week age cutoff retain entry order
when their recorded ages tie. Unequal grant assessments (including
one missing assessment) among eligible parents, otherwise indistinguishable
claimants and main's carer attribution can still depend on entry order.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUPLE = {"is_claimant_or_partner": True, "is_parent": True}
CHILD = {"is_claimant_or_partner": False}


def in_every_order(people, variables, year=2026, region="NORTH_WEST", **options):
    """Each variable's results with ``people`` as entered, reversed, and with
    the children first: one household each, in one simulation. A person's
    variable gives a dictionary by name, and a family's the first family's
    number."""
    families = options.pop("families", {"family": list(people)})
    family = options.pop("family", {})
    names = list(people)
    orders = [names, names[::-1], names[2:] + names[1::-1]]
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, order in enumerate(orders):
        for name in order:
            situation["people"][f"{name} {i}"] = {
                key: {year: value} for key, value in people[name].items()
            }
        for unit, members in families.items():
            situation["benunits"][f"{unit} {i}"] = {
                "members": [f"{name} {i}" for name in order if name in members],
                **{key: {year: value} for key, value in family.items()},
            }
        situation["households"][f"home {i}"] = {
            "members": [f"{name} {i}" for name in order],
            "region": {year: region},
        }
    simulation = Simulation(situation=situation, **options)
    results = [{} for _ in orders]
    for variable in variables:
        entity = simulation.tax_benefit_system.variables[variable].entity.key
        values = np.asarray(simulation.calculate(variable, year)).reshape(3, -1)
        for order, row, result in zip(orders, values.tolist(), results):
            result[variable] = (
                dict(zip(order, row)) if entity == "person" else float(row[0])
            )
    return results


CARED_FOR = "is_cared_for_by_carer_benefit_recipient"
GAINS_RANK = "adult_index_cg"


def chosen(result, variable):
    return sorted(name for name, value in result[variable].items() if value)


def disabled_couple(first_age, second_age, **first):
    disabled = {
        "is_claimant_or_partner": True,
        "is_severely_disabled_for_carers_allowance": True,
    }
    return {
        "first": {"age": first_age, **disabled, **first},
        "second": {"age": second_age, **disabled},
        "carer": {
            "age": 30,
            "is_claimant_or_partner": True,
            "receives_carer_benefit": True,
        },
    }


FAMILIES = {"couple": ["first", "second"], "carers": ["carer"]}


@pytest.mark.parametrize(
    "year, region",
    [
        (2015, "WALES"),
        (2019, "LONDON"),
        (2024, "NORTHERN_IRELAND"),
        (2026, "SCOTLAND"),
    ],
)
def test_one_carer_looks_after_the_elder_partner(year, region):
    people = disabled_couple(60, 55)
    # Main assigns the carer by entry order here. Keep this reproducer
    # for the unresolved relationship, including the reverse order.
    results = in_every_order(people, [CARED_FOR], year, region, families=FAMILIES)
    assert [chosen(result, CARED_FOR) for result in results] == [
        ["first"],
        ["second"],
        ["second"],
    ]


def test_a_partner_who_is_not_a_carer_still_comes_first():
    # The elder is a carer too, and looks after the younger.
    people = disabled_couple(60, 55, receives_carer_benefit=True)
    people["carer"]["receives_carer_benefit"] = False
    for result in in_every_order(people, [CARED_FOR], families=FAMILIES):
        assert chosen(result, CARED_FOR) == ["second"]


def pensioners(first_age, second_age):
    reports = {"is_claimant_or_partner": True, "pension_credit_reported": 500}
    return {
        "first": {"age": first_age, **reports, "is_benunit_head": False},
        "second": {"age": second_age, **reports, "is_benunit_head": True},
    }


@pytest.mark.parametrize(
    "region, payment",
    [
        ("WALES", "winter_fuel_payment"),
        ("NORTHERN_IRELAND", "winter_fuel_payment"),
        ("SCOTLAND", "pension_age_winter_heating_payment"),
    ],
)
def test_the_head_gets_the_payment_where_both_partners_report_the_benefit(
    region, payment
):
    for result in in_every_order(pensioners(73, 73), [payment], region=region):
        assert chosen(result, payment) == ["second"]
    if payment == "winter_fuel_payment":
        # One payment of £200 for a couple on Pension Credit, both under 80.
        assert result[payment]["second"] == pytest.approx(200, abs=0.01)


@pytest.mark.parametrize(
    "region, payment, couple, shared",
    [
        ("NORTH_WEST", "winter_fuel_payment", 300, 150),
        ("WALES", "winter_fuel_payment", 300, 150),
        ("NORTHERN_IRELAND", "winter_fuel_payment", 300, 150),
        ("SCOTLAND", "pension_age_winter_heating_payment", 316.70, 158.35),
    ],
)
@pytest.mark.parametrize("early, late", [(19460920, 19461001), (19460927, 19460928)])
def test_mixed_qualifying_week_ages_keep_the_first_payee_at_equal_recorded_age(
    region, payment, couple, shared, early, late
):
    # The qualifying week ends on 27 September. Both partners are 80
    # on 6 October, but only the non-head reached 80 in time.
    people = pensioners(80, 80)
    people["first"]["date_of_birth"] = early
    people["second"]["date_of_birth"] = late
    people["resident"] = {
        "age": 80,
        "date_of_birth": 19460501,
        "private_pension_income": 25_000,
        "is_claimant_or_partner": True,
        "is_benunit_head": True,
    }
    families = {"couple": ["first", "second"], "other": ["resident"]}
    for result in in_every_order(people, [payment], region=region, families=families):
        # Both report Pension Credit. Neither report identifies the payee,
        # so retain main's choice and the corresponding shared rate.
        payee = next(name for name in result[payment] if name != "resident")
        younger_share = 211.15 if region == "SCOTLAND" else 200
        expected = {
            "first": 0,
            "second": 0,
            "resident": shared if payee == "first" else younger_share,
        }
        expected[payee] = couple
        assert result[payment] == pytest.approx(expected, abs=0.01)


def test_the_elder_still_gets_it_before_the_head():
    payment = "winter_fuel_payment"
    for result in in_every_order(pensioners(74, 73), [payment]):
        assert result[payment] == pytest.approx({"first": 200, "second": 0}, abs=0.01)


@pytest.mark.parametrize("gains", [0, 5_000, -5_000])
def test_equal_gains_keep_entry_order_regardless_of_age(gains):
    people = {
        "first": {"age": 38, "capital_gains_before_response": gains},
        "second": {"age": 42, "capital_gains_before_response": gains},
        "child": {"age": 17, "capital_gains_before_response": 9_000},
    }
    for result in in_every_order(people, [GAINS_RANK]):
        # Main ranks equal adult gains by entry order, excluding children.
        ranks = result[GAINS_RANK]
        assert ranks["child"] == 0
        assert [rank for rank in ranks.values() if rank] == [1, 2]


def test_larger_gains_still_come_first():
    people = {
        "first": {"age": 38, "capital_gains_before_response": 5_001},
        "second": {"age": 42, "capital_gains_before_response": 5_000},
        "third": {"age": 70},
    }
    for result in in_every_order(people, [GAINS_RANK]):
        assert result[GAINS_RANK] == {"first": 1, "second": 2, "third": 3}


def test_equal_gains_keep_entry_order_with_both_kinds_of_head():
    people = {
        "first": {"age": 40, "is_benunit_head": False},
        "second": {"age": 40, "is_benunit_head": True},
        "owner": {"age": 40, "is_household_head": True},
    }
    for name in ("first", "second"):
        people[name]["is_household_head"] = False
    families = {"couple": ["first", "second"], "owners": ["owner"]}
    for result in in_every_order(people, [GAINS_RANK], families=families):
        # Main gives neither kind of head priority.
        assert list(result[GAINS_RANK].values()) == [1, 2, 3]


def student_parents(age, education, child_age, first=None, second=None):
    parent = {
        "age": age,
        "is_claimant_or_partner": True,
        "is_parent": True,
        "current_education": education,
        "childcare_grant_full_time_student": True,
    }
    return {
        "first": {**parent, "is_benunit_head": False, **(first or {})},
        "second": {**parent, "is_benunit_head": True, **(second or {})},
        "child": {
            "age": child_age,
            "childcare_expenses": 5_000,
            "is_benunit_head": False,
        },
    }


@pytest.mark.parametrize(
    "grant, age, education, child_age, amount",
    [
        # 85% of £5,000 for the grant and all of it for Care to Learn.
        ("childcare_grant", 30, "TERTIARY", 4, 4_250),
        ("care_to_learn", 18, "UPPER_SECONDARY", 1, 5_000),
    ],
)
def test_both_awards_prefer_the_elder_only_childcare_grant_prefers_the_head(
    grant, age, education, child_age, amount
):
    people = student_parents(age, education, child_age)
    for result in in_every_order(people, [grant]):
        # Care to Learn retains main's first eligible parent on equal ages.
        awards = result[grant]
        payee = (
            "second"
            if grant == "childcare_grant"
            else next(name for name in awards if name != "child")
        )
        assert chosen(result, grant) == [payee]
        assert awards[payee] == pytest.approx(amount, abs=0.01)
    people["first"]["age"] += 1
    for result in in_every_order(people, [grant]):
        assert result[grant] == pytest.approx(
            {"first": amount, "second": 0, "child": 0}, abs=0.01
        )


ASSESSMENT = "childcare_grant_assessed_dependants_income"


@pytest.mark.parametrize("income, amount", [(0, 10_380.24), (19_000, 1_107.24)])
def test_equal_assessments_give_the_head_one_award(income, amount):
    people = student_parents(
        23, "TERTIARY", 4, first={ASSESSMENT: income}, second={ASSESSMENT: income}
    )
    people["child"]["childcare_expenses"] = 30_000
    for result in in_every_order(
        people, ["childcare_grant"], family={"is_married": False}
    ):
        assert result["childcare_grant"] == pytest.approx(
            {"first": 0, "second": amount, "child": 0}, abs=0.001
        )


@pytest.mark.parametrize("charges, amount", [(5_200, 4_420), (30_000, 10_380.24)])
def test_different_assessments_keep_the_first_of_equal_age(charges, amount):
    people = student_parents(
        30, "TERTIARY", 4, first={ASSESSMENT: 0}, second={ASSESSMENT: 19_000}
    )
    people["child"]["childcare_expenses"] = charges
    for result in in_every_order(people, ["childcare_grant"]):
        grants = result["childcare_grant"]
        first_parent = next(name for name in grants if name != "child")
        assert grants == pytest.approx(
            {
                "first": amount if first_parent == "first" else 0,
                "second": 1_107.24 if first_parent == "second" else 0,
                "child": 0,
            },
            abs=0.001,
        )


def test_a_single_claimant_gets_the_whole_grant():
    people = student_parents(
        30,
        "TERTIARY",
        4,
        first={ASSESSMENT: 0},
        second={ASSESSMENT: 19_000, "would_claim_childcare_grant": False},
    )
    for result in in_every_order(people, ["childcare_grant"]):
        assert result["childcare_grant"] == {"first": 4_250, "second": 0, "child": 0}


@pytest.mark.parametrize(
    "income, amount", [(0, 10_380.24), (19_000, 1_107.24), (20_107.23, 0.01)]
)
def test_one_assessment_keeps_the_first_eligible_parent(income, amount):
    # £199.62 × 52 less any income above £9,727. The assessment may
    # include the other parent's pay, which is not part of their own claim.
    people = student_parents(30, "TERTIARY", 4, first={ASSESSMENT: income})
    people["child"]["childcare_expenses"] = 30_000
    for result in in_every_order(people, ["childcare_grant"]):
        grants = result["childcare_grant"]
        first_parent = next(name for name in grants if name != "child")
        assert grants == pytest.approx(
            {
                "first": amount if first_parent == "first" else 0,
                "second": 10_380.24 if first_parent == "second" else 0,
                "child": 0,
            },
            abs=0.001,
        )


@pytest.mark.parametrize(
    "children, income, assessed_first, proxy",
    [
        (1, 20_107.23, 0.01, 10_380.24),
        (1, 20_107.24, 10_380.24, 10_380.24),
        (1, 25_000, 10_380.24, 10_380.24),
        (2, 25_000, 3_914.48, 17_796.48),
        (2, 28_914.47, 0.01, 17_796.48),
        (2, 28_914.48, 17_796.48, 17_796.48),
        (2, 30_000, 17_796.48, 17_796.48),
    ],
)
def test_only_the_assessed_claim_expires_at_the_limit(
    children, income, assessed_first, proxy
):
    # Regulation 47(2C). One penny remains just below £199.62 × 52
    # + £9,727 or £342.24 × 52 + £11,118. The other claim is independent.
    people = student_parents(30, "TERTIARY", 3, second={ASSESSMENT: income})
    people["child"]["childcare_expenses"] = 15_000
    if children == 2:
        people["other"] = {**people["child"], "age": 5}
    for result in in_every_order(people, ["childcare_grant"]):
        grants = result["childcare_grant"]
        first_parent = next(name for name in grants if name in ("first", "second"))
        expected = assessed_first if first_parent == "second" else proxy
        assert sum(grants.values()) == pytest.approx(expected, abs=0.001)
        assert grants["first"] == pytest.approx(
            proxy if expected == proxy else 0, abs=0.001
        )


@pytest.mark.parametrize(
    "exception",
    [
        {"would_claim_childcare_grant": False},
        {"childcare_grant_full_time_student": False},
    ],
)
def test_assessment_on_a_nonclaimant_does_not_block_the_proxy(exception):
    people = student_parents(
        30, "TERTIARY", 3, second={ASSESSMENT: 20_107.24, **exception}
    )
    for result in in_every_order(people, ["childcare_grant"]):
        assert result["childcare_grant"] == {"first": 4_250, "second": 0, "child": 0}


def test_equal_gains_simulate_the_first_two_adults_regardless_of_heads():
    # The marginal rate is simulated for the first two only: 18% on gains of
    # £10,000 over the £3,000 exempt amount, within the basic rate band.
    adult = {"age": 40, "capital_gains_before_response": 10_000}
    people = {
        "partner": {**adult, "is_benunit_head": False},
        "head": {**adult, "is_benunit_head": True},
        "lodger": {**adult, "is_benunit_head": True},
    }
    families = {"couple": ["partner", "head"], "lodgers": ["lodger"]}
    rate = "marginal_tax_rate_on_capital_gains"
    for result in in_every_order(
        people, [GAINS_RANK, rate], region="WALES", families=families
    ):
        assert list(result[GAINS_RANK].values()) == [1, 2, 3]
        assert list(result[rate].values()) == pytest.approx([0.18, 0.18, 0])


def test_the_head_makes_the_election_between_spouses_alike():
    # Giving up 1,260 of allowance costs either spouse the dividend rate on it
    # and saves the other the basic rate, so either election lowers their tax.
    spouse = {
        "age": 73,
        "is_claimant_or_partner": True,
        "private_pension_income": 8_000,
        "dividend_income": 12_000,
    }
    people = {
        "first": {**spouse, "is_benunit_head": False},
        "second": {**spouse, "is_benunit_head": True},
    }
    election = "makes_marriage_allowance_election"
    for result in in_every_order(people, [election]):
        assert chosen(result, election) == ["second"]


def test_equal_gains_keep_entry_order_with_a_household_head():
    people = {
        "first": {"age": 40, "is_household_head": False},
        "second": {"age": 40, "is_household_head": True},
    }
    for result in in_every_order(people, [GAINS_RANK]):
        # A household head has no statutory priority for the simulation.
        assert list(result[GAINS_RANK].values()) == [1, 2]


@pytest.mark.parametrize(
    "variable, people, options",
    [
        ("winter_fuel_payment", pensioners(73, 73), {"region": "WALES"}),
        ("childcare_grant", student_parents(30, "TERTIARY", 4), {}),
        ("care_to_learn", student_parents(18, "UPPER_SECONDARY", 1), {}),
        (
            "makes_marriage_allowance_election",
            {
                name: {
                    "age": 73,
                    "is_claimant_or_partner": True,
                    "private_pension_income": 8_000,
                    "dividend_income": 12_000,
                }
                for name in ("first", "second")
            },
            {},
        ),
    ],
    ids=["winter fuel", "childcare grant", "care to learn", "election"],
)
def test_household_head_breaks_ties_except_for_care_to_learn(variable, people, options):
    people = {
        name: {
            **{key: value for key, value in facts.items() if key != "is_benunit_head"},
            "is_household_head": name == "second",
        }
        for name, facts in people.items()
    }
    for result in in_every_order(people, [variable], **options):
        # Main ignores household headship for Care to Learn.
        if variable == "care_to_learn":
            first = next(name for name in result[variable] if name != "child")
            assert chosen(result, variable) == [first]
        else:
            assert chosen(result, variable) == ["second"]


@pytest.mark.parametrize(
    "birth, amount", [(19460926, 300), (19460927, 300), (19460928, 200)]
)
def test_same_side_of_qualifying_week_cutoff_prefers_head(birth, amount):
    people = pensioners(80, 80)
    for partner in people.values():
        partner["date_of_birth"] = birth
    for result in in_every_order(people, ["winter_fuel_payment"]):
        assert result["winter_fuel_payment"] == pytest.approx(
            {"first": 0, "second": amount}, abs=0.01
        )


@pytest.mark.parametrize("children, limit", [(1, 20_107.24), (2, 28_914.48)])
@pytest.mark.parametrize("offset", [-0.01, 0, 0.01])
def test_equal_grant_assessments_at_exhaustion(children, limit, offset):
    # Regs 45 and 47: £9,727 + 52 × £199.62 or £11,118 + 52 × £342.24.
    assessment = {ASSESSMENT: limit + offset}
    people = student_parents(30, "TERTIARY", 3, assessment, assessment)
    people["child"]["childcare_expenses"] = 15_000
    if children == 2:
        people["other"] = {**people["child"], "age": 5}
    for result in in_every_order(people, ["childcare_grant"]):
        assert chosen(result, "childcare_grant") == (["second"] if offset < 0 else [])
        assert sum(result["childcare_grant"].values()) == pytest.approx(
            max(0, -offset), abs=0.01
        )
