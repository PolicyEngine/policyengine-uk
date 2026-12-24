"""Property-based tests for the Marriage Allowance (ITA 2007 ss. 55A-55E).

An election by one spouse or civil partner cuts their own personal allowance
by the transferable amount (s. 55B(6)) and gives the other a Step 6 tax
reduction of the appropriate percentage of it, capped at their Step 5 tax
(s. 55A(2), s. 55B(1), (3), s. 29(2)). The couple elects only when the
conditions allow it and it lowers their combined income tax before the winter
fuel payment charge, which is what the election weighs: within its branches
the charge can differ only through benefits, which the election does not
weigh (an intended modelling choice; WINTER_FUEL_COUPLE pins a case where
electing starts the charge). An election can also change the charge by
changing a landlord's property allowance route. "Income tax" below means tax
before the charge.

Invariants, for any generated population of couples with every kind of
taxable income, some with residential finance costs, in England, Wales or
Scotland:

1. The couple's income tax is never higher than with no election under the
   model's property allowance route. The route weighs the whole bill,
   charge included, so across routes tax before the charge can rise.
2. Differential against brute force: the model's election gives the lowest
   couple income tax of no election, the first spouse electing and the second
   spouse electing, among those the conditions and the gaining spouse's
   take-up allow, each run with the election fixed and the property
   allowance route held at the model's (the route is settled first, then
   the election under it), so this checks the election, not the route; the
   Scottish landlord test and the YAML check the route. The conditions are
   read in each position, since an election can move the gaining partner's
   allowance between incomes (s. 25(2)).
3. Once a spouse has elected, the gaining partner's reduction, allowance and
   income tax (less the High Income Child Benefit Charge, which falls on
   whichever partner has the higher income) do not depend on the electing
   spouse's income, and the electing spouse's allowance falls by exactly the
   transferable amount.
4. Accounting: in each couple what one spouse gives up the other receives, at
   most one spouse elects, the reduction is the appropriate percentage of the
   transferable amount or the tax left to reduce if less, and the gaining
   partner's tax falls by at most the reduction and does not rise (it can
   fall by less where the election moves their allowance between incomes,
   s. 25(2)).
5. The couple's income tax, with the election the model makes, never falls
   when either spouse has more income, in populations without finance costs.
   The finance-cost reduction is at the property basic rate (the basic rate
   before 2027-28; ITTOIA 2005 s. 274AA), so more property profit taxed
   below that rate (the Scottish starter rate, and from 2027-28 the Scottish
   basic and intermediate rates too) can lower tax. One rule of the Act can
   break this, by at most the reduction. A person who pays the dividend nil
   rate can gain only if they would pay no dividend upper rate without it
   (s. 55B(2)(ba)), and s. 25(2) would then set their allowances against the
   dividends once enough of them bore that rate. So a little more income can
   bring the reduction to someone whose savings and dividends take their
   income just past the basic rate limit (DIVIDEND_TEST_COUPLE). The electing
   spouse meets the same test (s. 55C(1)(ca)). The test allows a fall only
   where a spouse in that range fails the income conditions on the lower
   income, meets them on the higher one under the same election, and the
   higher income brings a reduction the lower one did not. The fall can then
   be no more than that reduction.
6. No one outside a married couple gives up or receives anything.
7. Differential against the tax bands: outside Scotland, with no dividends or
   property income, a person meets the income conditions exactly when the
   model's own band variables put none of their income above the basic rate
   limit, with pension relief and Gift Aid (which extends the limits, ITA
   2007 s. 414(2)(b)) in play.
8. Without finance costs, the property allowance route the model takes
   never gives the couple more income tax than taking no property allowance.
   The model compares tax only for spouses in the range of invariant 5
   (DIVIDEND_TEST_LANDLORD) and takes the allowance without comparing for
   everyone else.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

PROPERTY_SETTINGS = settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
# 2019 has a 1,250 transferable amount, 2026 current rates and the 10.75%
# dividend ordinary rate, 2027 the property and savings rates (Finance Act
# 2026).
YEARS = [2019, 2026, 2027]
REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND"]
INCOMES = {
    "employment_income": 60_000,
    "self_employment_income": 20_000,
    "private_pension_income": 20_000,
    "state_pension": 15_000,
    "savings_interest_income": 20_000,
    "dividend_income": 15_000,
    "property_income": 10_000,
}
# Residential finance costs give the landlord a Step 6 reduction of their own
# (ITTOIA 2005 s. 274AA), deducted before the Marriage Allowance reduction.
# They also make the property allowance a choice that income tax weighs in
# branches of its own, which is slow, so about a quarter of the generated
# populations have them, and LANDLORD_COUPLE is always tried.
FINANCE_COSTS = 10_000
# A landlord whose finance-cost reduction clears their tax, married to a
# low earner who would pay 138 to elect: electing saves the landlord nothing.
LANDLORD_COUPLE = [
    dict(
        adults=[
            dict(age=40, property_income=20_000.0, property_finance_costs=15_000.0),
            dict(age=38, employment_income=12_000.0),
        ],
        married=True,
        children=[],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
# A low earner whose small lettings are within the property allowance. Full
# relief and an election save the couple 114; electing out of the allowance
# for the finance-cost reduction saves the low earner 132 but stops the
# election, costing the couple 120 more. The route must be weighed on the
# couple's tax (independent review of #1963, 12 Oct 2026).
SMALL_LETTINGS_COUPLE = [
    dict(
        adults=[
            dict(age=40, employment_income=30_000.0),
            dict(
                age=38,
                employment_income=12_000.0,
                property_income=800.0,
                property_rental_income=800.0,
                property_finance_costs=200.0,
            ),
        ],
        married=True,
        children=[],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
# Both spouses' dividends bear 10.75% in 2026, so either electing saves the
# couple 252 - 1,260 x 10.75% = 116.55. Only A would claim, so B elects.
# Applying the gaining spouse's take-up after choosing the direction made
# the couple's tax fall as A's dividends rose past B's, and let the
# property allowance (A's 200 of lettings) move which draw counted
# (independent review of #1963, 8 Dec 2026).
DIVIDEND_COUPLE = [
    dict(
        adults=[
            dict(
                age=40,
                dividend_income=20_000.0,
                property_income=200.0,
                property_rental_income=200.0,
                would_claim_marriage_allowance=True,
            ),
            dict(
                age=38,
                dividend_income=20_100.0,
                would_claim_marriage_allowance=False,
            ),
        ],
        married=True,
        children=[],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
# Electing moves £100 of the gaining partner's allowance onto their
# dividends (s. 25(2)), which costs 20 at Step 5 and lets them gain 252: tax
# 7,254 against 7,486, with the conditions met only in the electing
# position (independent review of #1963, 8 Dec 2026).
REALLOCATING_COUPLE = [
    dict(
        adults=[
            dict(
                age=40,
                employment_income=50_000.0,
                savings_interest_income=300.0,
                dividend_income=100.0,
            ),
            dict(age=38),
        ],
        married=True,
        children=[],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
# A Scottish landlord with finance costs takes full relief and gains from
# their spouse's election. Forced to elect with the route free, the spouse
# would move the landlord to the finance-cost reduction, on which they fail
# the rate conditions (independent review of #1963, 10 Dec 2026).
SCOTTISH_LANDLORD_COUPLE = [
    dict(
        adults=[
            dict(
                age=40,
                employment_income=34_471.0,
                dividend_income=15_000.0,
                property_income=800.0,
                property_finance_costs=800.0,
                would_claim_marriage_allowance=True,
            ),
            dict(age=38, would_claim_marriage_allowance=True),
        ],
        married=True,
        children=[],
        region="SCOTLAND",
        married_couples_allowance=0.0,
    )
]
# Electing saves 0.008 before rounding, a penny after (same review).
PENNY_COUPLE = [
    dict(
        adults=[
            dict(age=40, employment_income=30_000.0),
            dict(age=38, employment_income=12_569.96),
        ],
        married=True,
        children=[],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
# The gaining partner, on 70,000, pays half the High Income Child Benefit
# Charge until the electing partner's income passes theirs, when it moves to
# the elector.
CHILD_BENEFIT_COUPLE = [
    dict(
        adults=[
            dict(age=40, employment_income=20_000.0),
            dict(age=38, employment_income=70_000.0),
        ],
        married=True,
        children=[5],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
# Pay of 46,810, 300 of savings and 3,400 of dividends in 2026-27 leave 37,940
# after the Personal Allowance, 240 over the basic rate limit. Without the
# dividend nil rate, setting 3,400 more of the allowance against dividends would
# cost 3,400 x 20% = 680 on pay and save 3,160 x 10.75% + 240 x 35.75% = 425.50.
# That costs 254.50, more than the 252 reduction it would win, so 240 of
# dividends would bear the upper rate and the person cannot gain
# (s. 55B(2)(ba)). With 20 more pay it would save 3,140 x 10.75% + 260 x 35.75%
# = 430.50 and cost 249.50, less than the reduction, so no dividends would be
# left to bear that rate and the person can gain.
DIVIDEND_TEST_COUPLE = [
    dict(
        adults=[
            dict(
                age=40,
                employment_income=46_810.0,
                savings_interest_income=300.0,
                dividend_income=3_400.0,
            ),
            dict(age=38),
        ],
        married=True,
        children=[],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
# The same couple with 20 of lettings within the property allowance. Using the
# allowance leaves the case above: 7,219.75. Electing out of it (ITTOIA 2005
# s. 783BJ) adds 20 of income, as 20 more pay does, and wins the reduction:
# 7,180.
DIVIDEND_TEST_LANDLORD = [
    dict(
        DIVIDEND_TEST_COUPLE[0],
        adults=[
            dict(
                DIVIDEND_TEST_COUPLE[0]["adults"][0],
                property_income=20.0,
                property_rental_income=20.0,
            ),
            dict(age=38),
        ],
    )
]
ELECTION = "makes_marriage_allowance_election"
TAKE_UP = "would_claim_marriage_allowance"
# The tax the election weighs (makes_marriage_allowance_election.COMPARED_TAX).
TAX = "income_tax_before_winter_fuel_payment_charge"
# A mixed-age couple with children (2026). Electing saves 114 before the
# charge, which ends their £1 of Universal Credit, a relevant benefit (ITEPA
# 2003 s. 681I(4)), so the elder's £200 winter fuel payment is charged back:
# income tax including the charge rises from 7,002.26 to 7,088.26.
WINTER_FUEL_COUPLE = [
    dict(
        adults=[
            dict(
                age=70,
                employment_income=28_581.31818,
                savings_interest_income=20_000.0,
            ),
            dict(age=45, employment_income=12_000.0),
        ],
        married=True,
        children=[12, 8],
        region="LONDON",
        married_couples_allowance=0.0,
    )
]
VARIABLES = [
    ELECTION,
    "is_marriage_allowance_spouse",
    "marriage_allowance_transferable_amount",
    "marriage_allowance_relinquished",
    "marriage_allowance",
    "marriage_allowance_appropriate_percentage",
    "marriage_allowance_tax_reduction",
    "marriage_allowance_tax_reduction_limit",
    "meets_marriage_allowance_income_conditions",
    "personal_allowance",
    TAX,
    "income_tax",
    "CB_HITC",
    TAKE_UP,
    "uses_property_allowance",
    "net_income",
    "allowances",
    "savings_interest_income",
    "dividend_income",
]
TOLERANCE = 0.01
# How far past the basic rate limit a person's income can go with savings and
# dividends within their nil rates: the personal savings allowance for a person
# with higher rate income (s. 12B) and the dividend allowance (s. 13A).
BASIC_RATE_LIMIT = {2019: 37_500, 2026: 37_700, 2027: 37_700}
NIL_RATES = {2019: 500 + 2_000, 2026: 500 + 500, 2027: 500 + 500}


def amounts(cap):
    # Many incomes are zero, so the allowances and bands are often unused.
    return st.one_of(st.just(0.0), st.floats(0, cap))


def take_up():
    return st.sampled_from([True, True, True, False])


@st.composite
def adults(draw, finance_costs=False):
    age = draw(st.integers(18, 100))
    adult = dict(age=age)
    for variable, cap in INCOMES.items():
        if variable == "state_pension" and age < 67:
            continue
        adult[variable] = draw(amounts(cap))
    if finance_costs:
        adult["property_finance_costs"] = draw(amounts(FINANCE_COSTS))
    adult[TAKE_UP] = draw(take_up())
    return adult


@st.composite
def families(draw, finance_costs=False):
    return dict(
        adults=[
            draw(adults(finance_costs))
            for _ in range(draw(st.sampled_from([1, 2, 2, 2])))
        ],
        married=draw(st.sampled_from([True, True, True, False])),
        children=[draw(st.integers(0, 15)) for _ in range(draw(st.integers(0, 2)))],
        region=draw(st.sampled_from(REGIONS)),
        # s. 55B(2)(d): now and then the first adult claims married couple's
        # allowance.
        married_couples_allowance=draw(st.sampled_from([0.0] * 9 + [11_270.0])),
    )


def situation(units, year, election=None, bump=None, pins=None):
    """One simulation holding every family.

    ``election``, one value per person in order, fixes who elects.
    ``bump`` is (family index, adult index, variable, amount) to add.
    ``pins`` maps other variables to one value per person in order.
    """
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        names = []
        for j, adult in enumerate(unit["adults"]):
            # The roles are given, not inferred: inference from ages alone
            # can read a couple aged 18 and 100 as parent and child.
            person = {
                "state_pension": {year: 0.0},
                "is_claimant_or_partner": {year: True},
            }
            for variable, value in adult.items():
                person[variable] = {year: value}
            if j == 0:
                person["married_couples_allowance"] = {
                    year: unit["married_couples_allowance"]
                }
            if bump is not None and bump[:2] == (i, j):
                person[bump[2]] = {year: adult.get(bump[2], 0.0) + bump[3]}
            people[f"p{i}_{j}"] = person
            names.append(f"p{i}_{j}")
        for k, age in enumerate(unit["children"]):
            people[f"c{i}_{k}"] = {
                "age": {year: age},
                "is_claimant_or_partner": {year: False},
            }
            names.append(f"c{i}_{k}")
        benunits[f"b{i}"] = {
            "members": names,
            "is_married": {year: unit["married"] and len(unit["adults"]) == 2},
        }
        households[f"h{i}"] = {"members": names, "region": {year: unit["region"]}}
    pins = dict(pins or {})
    if election is not None:
        pins[ELECTION] = [bool(elects) for elects in election]
    for variable, values in pins.items():
        for person, value in zip(people.values(), values):
            person[variable] = {year: value}
    return {"people": people, "benunits": benunits, "households": households}


def calculate(units, year, **kwargs):
    sim = Simulation(situation=situation(units, year, **kwargs))
    values = {v: np.asarray(sim.calculate(v, year)) for v in VARIABLES}
    values["benunit"] = np.asarray(sim.populations["benunit"].members_entity_id)
    return values


def per_person(units, adult_value, child_value=0.0):
    """One value per person in input order: adults, then children."""
    return np.array(
        [
            value
            for unit in units
            for value in [adult_value(unit, j) for j in range(len(unit["adults"]))]
            + [child_value] * len(unit["children"])
        ]
    )


def couple_total(values, variable):
    """Each person's couple total of ``variable``."""
    total = np.bincount(values["benunit"], weights=values[variable])
    return total[values["benunit"]]


def won_by_the_dividend_test(units, year, low, high):
    """The Marriage Allowance reduction that only the higher income wins through
    s. 55B(2)(ba), or s. 55C(1)(ca) for the elector, for each couple, and nil
    for every other couple (invariant 5). ``low`` and ``high`` are the results
    for ``units`` and for the same people with more income.

    The spouse it turns on has savings and dividends that take the higher income
    past the basic rate limit by no more than their nil rates cover. They meet
    the income conditions on the higher income, and fail them on the lower one
    with the same spouse electing."""
    same_election = calculate(units, year, election=high[ELECTION])
    past_limit = high["net_income"] - high["allowances"] - BASIC_RATE_LIMIT[year]
    met = "meets_marriage_allowance_income_conditions"
    newly_met = (
        high["is_marriage_allowance_spouse"]
        & (high["savings_interest_income"] > 0)
        & (high["dividend_income"] > 0)
        & (past_limit > 0)
        & (past_limit <= NIL_RATES[year] + TOLERANCE)
        & high[met]
        & ~same_election[met]
    )
    reduction = "marriage_allowance_tax_reduction"
    values = dict(
        benunit=high["benunit"],
        newly_met=newly_met,
        gained=np.maximum(0, high[reduction] - low[reduction]),
    )
    return couple_total(values, "gained") * (couple_total(values, "newly_met") > 0)


def check_tax_never_falls(units, year, low, high, message):
    """The higher income brings no couple less tax, beyond a reduction that
    ``won_by_the_dividend_test`` allows. That takes a simulation of its own, so
    it is worked out only where some couple's tax falls."""
    fall = couple_total(low, TAX) - couple_total(high, TAX)
    if np.any(fall > TOLERANCE):
        fall = fall - won_by_the_dividend_test(units, year, low, high)
    assert np.all(fall <= TOLERANCE), message


def spouses_by_order(values):
    """Masks for the first and second spouse of each couple, in input order."""
    spouse = values["is_marriage_allowance_spouse"]
    first = np.zeros_like(spouse)
    second = np.zeros_like(spouse)
    seen = set()
    for i, (is_spouse, unit) in enumerate(zip(spouse, values["benunit"])):
        if not is_spouse:
            continue
        if unit in seen:
            second[i] = True
        else:
            first[i] = True
            seen.add(unit)
    return first, second


@st.composite
def populations(draw):
    finance_costs = draw(st.sampled_from([False, False, False, True]))
    return draw(st.lists(families(finance_costs), min_size=1, max_size=8))


couple_populations = populations()


@PROPERTY_SETTINGS
@given(units=couple_populations, year=st.sampled_from(YEARS))
@example(units=LANDLORD_COUPLE, year=2026)
@example(units=SMALL_LETTINGS_COUPLE, year=2026)
@example(units=WINTER_FUEL_COUPLE, year=2026)
@example(units=PENNY_COUPLE, year=2026)
def test_election_never_raises_the_couples_tax(units, year):
    model = calculate(units, year)
    route = {"uses_property_allowance": model["uses_property_allowance"]}
    none = calculate(units, year, election=np.zeros_like(model[ELECTION]), pins=route)
    model_tax = couple_total(model, TAX)
    none_tax = couple_total(none, TAX)
    assert np.all(model_tax <= none_tax + TOLERANCE), units
    # A couple that elects saves what rounds to at least a penny: the model
    # rounds each saving to pennies before comparing.
    elects = couple_total(model, ELECTION) > 0
    assert np.all(model_tax[elects] <= none_tax[elects] - TOLERANCE / 2 + 1e-6), units


@PROPERTY_SETTINGS
@given(units=couple_populations, year=st.sampled_from(YEARS))
@example(units=LANDLORD_COUPLE, year=2026)
@example(units=SMALL_LETTINGS_COUPLE, year=2026)
@example(units=WINTER_FUEL_COUPLE, year=2026)
@example(units=DIVIDEND_COUPLE, year=2026)
@example(units=REALLOCATING_COUPLE, year=2026)
@example(units=SCOTTISH_LANDLORD_COUPLE, year=2027)
def test_election_is_the_best_allowed_choice(units, year):
    model = calculate(units, year)
    # The route is settled before the election, which is then weighed under
    # it, so each run holds the model's route: forcing an election can
    # otherwise move a landlord to a route on which they fail the conditions.
    route = {"uses_property_allowance": model["uses_property_allowance"]}
    none = calculate(units, year, election=np.zeros_like(model[ELECTION]), pins=route)
    first, second = spouses_by_order(model)
    options = [none]
    allowed = [np.ones_like(first)]
    claims_mca = per_person(
        units, lambda unit, j: float(j == 0 and unit["married_couples_allowance"] > 0)
    )
    no_mca = couple_total(dict(benunit=model["benunit"], mca=claims_mca), "mca") == 0
    for elector in [first, second]:
        run = calculate(units, year, election=elector, pins=route)
        gainer = model["is_marriage_allowance_spouse"] & ~elector
        # s. 55C(1)(b), (c): the elector has an allowance and, with it cut,
        # pays only basic rates; s. 55B(2)(b): so does the gaining partner,
        # with the election in force; s. 55B(2)(d): no married couple's
        # allowance. The gaining partner would claim.
        conditions = (
            elector
            & (none["personal_allowance"] > 0)
            & run["meets_marriage_allowance_income_conditions"]
        ) | (
            gainer & run["meets_marriage_allowance_income_conditions"] & model[TAKE_UP]
        )
        couple_ok = (
            couple_total(dict(benunit=model["benunit"], ok=conditions), "ok") == 2
        ) & no_mca
        options.append(run)
        allowed.append(couple_ok)
    best = couple_total(none, TAX)
    for run, ok in zip(options[1:], allowed[1:]):
        best = np.where(ok, np.minimum(best, couple_total(run, TAX)), best)
    np.testing.assert_allclose(
        couple_total(model, TAX), best, atol=TOLERANCE, err_msg=str(units)
    )


def test_scottish_landlord_takes_full_relief_for_the_election():
    # The election decides the route here: on full relief the landlord meets
    # the rate conditions and gains from the spouse's election; on the
    # finance-cost reduction they do not (independent review of #1963).
    units, year = SCOTTISH_LANDLORD_COUPLE, 2027
    model = calculate(units, year)
    assert model["uses_property_allowance"].tolist() == [True, False]
    assert model[ELECTION].tolist() == [False, True]
    for route in ([False, False], [True, False]):
        none = calculate(
            units,
            year,
            election=[False, False],
            pins={"uses_property_allowance": route},
        )
        assert couple_total(model, TAX)[0] < couple_total(none, TAX)[0] - TOLERANCE
    other_route = calculate(
        units,
        year,
        election=[False, True],
        pins={"uses_property_allowance": [False, False]},
    )
    assert not other_route["meets_marriage_allowance_income_conditions"][0]


@st.composite
def bumped(draw, finance_costs=None):
    units = (
        draw(populations())
        if finance_costs is None
        else draw(st.lists(families(finance_costs), min_size=1, max_size=8))
    )
    i = draw(st.integers(0, len(units) - 1))
    j = draw(st.integers(0, len(units[i]["adults"]) - 1))
    variables = [
        v for v in INCOMES if v != "state_pension" or units[i]["adults"][j]["age"] >= 67
    ]
    return units, (i, j, draw(st.sampled_from(variables)), draw(st.floats(1, 30_000)))


@PROPERTY_SETTINGS
@given(case=bumped(), year=st.sampled_from(YEARS))
@example(case=(CHILD_BENEFIT_COUPLE, (0, 0, "employment_income", 60_000.0)), year=2026)
def test_gaining_partner_is_independent_of_the_electors_income(case, year):
    units, (i, j, variable, amount) = case
    base = calculate(units, year)
    # The bumped adult elects wherever they are a spouse.
    person_index = (
        sum(len(unit["adults"]) + len(unit["children"]) for unit in units[:i]) + j
    )
    election = np.zeros_like(base[ELECTION])
    election[person_index] = base["is_marriage_allowance_spouse"][person_index]
    low = calculate(units, year, election=election)
    high = calculate(units, year, election=election, bump=(i, j, variable, amount))
    others = np.arange(len(election)) != person_index
    # The charge falls on whichever partner has the higher adjusted net
    # income, so the elector's income can move it.
    for run in [low, high]:
        run["tax_less_charge"] = run[TAX] - run["CB_HITC"]
    for variable_name in [
        "marriage_allowance",
        "marriage_allowance_tax_reduction",
        "personal_allowance",
        "tax_less_charge",
    ]:
        np.testing.assert_allclose(
            high[variable_name][others],
            low[variable_name][others],
            atol=TOLERANCE,
            err_msg=f"{variable_name} {case}",
        )
    # s. 55B(6): the elector's allowance falls by the transferable amount.
    none = calculate(units, year, election=np.zeros_like(election))
    for run in [low]:
        np.testing.assert_allclose(
            run["personal_allowance"],
            np.maximum(
                0,
                none["personal_allowance"]
                - election * run["marriage_allowance_transferable_amount"],
            ),
            atol=TOLERANCE,
            err_msg=str(case),
        )


@PROPERTY_SETTINGS
@given(units=couple_populations, year=st.sampled_from(YEARS))
@example(units=REALLOCATING_COUPLE, year=2026)
def test_marriage_allowance_accounting(units, year):
    model = calculate(units, year)
    none = calculate(units, year, election=np.zeros_like(model[ELECTION]))
    spouse = model["is_marriage_allowance_spouse"]
    elects = model[ELECTION]
    # Only spouses elect, at most one per couple.
    assert not np.any(elects & ~spouse), units
    assert np.all(couple_total(model, ELECTION) <= 1), units
    # What one spouse gives up the other receives.
    np.testing.assert_allclose(
        couple_total(model, "marriage_allowance"),
        couple_total(model, "marriage_allowance_relinquished"),
        atol=TOLERANCE,
    )
    transferable = model["marriage_allowance_transferable_amount"]
    received = model["marriage_allowance"]
    assert np.all(np.isclose(received, 0) | np.isclose(received, transferable)), units
    # s. 55B(1), (3) and s. 29(2): the reduction is the appropriate
    # percentage of the amount received, or the tax left to reduce if less,
    # as the model's own limit gives it (marriage_allowance_tax_reduction_limit;
    # the YAML cases check that limit against earlier reductions).
    reduction = model["marriage_allowance_tax_reduction"]
    rate = model["marriage_allowance_appropriate_percentage"]
    np.testing.assert_allclose(
        reduction,
        np.minimum(
            np.maximum(0, rate * received),
            model["marriage_allowance_tax_reduction_limit"],
        ),
        atol=TOLERANCE,
        err_msg=str(units),
    )
    # The gaining partner's tax falls by at most the reduction, and does not
    # rise. It falls by less where the election moves their allowance between
    # incomes (s. 25(2)), raising their Step 5 tax.
    gainer = received > 0
    assert np.all(
        model[TAX][gainer] >= none[TAX][gainer] - reduction[gainer] - TOLERANCE
    ), units
    assert np.all(model[TAX][gainer] <= none[TAX][gainer] + TOLERANCE), units
    # The elector pays at least as much as without the election.
    assert np.all(model[TAX][elects] >= none[TAX][elects] - TOLERANCE), units


@PROPERTY_SETTINGS
@given(case=bumped(finance_costs=False), year=st.sampled_from(YEARS))
@example(
    case=(
        [
            dict(
                DIVIDEND_COUPLE[0],
                adults=[
                    dict(DIVIDEND_COUPLE[0]["adults"][0], dividend_income=20_099.0),
                    DIVIDEND_COUPLE[0]["adults"][1],
                ],
            )
        ],
        (0, 0, "dividend_income", 2.0),
    ),
    year=2026,
)
@example(
    case=(DIVIDEND_TEST_COUPLE, (0, 0, "employment_income", 20.0)),
    year=2026,
)
def test_couples_tax_never_falls_with_more_income(case, year):
    units, bump = case
    low = calculate(units, year)
    high = calculate(units, year, bump=bump)
    check_tax_never_falls(units, year, low, high, (bump, units))


def test_more_income_can_meet_the_dividend_test():
    # DIVIDEND_TEST_COUPLE, worked by hand above. At 46,810 of pay: 34,240 x 20%
    # + 2,660 x 10.75% on dividends above the 500 allowance up to the limit
    # + 240 x 35.75% = 7,219.75. At 46,830 of pay, 500 of dividends are left
    # within the dividend allowance and 300 of savings within the savings
    # allowance: 37,160 x 20% = 7,432, less 252 = 7,180.
    low = calculate(DIVIDEND_TEST_COUPLE, 2026)
    assert low[ELECTION].tolist() == [False, False]
    np.testing.assert_allclose(low[TAX], [7_219.75, 0], atol=TOLERANCE)
    bump = (0, 0, "employment_income", 20.0)
    high = calculate(DIVIDEND_TEST_COUPLE, 2026, bump=bump)
    assert high[ELECTION].tolist() == [False, True]
    np.testing.assert_allclose(high[TAX], [7_180, 0], atol=TOLERANCE)
    # The higher income wins 252, so the check allows that and no more.
    won = won_by_the_dividend_test(DIVIDEND_TEST_COUPLE, 2026, low, high)
    np.testing.assert_allclose(won, [252, 252], atol=TOLERANCE)


def test_no_fall_is_allowed_where_both_incomes_win_the_reduction():
    # REALLOCATING_COUPLE is in the range on both incomes and gains 252 on both:
    # 37,430 x 20% - 252 = 7,234, and a penny more pay adds 0.2p. An error that
    # took 200 off the higher income's tax must not pass.
    low = calculate(REALLOCATING_COUPLE, 2026)
    bump = (0, 0, "employment_income", 0.01)
    high = calculate(REALLOCATING_COUPLE, 2026, bump=bump)
    np.testing.assert_allclose(low[TAX], [7_234, 0], atol=TOLERANCE)
    np.testing.assert_allclose(high[TAX], [7_234, 0], atol=TOLERANCE)
    check_tax_never_falls(REALLOCATING_COUPLE, 2026, low, high, "no fall")
    wrong = dict(high, **{TAX: high[TAX] - np.array([200, 0])})
    with pytest.raises(AssertionError):
        check_tax_never_falls(REALLOCATING_COUPLE, 2026, low, wrong, "a fall")


def test_a_landlord_elects_out_of_the_property_allowance_to_win_the_reduction():
    # DIVIDEND_TEST_LANDLORD, worked by hand above.
    model = calculate(DIVIDEND_TEST_LANDLORD, 2026)
    assert model["uses_property_allowance"].tolist() == [False, False]
    np.testing.assert_allclose(model[TAX], [7_180, 0], atol=TOLERANCE)
    using = calculate(
        DIVIDEND_TEST_LANDLORD, 2026, pins={"uses_property_allowance": [True, False]}
    )
    np.testing.assert_allclose(using[TAX], [7_219.75, 0], atol=TOLERANCE)


@st.composite
def landlord_couples(draw):
    """Married couples with lettings and no finance costs."""

    def adult():
        receipts = draw(st.floats(0, 3_000))
        return dict(
            age=draw(st.integers(18, 66)),
            employment_income=draw(amounts(50_000)),
            savings_interest_income=draw(amounts(5_000)),
            dividend_income=draw(amounts(30_000)),
            property_rental_income=receipts,
            property_income=receipts * draw(st.floats(0, 1)),
            would_claim_marriage_allowance=draw(take_up()),
        )

    return [
        dict(
            adults=[adult(), adult()],
            married=True,
            children=[],
            region=draw(st.sampled_from(REGIONS)),
            married_couples_allowance=0.0,
        )
        for _ in range(draw(st.integers(1, 6)))
    ]


@PROPERTY_SETTINGS
@given(units=landlord_couples(), year=st.sampled_from(YEARS))
@example(units=DIVIDEND_COUPLE, year=2026)
@example(units=DIVIDEND_TEST_LANDLORD, year=2026)
def test_property_allowance_without_finance_costs_never_raises_couples_tax(units, year):
    # Without finance costs the model takes the property allowance wherever
    # it lowers taxable property income, and compares tax only for a spouse
    # whom a higher income can win the Marriage Allowance
    # (uses_property_allowance). That must never cost the couple tax, with
    # the election each route brings.
    model = calculate(units, year)
    pinned = calculate(
        units,
        year,
        pins={"uses_property_allowance": np.zeros(len(model[TAX]), dtype=bool)},
    )
    assert np.all(couple_total(model, TAX) <= couple_total(pinned, TAX) + TOLERANCE), (
        units
    )


def test_electing_can_start_the_winter_fuel_payment_charge():
    # Intended: the election weighs tax before the charge, and does not weigh
    # what it does to benefits (see the module docstring).
    model = calculate(WINTER_FUEL_COUPLE, 2026)
    none = calculate(WINTER_FUEL_COUPLE, 2026, election=np.zeros_like(model[ELECTION]))
    assert model[ELECTION].tolist() == [False, True, False, False]
    np.testing.assert_allclose(couple_total(model, TAX)[0], 6_888.26, atol=TOLERANCE)
    np.testing.assert_allclose(couple_total(none, TAX)[0], 7_002.26, atol=TOLERANCE)
    np.testing.assert_allclose(
        couple_total(model, "income_tax")[0], 7_088.26, atol=TOLERANCE
    )
    np.testing.assert_allclose(
        couple_total(none, "income_tax")[0], 7_002.26, atol=TOLERANCE
    )


# A married couple aged 18 and 100 with no income: the review's
# counterexample when roles were inferred from ages.
COUPLE_18_AND_100 = [
    dict(
        adults=[
            dict(
                age=18,
                **{
                    variable: 0.0 for variable in INCOMES if variable != "state_pension"
                },
            ),
            dict(age=100, **{variable: 0.0 for variable in INCOMES}),
        ],
        married=True,
        children=[],
        region=REGIONS[0],
        married_couples_allowance=0.0,
    )
]


@PROPERTY_SETTINGS
@given(units=couple_populations, year=st.sampled_from(YEARS))
@example(units=COUPLE_18_AND_100, year=2026)
def test_only_married_couples_transfer(units, year):
    model = calculate(units, year)
    outside = ~model["is_marriage_allowance_spouse"]
    for variable in [
        ELECTION,
        "marriage_allowance",
        "marriage_allowance_relinquished",
        "marriage_allowance_tax_reduction",
    ]:
        assert np.all(model[variable][outside] == 0), (variable, units)
    married_pairs = {
        i
        for i, unit in enumerate(units)
        if unit["married"] and len(unit["adults"]) == 2
    }
    spouse_units = set(model["benunit"][model["is_marriage_allowance_spouse"]])
    assert spouse_units == married_pairs, units


# Incomes the rate test and the band variables both see. Dividends (tested as
# if the dividend nil rate were omitted, s. 55B(2)(ba)) and property income
# (banded inside property_income_tax) have no band variables to compare with.
BANDED_INCOMES = {
    "employment_income": 160_000,
    "private_pension_income": 30_000,
    "savings_interest_income": 20_000,
    # Net pay arrangement and relief at source (FA 2004 ss. 188-192).
    "employee_pension_contributions": 20_000,
    "personal_pension_contributions": 10_000,
    "gift_aid": 10_000,
}
ABOVE_BASIC_RATE = [
    "higher_rate_earned_income",
    "add_rate_earned_income",
    "higher_rate_savings_income",
    "add_rate_savings_income",
]
# At the basic rate limit after pension relief, and 1 above it.
PENSION_SAVERS = [
    dict(employment_income=55_270.0, employee_pension_contributions=5_000.0),
    dict(employment_income=55_271.0, employee_pension_contributions=5_000.0),
]


@st.composite
def taxpayers(draw):
    return {variable: draw(amounts(cap)) for variable, cap in BANDED_INCOMES.items()}


@PROPERTY_SETTINGS
@given(
    people=st.lists(taxpayers(), min_size=1, max_size=20), year=st.sampled_from(YEARS)
)
@example(people=PENSION_SAVERS, year=2026)
def test_income_conditions_match_the_tax_bands(people, year):
    # The rate test (s. 55B(2)(b), s. 55C(1)(c)) must use the income the tax
    # bands use (net income less allowances, so pension relief once) and the
    # same Gift Aid-extended limits.
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, incomes in enumerate(people):
        person = {variable: {year: value} for variable, value in incomes.items()}
        situation["people"][f"p{i}"] = {"age": {year: 40}, **person}
        situation["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        situation["households"][f"h{i}"] = {
            "members": [f"p{i}"],
            "region": {year: "LONDON"},
        }
    sim = Simulation(situation=situation)
    above_basic = sum(np.asarray(sim.calculate(v, year)) for v in ABOVE_BASIC_RATE)
    meets = np.asarray(
        sim.calculate("meets_marriage_allowance_income_conditions", year)
    )
    np.testing.assert_array_equal(meets, above_basic <= 0, err_msg=str(people))


def test_2015_transferable_amount_is_fixed_whatever_the_allowance():
    # ITA 2007 s. 55B(4)(a) fixes 2015-16 at 1,060; only later years take 10%
    # of the s. 35(1) allowance. With the 2015 allowance raised to 15,000 the
    # transfer is still 1,060: the transferor's allowance falls to 13,940 and
    # the recipient on 30,000 pays (30,000 - 15,000) x 20% - 212 = 2,788.
    year = 2015
    situation = {
        "people": {
            "recipient": {"age": {year: 40}, "employment_income": {year: 30_000}},
            "transferor": {"age": {year: 38}},
        },
        "benunits": {
            "couple": {
                "members": ["recipient", "transferor"],
                "is_married": {year: True},
            }
        },
        "households": {"home": {"members": ["recipient", "transferor"]}},
    }
    sim = Simulation(
        situation=situation,
        reform={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                "2015-01-01.2015-12-31": 15_000
            }
        },
    )
    np.testing.assert_allclose(
        sim.calculate("marriage_allowance_transferable_amount", year), [1_060, 1_060]
    )
    np.testing.assert_allclose(
        sim.calculate("personal_allowance", year), [15_000, 13_940]
    )
    np.testing.assert_allclose(sim.calculate("income_tax", year), [2_788, 0])
