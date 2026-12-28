"""The severe disability premium of a home with a commercial lodger.

One home's entry must not change another home's premium, an entered liability
must count like one the model works out, and leaving a lodger or landlord out
must never lower a premium.
"""

import copy
import random

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

YEAR = 2025
SINGLE = 52 * 82.90
WITHOUT = 52 * (92.05 + 43.20)
WITH = WITHOUT + SINGLE
IS_PREMIUM = "income_support_severe_disability_premium"
HB_BEFORE = "housing_benefit_severe_disability_premium_before_hospital_rules"
HB_PREMIUM = "housing_benefit_severe_disability_premium"
IS_AMOUNT = "income_support_applicable_amount"
HB_AMOUNT = "housing_benefit_applicable_amount"
OUTPUTS = (IS_PREMIUM, HB_BEFORE, HB_PREMIUM, IS_AMOUNT, HB_AMOUNT)
PATIENT = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"


def simulate(*homes, year=YEAR, **options):
    """Each home is a list of families and, optionally, household inputs. A
    family is a pair: its people, and its own inputs."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (families, household) in enumerate(homes):
        everyone = []
        for f, (people, inputs) in enumerate(families):
            members = [f"p{h}_{f}_{i}" for i in range(len(people))]
            situation["people"].update(
                (name, dated(person, year)) for name, person in zip(members, people)
            )
            everyone += members
            situation["benunits"][f"b{h}_{f}"] = {
                "members": members,
                **dated(inputs, year),
            }
        situation["households"][f"h{h}"] = {
            "members": everyone,
            **dated(household, year),
        }
    return Simulation(situation=situation, **options)


def dated(inputs, year):
    return {name: {year: value} for name, value in inputs.items()}


def first(simulation, name, year=YEAR):
    return float(simulation.calculate(name, year)[0])


HOST = dict(age=40, is_disabled_for_benefits=True, pip_dl_category="STANDARD")
LODGER = dict(age=30, rent_paid_as_lodger=1_040)
CLAIM = dict(housing_benefit_eligible=True)


def host_home(*lodgers, host=HOST, **family):
    return [([host], {**CLAIM, **family}), (list(lodgers), CLAIM)], {}


OTHER_HOMES = {
    "liability": dict(pays_rent_to_householder=True),
    "no liability": dict(pays_rent_to_householder=False),
}


@pytest.mark.parametrize("entry", OTHER_HOMES)
@pytest.mark.parametrize("entry_first", [False, True])
def test_another_homes_liability_leaves_the_premium_alone(entry, entry_first):
    other = [([dict(age=50)], CLAIM), ([dict(age=30, **OTHER_HOMES[entry])], CLAIM)]
    homes = [host_home(LODGER), (other, {})]
    simulation = simulate(*(homes[::-1] if entry_first else homes))
    row = 2 if entry_first else 0
    assert simulation.calculate(IS_AMOUNT, YEAR)[row] == pytest.approx(WITH, abs=0.01)
    assert simulation.calculate(HB_AMOUNT, YEAR)[row] == pytest.approx(WITH, abs=0.01)


@pytest.mark.parametrize("name", [IS_PREMIUM, HB_BEFORE])
def test_another_homes_premium_leaves_the_applicable_amounts_alone(name):
    other = [([dict(age=50)], {name: 1_000, **CLAIM})], {}
    for home, expected in ((host_home(LODGER), WITH), (([([HOST], CLAIM)], {}), WITH)):
        simulation = simulate(home, other)
        assert first(simulation, IS_AMOUNT) == pytest.approx(expected, abs=0.01)
        assert first(simulation, HB_AMOUNT) == pytest.approx(expected, abs=0.01)
        assert first(simulation, HB_PREMIUM) == pytest.approx(SINGLE, abs=0.01)


def test_an_entered_payer_and_an_inferred_one_in_the_same_home():
    entered = dict(age=30, pays_rent_to_householder=True)
    home = [([HOST], CLAIM), ([entered], CLAIM), ([LODGER], CLAIM)], {}
    simulation = simulate(home)
    assert first(simulation, IS_AMOUNT) == pytest.approx(WITH, abs=0.01)
    assert first(simulation, HB_AMOUNT) == pytest.approx(WITH, abs=0.01)


@pytest.mark.parametrize(
    "lodgers",
    [
        # HB reg 8(1)(b): a payer's partner is liable, however it was entered.
        [dict(age=30, pays_rent_to_householder=True), dict(age=29)],
        [dict(age=30), dict(age=29, pays_rent_to_householder=True)],
        [
            dict(age=30, pays_rent_to_householder=True),
            dict(age=29, pays_rent_to_householder=False),
        ],
        [LODGER, dict(age=29)],
        [LODGER, dict(age=29, pays_rent_to_householder=False)],
    ],
)
def test_the_payers_partner_is_left_out_however_the_liability_is_given(lodgers):
    simulation = simulate(host_home(*lodgers))
    assert first(simulation, HB_PREMIUM) == pytest.approx(SINGLE, abs=0.01)
    assert first(simulation, IS_AMOUNT) == pytest.approx(WITH, abs=0.01)
    assert first(simulation, HB_AMOUNT) == pytest.approx(WITH, abs=0.01)


def test_the_partner_rule_reaches_no_other_adult():
    son = dict(age=19)
    simulation = simulate(
        host_home(dict(age=40, pays_rent_to_householder=True), dict(age=39), son)
    )
    assert first(simulation, HB_PREMIUM) == 0
    assert first(simulation, IS_AMOUNT) == pytest.approx(WITH, abs=0.01)


@pytest.mark.parametrize("partner", [[], [dict(age=29)]])
def test_an_entry_of_no_liability_stands(partner):
    payer = dict(LODGER, pays_rent_to_householder=False)
    simulation = simulate(host_home(payer, *partner))
    assert first(simulation, IS_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)
    assert first(simulation, HB_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)


def test_an_array_covers_every_person():
    simulation = simulate(
        host_home(LODGER),
        (
            [([dict(age=50)], {}), ([dict(age=30, pays_rent_to_householder=True)], {})],
            {},
        ),
    )
    for each in (simulation.clone(), simulation.get_branch("other"), simulation):
        assert first(each, IS_AMOUNT) == pytest.approx(WITH, abs=0.01)
        each.set_input("pays_rent_to_householder", YEAR, np.zeros(4, dtype=bool))
        assert first(each, IS_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)
        assert first(each, HB_PREMIUM) == 0


def test_a_reform_and_its_baseline_keep_the_homes_apart():
    simulation = simulate(
        host_home(LODGER),
        (
            [([dict(age=50)], {}), ([dict(age=30, pays_rent_to_householder=True)], {})],
            {},
        ),
        reform={
            "gov.dwp.disability_premia.severe_single": {"2025-01-01.2030-12-31": 100}
        },
    )
    assert first(simulation, HB_AMOUNT) == pytest.approx(WITHOUT + 5_200, abs=0.01)
    assert first(simulation.baseline, HB_AMOUNT) == pytest.approx(WITH, abs=0.01)


PENSIONER = dict(age=72, aa_category="LOWER")


def without(name):
    class switch_off(Reform):
        def apply(self):
            self.neutralize_variable(name)

    return switch_off


def test_a_reform_that_removes_the_premium_removes_it_from_homes_with_a_lodger():
    working, pensioner = host_home(LODGER), host_home(LODGER, host=PENSIONER)
    simulation = simulate(working, reform=without("severe_disability_premium"))
    assert first(simulation, IS_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)
    assert first(simulation, HB_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)
    for name in ("severe_disability_premium", "pension_age_severe_disability_premium"):
        simulation = simulate(pensioner, reform=without(name))
        assert first(simulation, HB_PREMIUM) == 0
        assert first(simulation, "benefits_premiums") == 0


@pytest.mark.parametrize("lodgers", [[LODGER], [dict(age=17)]])
def test_a_reform_that_removes_one_benefits_premium_leaves_the_other(lodgers):
    for removed, zero, kept in (
        (HB_BEFORE, HB_AMOUNT, IS_AMOUNT),
        (IS_PREMIUM, IS_AMOUNT, HB_AMOUNT),
    ):
        simulation = simulate(host_home(*lodgers), reform=without(removed))
        assert first(simulation, zero) == pytest.approx(WITHOUT, abs=0.01)
        assert first(simulation, kept) == pytest.approx(WITH, abs=0.01)
    simulation = simulate(
        host_home(*lodgers, host=PENSIONER), reform=without(HB_BEFORE)
    )
    assert first(simulation, "benefits_premiums") == 0


@pytest.mark.parametrize("lodger", [LODGER, dict(age=30), dict(age=17)])
def test_a_reform_that_removes_the_total_of_premiums_leaves_none(lodger):
    simulation = simulate(
        host_home(lodger), reform=without("working_age_benefits_premiums")
    )
    assert first(simulation, IS_AMOUNT) == pytest.approx(52 * 92.05, abs=0.01)
    assert first(simulation, "benefits_premiums") == 0
    simulation = simulate(
        host_home(lodger, host=PENSIONER),
        reform=without("pension_age_benefits_premiums"),
    )
    assert first(simulation, "benefits_premiums") == 0


def test_a_reform_that_removes_the_liability_does_so_beside_any_home():
    other = [([dict(age=50)], {}), ([dict(age=30, pays_rent_to_householder=True)], {})]
    for homes in ([host_home(LODGER)], [host_home(LODGER), (other, {})]):
        simulation = simulate(*homes)
        simulation.apply_reform(without("pays_rent_to_householder"))
        assert first(simulation, IS_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)
        assert first(simulation, HB_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)


@pytest.mark.parametrize("country", ["WALES", "UNKNOWN"])
def test_the_earnings_disregard_follows_the_applicable_amount(country):
    # The disability premium would qualify by itself, so this host has none.
    host = dict(age=40, pip_dl_category="STANDARD")
    families, _ = host_home(LODGER, host=host)
    simulation = simulate((families, {"country": country}))
    premium = first(simulation, "benefits_premiums")
    assert premium == pytest.approx(SINGLE if country == "WALES" else 0, abs=0.01)
    eligible = first(simulation, "housing_benefit_special_earnings_disregard_eligible")
    assert eligible == (premium > 0)


def test_an_entered_pension_age_premium_is_never_lowered():
    for amount, expected in ((5_000, 5_000), (1_000, SINGLE), (0, SINGLE)):
        home = host_home(
            LODGER, host=PENSIONER, pension_age_severe_disability_premium=amount
        )
        simulation = simulate(home)
        assert first(simulation, HB_PREMIUM) == pytest.approx(expected, abs=0.01)


def couple_with_a_patient(*lodgers, age=40, **family):
    people = [dict(HOST, age=age), {"age": age - 1, PATIENT: True}]
    return [(people, {**CLAIM, **family}), *(([each], CLAIM) for each in lodgers)], {}


@pytest.mark.parametrize("age", [40, 72])
def test_a_hospital_stay_lowers_an_entered_premium_only_as_it_does_without_a_lodger(
    age,
):
    # The lodger's exclusion alone makes the hospital rules matter.
    name = "severe_disability_premium"
    alone = simulate(couple_with_a_patient(age=age, **{name: 5_000}))
    lodger = simulate(couple_with_a_patient(LODGER, age=age, **{name: 5_000}))
    after_rent_rules = simulate(
        couple_with_a_patient(LODGER, age=age, **{HB_BEFORE: 5_000})
    )
    # Schedule 3 paragraphs 14(5) and 20(6) (6(7) and 12 at pension age) give
    # one rate, in place of an entered amount where no rent rule is involved.
    assert first(alone, HB_PREMIUM) == pytest.approx(SINGLE, abs=0.01)
    assert first(after_rent_rules, HB_PREMIUM) == pytest.approx(SINGLE, abs=0.01)
    assert first(lodger, HB_PREMIUM) == 5_000


def test_an_entry_after_the_rent_rules_stands():
    for amount in (0, 1_000, 5_000):
        for lodgers in ([LODGER], [dict(age=17)]):
            simulation = simulate(
                host_home(*lodgers, **{HB_BEFORE: amount, IS_PREMIUM: amount})
            )
            assert first(simulation, HB_PREMIUM) == amount
            assert first(simulation, HB_AMOUNT) == pytest.approx(
                WITHOUT + amount, abs=0.01
            )
            assert first(simulation, IS_AMOUNT) == pytest.approx(
                WITHOUT + amount, abs=0.01
            )


@pytest.mark.parametrize("amount", [0, 1_000, 5_000])
def test_an_entry_after_the_rent_rules_stands_beside_other_amounts(amount):
    # An amount entered with the lodger counted.
    counted = simulate(
        host_home(
            LODGER,
            host=PENSIONER,
            pension_age_severe_disability_premium=2_000,
            **{HB_BEFORE: amount},
        )
    )
    assert first(counted, HB_PREMIUM) == amount
    # Counting this lodger, whose PIP stopped in hospital, gives the couple one
    # rate. Without the lodger the stay changes nothing.
    qualifying = dict(HOST, age=39)
    families = [
        ([HOST, qualifying], {**CLAIM, HB_BEFORE: amount}),
        ([{**LODGER, PATIENT: True}], CLAIM),
    ]
    assert first(simulate((families, {})), HB_PREMIUM) == amount
    del families[0][1][HB_BEFORE]
    assert first(simulate((families, {})), HB_PREMIUM) == pytest.approx(
        2 * SINGLE, abs=0.01
    )


@pytest.mark.parametrize("lodgers", [[LODGER], [dict(age=30)], [dict(age=17)]])
def test_an_entered_total_of_premiums_stands(lodgers):
    simulation = simulate(host_home(*lodgers, working_age_benefits_premiums=5_000))
    assert first(simulation, IS_AMOUNT) == pytest.approx(52 * 92.05 + 5_000, abs=0.01)
    assert first(simulation, "benefits_premiums") == 5_000
    if lodgers != [dict(age=17)]:
        home = host_home(*lodgers, host=PENSIONER, pension_age_benefits_premiums=5_000)
        assert first(simulate(home), "benefits_premiums") == 5_000


def draw_home(draw):
    """A home with a head's family, a lodger's family and perhaps a third."""
    old = draw.random() < 0.3
    qualifying = dict(aa_category="LOWER") if old else dict(pip_dl_category="STANDARD")
    head = [dict(age=72 if old else 45, **qualifying)]
    if draw.random() < 0.5:
        second = draw.choice([{}, qualifying, {PATIENT: True}, {"is_blind": True}])
        head.append(dict(age=70 if old else 44, **second))
    if draw.random() < 0.2:
        head[0][
            "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
        ] = True
    family = {}
    if draw.random() < 0.3:
        family["severe_disability_premium"] = draw.choice([0, 1_000, 5_000])
    payer = dict(
        age=35,
        rent_paid_as_lodger=draw.choice([0, 0.01, 1_040]),
        householder_rent_agreement_type=draw.choice(
            ["UNKNOWN", "UNKNOWN", "COMMERCIAL", "NON_COMMERCIAL"]
        ),
        householder_relationship=draw.choice(
            ["UNKNOWN", "UNKNOWN", "NOT_CLOSE_RELATIVE", "CLOSE_RELATIVE"]
        ),
    )
    payer.update(draw.choice([{}, {}, qualifying, {PATIENT: True}]))
    lodgers = [payer]
    if draw.random() < 0.4:
        lodgers.append(
            dict(age=34, **draw.choice([{}, dict(pip_dl_category="STANDARD")]))
        )
    if draw.random() < 0.2:
        lodgers.append(dict(age=draw.choice([5, 17, 19])))
    families = [(head, family), (lodgers, {})]
    if draw.random() < 0.4:
        third = dict(age=draw.choice([17, 18, 50]), rent_paid_as_lodger=0)
        third["rent_paid_as_lodger"] = draw.choice([0, 520])
        families.append(
            (
                [third],
                draw.choice([{}, {}, {"liable_for_share_of_household_rent": True}]),
            )
        )
    head[0]["is_household_head"] = True
    nation = draw.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
    return families, {"country": nation}


def with_payers(home, change):
    families, household = copy.deepcopy(home)
    for people, _ in families[1:]:
        for person in people:
            if person.get("rent_paid_as_lodger", 0) > 0:
                change(person)
    return families, household


def assert_equal_outputs(one, two, names=OUTPUTS):
    for name in names:
        expected = np.asarray(one.calculate(name, YEAR))
        actual = np.asarray(two.calculate(name, YEAR))[: len(expected)]
        assert actual == pytest.approx(expected, abs=0.01), name


@pytest.mark.parametrize("seed", range(3))
def test_drawn_homes_get_the_same_beside_any_other_home(seed):
    draw = random.Random(seed)
    homes = [draw_home(draw) for _ in range(150)]
    alone = simulate(*homes)
    for entries in (
        (dict(pays_rent_to_householder=True), {}),
        (dict(pays_rent_to_householder=False), {IS_PREMIUM: 700, HB_BEFORE: 0}),
    ):
        other = [([dict(age=50)], {}), ([dict(age=30, **entries[0])], entries[1])], {}
        # A premium that another home enters is itself returned as stored, but
        # nothing worked out from it changes.
        names = [name for name in OUTPUTS if name not in entries[1]]
        assert_equal_outputs(alone, simulate(*homes, other), names)


def test_drawn_homes_with_entries_of_their_own_match_themselves_alone():
    draw = random.Random(10)

    def enter(person):
        choice = draw.choice([True, False, None])
        if choice is not None:
            person["pays_rent_to_householder"] = choice

    homes = [with_payers(draw_home(draw), enter) for _ in range(40)]
    # Homes differ here in who is given a liability, and in no other input that
    # has a formula: another home's entry for those still counts, which #3387 repairs.
    for families, _ in homes:
        for _, inputs in families:
            inputs.clear()
    together = simulate(*homes)
    row = 0
    for home in homes:
        alone = simulate(home)
        for name in OUTPUTS:
            expected = np.asarray(alone.calculate(name, YEAR))
            actual = together.calculate(name, YEAR)[row : row + len(expected)]
            assert np.asarray(actual) == pytest.approx(expected, abs=0.01), (name, home)
        row += len(home[0])


@pytest.mark.parametrize("seed", range(3))
def test_drawn_payers_count_the_same_entered_or_worked_out(seed):
    draw = random.Random(100 + seed)
    homes = [draw_home(draw) for _ in range(150)]

    def enter(person):
        person["rent_paid_as_lodger"] = 0
        person["pays_rent_to_householder"] = True

    entered = [with_payers(home, enter) for home in homes]
    assert_equal_outputs(simulate(*homes), simulate(*entered))


@pytest.mark.parametrize("seed", range(3))
def test_leaving_people_out_never_lowers_a_premium(seed):
    draw = random.Random(200 + seed)
    homes = [draw_home(draw) for _ in range(150)]
    counted = simulate(
        *(
            with_payers(
                home,
                lambda p: p.update(householder_rent_agreement_type="NON_COMMERCIAL"),
            )
            for home in homes
        )
    )
    left_out = simulate(*homes)
    raised = 0
    for name in OUTPUTS:
        before = np.asarray(counted.calculate(name, YEAR))
        after = np.asarray(left_out.calculate(name, YEAR))
        assert (after >= before - 0.01).all(), name
        raised += (after > before + 0.01).sum()
    assert raised > 0


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("host", [HOST, PENSIONER])
def test_former_partner_paying_for_their_previous_shared_home(country, host):
    # HB reg 9(1)(c)(i) applies even on commercial terms.
    payer = dict(
        LODGER,
        householder_rent_agreement_type="COMMERCIAL",
        householder_relationship="NOT_CLOSE_RELATIVE",
        housing_benefit_regulation_9_exclusion=True,
    )
    families, _ = host_home(payer, host=host)
    simulation = simulate((families, {"country": country}))
    assert first(simulation, HB_BEFORE) == 0
    assert first(simulation, HB_PREMIUM) == 0
    if host == HOST:
        assert first(simulation, HB_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)
        expected = WITHOUT if country == "NORTHERN_IRELAND" else WITH
        assert first(simulation, IS_AMOUNT) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("neutralised", [False, True])
@pytest.mark.parametrize("name", ["working_age_benefits_premiums", "benefits_premiums"])
def test_zero_premium_total_keeps_the_ordinary_earnings_disregard(neutralised, name):
    home = host_home(
        LODGER,
        host=dict(age=40, pip_dl_category="STANDARD"),
        housing_benefit_net_earnings=5_200,
        **({} if neutralised else {name: 0}),
    )
    simulation = simulate(home, **({"reform": without(name)} if neutralised else {}))
    assert first(simulation, "benefits_premiums") == 0
    assert first(simulation, HB_AMOUNT) == pytest.approx(52 * 92.05, abs=0.01)
    assert not first(simulation, "housing_benefit_special_earnings_disregard_eligible")
    assert (
        first(simulation, "housing_benefit_applied_standard_earnings_disregard")
        == 52 * 5
    )


@pytest.mark.parametrize(
    "terms",
    [
        {"householder_relationship": "CLOSE_RELATIVE"},
        {"householder_rent_agreement_type": "NON_COMMERCIAL"},
    ],
)
def test_separate_liability_to_the_same_landlord_for_income_support(terms):
    families = [
        ([dict(HOST, rent_paid_as_lodger=1_040)], CLAIM),
        ([dict(age=60)], CLAIM),
        ([dict(LODGER, **terms)], CLAIM),
    ]
    simulation = simulate((families, {}))
    assert first(simulation, IS_AMOUNT) == pytest.approx(WITH, abs=0.01)
    assert first(simulation, HB_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)


@pytest.mark.parametrize("shared", [SINGLE, 5_000])
def test_lodger_lifts_the_pension_age_bar_independently_of_shared_amount(shared):
    home = host_home(
        LODGER,
        host=PENSIONER,
        severe_disability_premium=shared,
        pension_age_severe_disability_premium=0,
    )
    simulation = simulate(home)
    assert first(simulation, HB_PREMIUM) == pytest.approx(SINGLE, abs=0.01)
    assert first(simulation, HB_AMOUNT) == pytest.approx(
        52 * (244.40 + 82.90), abs=0.01
    )


@pytest.mark.parametrize("name", ["working_age_benefits_premiums", "benefits_premiums"])
@pytest.mark.parametrize("mode", ["neutralised", "entered", "neighbour"])
def test_disabled_tenant_keeps_disregard_with_zero_total(name, mode):
    tenant = dict(age=40, employment_income=9_000, is_disabled_for_benefits=True)
    claim = dict(CLAIM, housing_benefit_on_passporting_benefit=False)
    if mode == "entered":
        claim[name] = 0
    homes = [([([tenant], claim)], {"rent": 6_000})]
    if mode == "neighbour":
        homes.append(([([dict(age=45)], {name: 1_000})], {"rent": 6_000}))
    options = {"reform": without(name)} if mode == "neutralised" else {}
    simulation = simulate(*homes, **options)
    # 65% taper after the £20 weekly disregard and £92.05 allowance.
    expected = 6_000 - 0.65 * (9_000 - 52 * (20 + 92.05))
    assert first(simulation, "housing_benefit") == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("lodger", [True, False])
@pytest.mark.parametrize("commercial", [True, False])
def test_separate_rent_to_claimants_mother(lodger, commercial):
    son = dict(HOST, rent_paid_as_lodger=1_040, householder_relationship="PARENT")
    families = [([son], CLAIM), ([dict(age=75, aa_category="LOWER")], CLAIM)]
    if lodger:
        terms = "COMMERCIAL" if commercial else "NON_COMMERCIAL"
        families.append(([dict(LODGER, householder_rent_agreement_type=terms)], CLAIM))
    simulation = simulate((families, {}))
    assert first(simulation, IS_PREMIUM) == pytest.approx(SINGLE, abs=0.01)


def test_northern_ireland_keeps_shared_income_support_premium():
    families, _ = host_home(LODGER)
    simulation = simulate((families, {"country": "NORTHERN_IRELAND"}))
    assert (
        first(simulation, IS_PREMIUM)
        == first(simulation, "severe_disability_premium")
        == 0
    )
    assert first(simulation, HB_PREMIUM) == pytest.approx(SINGLE, abs=0.01)


def test_regulation_9_counts_payers_partner():
    payer = dict(
        LODGER, pip_dl_category="STANDARD", housing_benefit_regulation_9_exclusion=True
    )
    simulation = simulate(host_home(payer, dict(age=29)))
    assert first(simulation, HB_PREMIUM) == 0
    assert first(simulation, IS_PREMIUM) == pytest.approx(SINGLE, abs=0.01)


def test_rent_increase_does_not_turn_joint_tenant_into_lodger():
    head = dict(HOST, is_household_head=True, is_liable_for_household_rent=True)
    tenant = dict(
        age=30,
        is_liable_for_household_rent=True,
        householder_rent_agreement_type="COMMERCIAL",
    )
    home = (
        [([head], CLAIM), ([tenant], CLAIM)],
        dict(rent=9_000, tenure_type="RENT_FROM_COUNCIL"),
    )
    simulation = simulate(
        home, reform={"gov.contrib.policyengine.economy.rent": {str(YEAR): 0.1}}
    )
    assert first(simulation, HB_AMOUNT) == pytest.approx(WITHOUT, abs=0.01)
    assert not simulation.calculate("pays_rent_to_householder", YEAR)[1]
