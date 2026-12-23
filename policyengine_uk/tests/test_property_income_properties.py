"""Property tests for landlords' property income (ITTOIA 2005 Part 3 Chapter 3
and Part 6A Chapter 2).

property_income is profit after actual expenses and before the costs of
dwelling-related loans. Those costs are relieved by a tax reduction at the
property basic rate (ss. 274A-274AA), and the property allowance replaces
actual expenses but cannot be had with the reduction (s. 783BL). These tests
check bounds, the reduction's accounting, that the allowance never stacks on
expenses, that the model's choice between the two is never worse than either
alone, and monotonicity, over many generated cases in one reusable
simulation.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.model_api import GBP, Person, Reform, Variable, add

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2027
ALLOWANCE = 1_000
OTHER_EMPLOYMENT_INCOME = [0, 8_000, 13_000, 30_000, 60_000, 110_000, 200_000]
# Every third person is a Scottish taxpayer.
SCOTTISH = [i % 3 == 2 for i in range(7)]
CASES = 21  # Each case is simulated twice: as drawn, and with more costs.
PEOPLE = 2 * CASES

amount = st.one_of(
    st.floats(min_value=0, max_value=2_500),
    st.floats(min_value=0, max_value=60_000),
    st.sampled_from([0.0, 999.99, 1_000.0, 1_000.01, 12_570.0]),
)
case = st.tuples(
    st.one_of(amount, st.floats(min_value=-3_000, max_value=0)),  # profit
    amount,  # expenses
    st.sampled_from([0.0, 0.0, 300.0, 1_500.0]).flatmap(
        lambda base: st.one_of(st.just(base), amount)
    ),  # finance costs
    st.sampled_from([0.0, 0.0, 0.0, 500.0, 4_000.0]),  # brought forward
    # Receipts: unknown, consistent (profit + expenses), or inconsistently
    # below profit, which the model must treat as unknown.
    st.sampled_from(["unknown", "consistent", "consistent", "below_profit"]),
    st.floats(min_value=0.01, max_value=0.99),  # receipts share if below profit
    st.floats(min_value=0, max_value=20_000),  # extra finance costs
)
cases = st.lists(case, min_size=CASES, max_size=CASES)


def person_index(i):
    return i % CASES % len(OTHER_EMPLOYMENT_INCOME)


@pytest.fixture(scope="module")
def sim():
    people = {
        f"person_{i}": {
            "age": {YEAR: 40},
            "employment_income": {YEAR: OTHER_EMPLOYMENT_INCOME[person_index(i)]},
            "property_income": {YEAR: 0},
            "property_rental_income": {YEAR: 0},
            "property_finance_costs": {YEAR: 0},
            "property_finance_costs_brought_forward": {YEAR: 0},
        }
        for i in range(PEOPLE)
    }
    households = {
        f"household_{i}": {
            "members": [f"person_{i}"],
            "region": {YEAR: "SCOTLAND" if SCOTTISH[person_index(i)] else "LONDON"},
        }
        for i in range(PEOPLE)
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                f"benunit_{i}": {"members": [f"person_{i}"]} for i in range(PEOPLE)
            },
            "households": households,
        }
    )


def set_inputs(sim, drawn, uses_allowance=None):
    profit, expenses, costs, brought_forward, mode, share, extra = map(
        np.array, zip(*drawn)
    )
    profit, expenses, brought_forward, mode, share = (
        np.concatenate([x, x]) for x in (profit, expenses, brought_forward, mode, share)
    )
    costs = np.concatenate([costs, costs + extra])
    receipts = np.select(
        [mode == "consistent", mode == "below_profit"],
        [np.maximum(profit, 0) + expenses, np.maximum(profit, 0) * share],
        0,
    )
    sim.set_input("property_income", YEAR, profit)
    sim.set_input("property_rental_income", YEAR, receipts)
    sim.set_input("property_finance_costs", YEAR, costs)
    sim.set_input("property_finance_costs_brought_forward", YEAR, brought_forward)
    if uses_allowance is None:
        # An automatic draw must not inherit the preceding forced test route.
        sim.delete_arrays("uses_property_allowance", YEAR)
    sim.reset_calculations()
    if uses_allowance is not None:
        sim.set_input("uses_property_allowance", YEAR, np.full(PEOPLE, uses_allowance))


def run(sim, drawn):
    set_inputs(sim, drawn)

    def calc(variable):
        return sim.calculate(variable, YEAR).astype(float)

    # Compare against the stored (float32) inputs, not the float64 draws.
    profit = calc("property_income")
    receipts = calc("property_rental_income")
    return dict(
        profit=profit,
        receipts=receipts,
        known=(receipts > 0) & (receipts >= profit),
        expenses=calc("property_allowable_expenses"),
        costs=calc("property_finance_costs"),
        brought_forward=calc("property_finance_costs_brought_forward"),
        uses=sim.calculate("uses_property_allowance", YEAR),
        deduction=calc("property_allowance_deduction"),
        deduction_if_used=calc("property_allowance_deduction_if_used"),
        taxable=calc("taxable_property_income"),
        relievable=calc("property_finance_costs_relievable"),
        relieved=calc("property_finance_costs_relieved"),
        relief=calc("property_finance_cost_relief"),
        carried_forward=calc("property_finance_costs_carried_forward"),
        pre_charges=calc("income_tax_pre_charges"),
        adjusted_net_income=calc("adjusted_net_income"),
        personal_allowance=calc("personal_allowance"),
        income_tax=calc("income_tax"),
    )


def income_tax_on_route(sim, drawn, uses_allowance):
    set_inputs(sim, drawn, uses_allowance)
    return sim.calculate("income_tax", YEAR).astype(float)


def tolerance(*values):
    """A penny plus float32 rounding on the amounts involved."""
    return 0.01 + 1e-6 * sum(np.abs(v) for v in values)


SETTINGS = settings(
    max_examples=30,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


@SETTINGS
@given(cases)
def test_allowance_is_bounded_and_never_stacks_on_expenses(sim, drawn):
    r = run(sim, drawn)
    assert (r["deduction"] >= 0).all()
    assert (r["deduction"] <= ALLOWANCE + tolerance(ALLOWANCE)).all()
    assert (r["deduction"] <= np.maximum(r["profit"], 0) + tolerance(r["profit"])).all()
    # Deducted from receipts: never more than the larger of actual expenses
    # and the allowance.
    known = r["known"] & (r["receipts"] > ALLOWANCE)
    deducted = r["receipts"] - r["taxable"]
    limit = np.maximum(r["expenses"], ALLOWANCE) + tolerance(r["receipts"])
    assert (deducted[known] <= limit[known]).all()
    # Receipts within the allowance are relieved in full unless the person
    # elects out of it.
    full = r["known"] & (r["receipts"] <= ALLOWANCE) & r["uses"]
    assert (r["taxable"][full] <= tolerance(r["receipts"])[full]).all()


@SETTINGS
@given(cases)
def test_taxable_profit_matches_statutory_reference(sim, drawn):
    r = run(sim, drawn)
    profit = np.maximum(r["profit"], 0)
    allowance_route = np.where(
        r["known"],
        np.where(
            r["receipts"] <= ALLOWANCE,
            0,
            np.minimum(profit, r["receipts"] - ALLOWANCE),
        ),
        np.where(r["profit"] <= ALLOWANCE, 0, profit),
    )
    expected = np.where(r["uses"], allowance_route, profit)
    assert (
        np.abs(r["taxable"] - expected) <= tolerance(r["receipts"], r["profit"])
    ).all()


# Finance costs relieved in full below the tax due: the reduction is the
# whole property basic rate on them (24% from 2027-28 after Budget 2026).
UNCAPPED_RELIEF = (1_471.59, 57_327.72, 0.0, 500.0, "below_profit", 0.45, 121.28)


@SETTINGS
@example([UNCAPPED_RELIEF] * CASES)
@given(cases)
def test_relief_accounting(sim, drawn):
    r = run(sim, drawn)
    expenses_route = ~r["uses"]
    # Relievable: this year's disallowed costs plus the amount brought forward.
    assert (
        np.abs(r["relievable"] - (r["costs"] + r["brought_forward"]))
        <= tolerance(r["costs"], r["brought_forward"])
    ).all()
    # Relieved: the lowest of the relievable amount, the property profits and
    # adjusted total income, on the expenses route only. The generated people
    # have no savings, dividends, Step 2 reliefs or blind person's allowance,
    # so adjusted total income is net income less the personal allowance.
    adjusted_total_income = np.maximum(
        0, r["adjusted_net_income"] - r["personal_allowance"]
    )
    expected_relieved = np.where(
        expenses_route,
        np.maximum(
            0,
            np.minimum(
                r["relievable"],
                np.minimum(r["taxable"], adjusted_total_income),
            ),
        ),
        0,
    )
    assert (
        np.abs(r["relieved"] - expected_relieved)
        <= tolerance(r["relievable"], r["taxable"], adjusted_total_income)
    ).all()
    # The reduction is at most the property basic rate on the costs, and at
    # most the Step 5 tax.
    rate = sim.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.property.basic(
        f"{YEAR}-04-30"
    )
    assert (r["relief"] >= 0).all()
    assert (r["relief"] <= rate * r["relievable"] + tolerance(r["relievable"])).all()
    assert (r["relief"] <= r["pre_charges"] + tolerance(r["pre_charges"])).all()
    # What is not relieved is carried forward; on the allowance route this
    # year's costs are replaced by the allowance and only the amount brought
    # forward is carried on.
    expected_carried = np.where(
        expenses_route, r["relievable"] - r["relieved"], r["brought_forward"]
    )
    assert (
        np.abs(r["carried_forward"] - expected_carried)
        <= tolerance(r["relievable"], r["relieved"])
    ).all()


@SETTINGS
@given(cases)
def test_choice_is_never_worse_than_either_route(sim, drawn):
    r = run(sim, drawn)
    with_allowance = income_tax_on_route(sim, drawn, True)
    with_expenses = income_tax_on_route(sim, drawn, False)
    margin = tolerance(r["income_tax"], with_allowance, with_expenses)
    assert (r["income_tax"] <= with_expenses + margin).all()
    # The allowance route exists where the allowance deducts something.
    available = r["deduction_if_used"] > 0
    assert (r["income_tax"][available] <= (with_allowance + margin)[available]).all()


@SETTINGS
@given(cases)
def test_income_tax_is_non_increasing_in_finance_costs(sim, drawn):
    r = run(sim, drawn)
    base, more = r["income_tax"][:CASES], r["income_tax"][CASES:]
    assert (more <= base + tolerance(base)).all()


# Couples: a partner's route can move a person's tax through the Marriage
# Allowance, so each person must choose with the other's route held fixed.
COUPLES = 12
COUPLE_EMPLOYMENT_INCOME = [0, 9_000, 11_000, 20_000, 30_000, 45_000, 60_000]
couple_member = st.tuples(
    st.sampled_from(COUPLE_EMPLOYMENT_INCOME),
    st.one_of(amount, st.floats(min_value=-1_000, max_value=0)),  # profit
    amount,  # expenses
    st.sampled_from([0.0, 300.0, 850.0, 1_500.0, 6_000.0]),  # finance costs
    st.sampled_from(["unknown", "consistent", "consistent"]),
)
# A close call: the allowance's value over actual expenses (1,000 - expenses)
# within 150 of the finance costs it would give up.
close_call = st.tuples(
    st.sampled_from([20_000, 30_000, 45_000]),
    st.floats(min_value=1_500, max_value=20_000),  # profit
    st.floats(min_value=0, max_value=950),  # expenses
    st.floats(min_value=-150, max_value=150),  # finance costs less the gap
).map(lambda m: (m[0], m[1], m[2], max(1_000 - m[2] + m[3], 1.0), "consistent"))
# A partner within the personal allowance with receipts within the property
# allowance and finance costs, whose route moves their unused allowance.
transferor = st.tuples(
    st.floats(min_value=8_000, max_value=12_500),  # employment income
    st.floats(min_value=50, max_value=1_000),  # profit = receipts
    st.floats(min_value=50, max_value=3_000),  # finance costs
).map(lambda m: (m[0], m[1], 0.0, m[2], "consistent"))
couples = st.lists(
    st.one_of(
        st.tuples(couple_member, couple_member),
        st.tuples(close_call, transferor),
    ),
    min_size=COUPLES,
    max_size=COUPLES,
)


@pytest.fixture(scope="module")
def couple_sim():
    people, benunits, households = {}, {}, {}
    for c in range(COUPLES):
        members = []
        for k in range(2):
            name = f"person_{c}_{k}"
            members.append(name)
            people[name] = {
                "age": {YEAR: 40},
                "employment_income": {YEAR: 0},
                "property_income": {YEAR: 0},
                "property_rental_income": {YEAR: 0},
                "property_finance_costs": {YEAR: 0},
            }
        benunits[f"benunit_{c}"] = {"members": members, "is_married": {YEAR: True}}
        households[f"household_{c}"] = {"members": members}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def set_couple_inputs(sim, drawn, uses_allowance=None):
    members = [member for couple in drawn for member in couple]
    employment, profit, expenses, costs, mode = map(np.array, zip(*members))
    receipts = np.where(mode == "consistent", np.maximum(profit, 0) + expenses, 0)
    # The simulation moves employment_income to employment_income_before_lsr
    # when it is built, so that is the input to set.
    sim.set_input("employment_income_before_lsr", YEAR, employment.astype(float))
    sim.set_input("property_income", YEAR, profit)
    sim.set_input("property_rental_income", YEAR, receipts)
    sim.set_input("property_finance_costs", YEAR, costs)
    if uses_allowance is None:
        sim.delete_arrays("uses_property_allowance", YEAR)
    sim.reset_calculations()
    if uses_allowance is not None:
        sim.set_input("uses_property_allowance", YEAR, uses_allowance)


@SETTINGS
@given(couples)
def test_no_one_lowers_their_benunit_tax_by_switching_route_alone(couple_sim, drawn):
    set_couple_inputs(couple_sim, drawn)
    routes = couple_sim.calculate("uses_property_allowance", YEAR)
    income_tax = couple_sim.calculate("income_tax", YEAR).astype(float)
    # Everyone the allowance would help. Those with finance costs to relieve
    # choose by comparing tax; the rest take the allowance without comparing,
    # which lowers their own taxable property income and so their tax: these
    # couples are 40, so no winter fuel payment charge can reverse that.
    choosing = couple_sim.calculate("property_allowance_deduction_if_used", YEAR) > 0
    position = np.arange(2 * COUPLES) % 2
    for k in range(2):
        switching = choosing & (position == k)
        if not switching.any():
            continue
        set_couple_inputs(couple_sim, drawn, routes ^ switching)
        switched_tax = couple_sim.calculate("income_tax", YEAR).astype(float)
        # The production choice minimises benefit-unit tax: a person's
        # route can move the spouse's Marriage Allowance reduction.
        benunit_tax = income_tax.reshape(COUPLES, 2).sum(axis=1)
        switched_benunit_tax = switched_tax.reshape(COUPLES, 2).sum(axis=1)
        affected = switching.reshape(COUPLES, 2).any(axis=1)
        margin = tolerance(benunit_tax, switched_benunit_tax)
        assert (
            switched_benunit_tax[affected] >= (benunit_tax - margin)[affected]
        ).all()


def test_couple_property_choice_can_raise_own_tax_to_lower_joint_tax():
    # The exact first failing CI couple: the second spouse's own-tax-only
    # switch is cheaper for that spouse, but loses the partner's Marriage
    # Allowance reduction. The model explicitly chooses combined tax.
    members = [
        dict(
            employment_income=20_000.0,
            property_income=9619.550558962575,
            property_rental_income=9619.550558962575 + 3.453341175027317,
            property_finance_costs=996.5466588249727,
        ),
        dict(
            employment_income=12424.10181963531,
            property_income=248.0230841751589,
            property_rental_income=248.0230841751589,
            property_finance_costs=51.0,
        ),
    ]
    people = {
        f"person_{i}": {
            "age": {YEAR: 40},
            "is_claimant_or_partner": {YEAR: True},
            **{name: {YEAR: value} for name, value in values.items()},
        }
        for i, values in enumerate(members)
    }
    situation = {
        "people": people,
        "benunits": {"couple": {"members": list(people), "is_married": {YEAR: True}}},
        "households": {"household": {"members": list(people)}},
    }
    simulation = Simulation(situation=situation)
    routes = simulation.calculate("uses_property_allowance", YEAR).copy()
    baseline = simulation.calculate("income_tax", YEAR).astype(float)
    assert routes[1]
    alternative = Simulation(situation=situation)
    alternative.set_input(
        "uses_property_allowance", YEAR, routes ^ np.array([False, True])
    )
    switched = alternative.calculate("income_tax", YEAR).astype(float)
    assert switched[1] < baseline[1] - 1
    assert switched.sum() > baseline.sum() + 1


# Pensioner households, while the winter fuel payment charge has effect: a
# route can move Pension Credit, and with it the exemption from the charge
# (ITEPA 2003 s.681I(4)), even without finance costs at stake; and a couple's
# Pension Credit decides whether the partner is entitled to a payment, which
# moves the shared payment, and so the charge, of anyone else in the
# household. Each landlord with finance costs to relieve must still choose
# the route that gives their benefit unit the lower income tax including the
# charge, with every other route held fixed. Landlords without finance costs take the
# allowance without comparing (uses_property_allowance); review r7's lone
# pensioner below shows that can cost more, an intended limit pinned by its
# own test.
PENSIONER_YEAR = 2025
PENSIONER_HOUSEHOLDS = 6
PENSIONER_REGIONS = ["LONDON", "LONDON", "SCOTLAND", "WALES", "LONDON", "SCOTLAND"]
CHILDREN = 5
# A "partner" aged 10 is a sixth child, and a lodger aged 40 is not entitled
# to a payment, so the households also cover a lone pensioner.
pensioner_landlord = st.tuples(
    st.one_of(
        st.floats(min_value=0, max_value=60_000),
        st.sampled_from([11_500.0, 32_000.0, 34_500.0, 35_207.0, 42_772.55]),
    ),  # private pension
    st.sampled_from([0.0, 0.0, 30_000.0]),  # dividends
    st.one_of(amount, st.sampled_from([3_300.0])),  # profit
    st.floats(min_value=0, max_value=950),  # expenses
    st.sampled_from([0.0, 0.0, 675.0, 1_200.0, 1_500.0]),  # finance costs
    st.sampled_from([0.0, 0.0, 27_000.0, 31_562.0, 37_047.55]),  # wages
)
pensioner_household = st.tuples(
    st.sampled_from([66, 70, 80, 85]),  # claimant's age
    st.sampled_from([10, 66, 70, 85]),  # partner's age
    st.sampled_from([40, 66, 70, 85]),  # lodger's age
    pensioner_landlord,  # claimant
    pensioner_landlord,  # partner
    pensioner_landlord,  # lodger
    st.booleans(),  # the lodger claims Pension Credit
)
pensioner_households = st.lists(
    pensioner_household,
    min_size=PENSIONER_HOUSEHOLDS,
    max_size=PENSIONER_HOUSEHOLDS,
)
NO_INCOME = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
# A pensioner with wages and six children and no finance costs. Pension
# Credit counts no property profits (SPC Sch IV para 18), but without the
# wages the pension and profits fall within the personal allowance, so the
# wages cause all the tax and Pension Credit deducts it. The allowance lowers
# that tax by £160, which ends Pension Credit of £80 and so the exemption
# from the £200 charge.
LONE_PENSIONER = (
    70,
    10,
    40,
    (9_070.0, 0.0, 3_300.0, 200.0, 0.0, 31_562.0),
    NO_INCOME,
    NO_INCOME,
    False,
)
# A couple's Pension Credit (savings credit), through the claimant's
# election and the tax the claimant's wages cause on the profits, takes the
# partner out of entitlement and raises the lodger's shared payment and
# charge from £150 to £200; the lodger's own election must hold that fixed.
SHARED_PAYMENT = (
    70,
    85,
    85,
    (9_000.0, 0.0, 3_300.0, 200.0, 1_200.0, 37_047.55),
    NO_INCOME,
    (40_000.0, 0.0, 3_300.0, 200.0, 675.0, 0.0),
    False,
)
PENSIONER_SETTINGS = settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
ROLES = ["claimant", "partner", "lodger"]


@pytest.fixture(scope="module")
def pensioner_sim():
    def person(age):
        return {
            "age": {PENSIONER_YEAR: age},
            "private_pension_income": {PENSIONER_YEAR: 0},
            "dividend_income": {PENSIONER_YEAR: 0},
            "property_income": {PENSIONER_YEAR: 0},
            "property_rental_income": {PENSIONER_YEAR: 0},
            "property_finance_costs": {PENSIONER_YEAR: 0},
            "employment_income": {PENSIONER_YEAR: 0},
        }

    people, benunits, households = {}, {}, {}
    for h in range(PENSIONER_HOUSEHOLDS):
        names = [f"{role}_{h}" for role in ROLES]
        children = [f"child_{h}_{c}" for c in range(CHILDREN)]
        for name in names:
            people[name] = person(70)
        for name in children:
            people[name] = person(10)
        people[names[0]]["is_benunit_head"] = {PENSIONER_YEAR: True}
        people[names[1]]["is_benunit_head"] = {PENSIONER_YEAR: False}
        benunits[f"couple_{h}"] = {
            "members": names[:2] + children,
            "would_claim_pc": {PENSIONER_YEAR: True},
            "would_claim_uc": {PENSIONER_YEAR: False},
        }
        benunits[f"lodger_{h}"] = {
            "members": names[2:],
            "would_claim_pc": {PENSIONER_YEAR: True},
            "would_claim_uc": {PENSIONER_YEAR: False},
        }
        households[f"household_{h}"] = {
            "members": names + children,
            "region": {PENSIONER_YEAR: PENSIONER_REGIONS[h]},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def benunit_totals(sim, values):
    """Each person's benefit unit total of a person-level array."""
    totals = sim.map_result(values, "person", "benunit")
    return np.asarray(sim.map_result(totals, "benunit", "person"), dtype=float)


def set_pensioner_inputs(sim, drawn, uses_allowance=None):
    ages, incomes, claims_pc = [], [], []
    for claimant_age, partner_age, lodger_age, *landlords, claims in drawn:
        household_ages = [claimant_age, partner_age, lodger_age]
        ages += household_ages + [10] * CHILDREN
        incomes += [
            landlord if age >= 18 else NO_INCOME
            for age, landlord in zip(household_ages, landlords)
        ] + [NO_INCOME] * CHILDREN
        claims_pc += [True, claims]
    pension, dividends, profit, expenses, costs, wages = map(np.array, zip(*incomes))
    sim.set_input("age", PENSIONER_YEAR, np.array(ages, dtype=float))
    sim.set_input("private_pension_income", PENSIONER_YEAR, pension)
    sim.set_input("dividend_income", PENSIONER_YEAR, dividends)
    sim.set_input("property_income", PENSIONER_YEAR, profit)
    sim.set_input("property_rental_income", PENSIONER_YEAR, profit + expenses)
    sim.set_input("property_finance_costs", PENSIONER_YEAR, costs)
    sim.set_input("employment_income", PENSIONER_YEAR, wages)
    sim.set_input("would_claim_pc", PENSIONER_YEAR, np.array(claims_pc))
    if uses_allowance is None:
        sim.delete_arrays("uses_property_allowance", PENSIONER_YEAR)
    sim.reset_calculations()
    if uses_allowance is not None:
        sim.set_input("uses_property_allowance", PENSIONER_YEAR, uses_allowance)


@PENSIONER_SETTINGS
@example([LONE_PENSIONER, SHARED_PAYMENT] * (PENSIONER_HOUSEHOLDS // 2))
@given(pensioner_households)
def test_no_pensioner_lowers_their_tax_and_charge_by_switching_alone(
    pensioner_sim, drawn
):
    sim = pensioner_sim
    set_pensioner_inputs(sim, drawn)
    routes = sim.calculate("uses_property_allowance", PENSIONER_YEAR)
    income_tax = sim.calculate("income_tax", PENSIONER_YEAR).astype(float)
    profit = sim.calculate("property_income", PENSIONER_YEAR) - sim.calculate(
        "deductible_property_finance_costs", PENSIONER_YEAR
    )
    choosing = (
        (sim.calculate("property_allowance_deduction_if_used", PENSIONER_YEAR) > 0)
        & (sim.calculate("property_finance_costs_relievable", PENSIONER_YEAR) > 0)
        & (profit > 0)
    )
    position = np.arange(len(routes)) % (len(ROLES) + CHILDREN)
    for k in range(len(ROLES)):
        # One landlord per household switches; households do not interact.
        switching = choosing & (position == k)
        if not switching.any():
            continue
        set_pensioner_inputs(sim, drawn, routes ^ switching)
        switched_tax = sim.calculate("income_tax", PENSIONER_YEAR).astype(float)
        # The choice weighs the benefit unit's tax (the claimant's and the
        # partner's together; the lodger is a benefit unit alone).
        benunit_tax = benunit_totals(sim, income_tax)
        switched_benunit_tax = benunit_totals(sim, switched_tax)
        margin = tolerance(benunit_tax, switched_benunit_tax)
        assert (
            switched_benunit_tax[switching] >= (benunit_tax - margin)[switching]
        ).all(), (
            ROLES[k],
            np.flatnonzero(switching),
            benunit_tax[switching],
            switched_benunit_tax[switching],
        )


def test_a_landlord_without_finance_costs_takes_the_allowance_even_where_it_costs_more(
    pensioner_sim,
):
    """Intended violation: a lone pensioner with wages (no finance costs).

    Without the wages, the pension and profits fall within the personal
    allowance, so Pension Credit deducts the whole tax as the wages'. The
    allowance lowers that tax by £160 but ends £80 of Pension Credit and with
    it the exemption from the £200 charge, so expenses would give the lower
    income tax (£6,272.40 against £6,312.40). The model does not compare
    routes for landlords without finance costs, so it takes the allowance.
    """
    sim = pensioner_sim
    drawn = [LONE_PENSIONER] * PENSIONER_HOUSEHOLDS
    set_pensioner_inputs(sim, drawn)
    members = len(ROLES) + CHILDREN
    claimants = np.arange(sim.calculate("age", PENSIONER_YEAR).size) % members == 0
    # The figures are England's and Wales's rates; Scotland's differ.
    english_or_welsh = np.repeat(
        [region != "SCOTLAND" for region in PENSIONER_REGIONS], members
    )
    pinned = claimants & english_or_welsh
    routes = sim.calculate("uses_property_allowance", PENSIONER_YEAR)
    income_tax = sim.calculate("income_tax", PENSIONER_YEAR).astype(float)
    assert routes[claimants].all()
    assert income_tax[pinned] == pytest.approx(6_312.40, abs=0.01)
    set_pensioner_inputs(sim, drawn, routes & ~claimants)
    with_expenses = sim.calculate("income_tax", PENSIONER_YEAR).astype(float)
    assert with_expenses[pinned] == pytest.approx(6_272.40, abs=0.01)


# Reviews r1 and r2 of #2695. winter_fuel_payment_charge_ceiling bounds the
# charge as the model works it out, and the election settles choices on tax
# before the charge only where that ceiling cannot reverse them. Where an
# input or a structural reform replaces income tax, the ceiling, the charge,
# the payments it recovers or entitlement to them, or neutralises income tax
# or the ceiling, every choice is still compared on income tax including the
# charge. Each landlord below has £3,300 of receipts and £200 of expenses in
# England, so total income £800 lower with the allowance, and lower tax
# before the charge with expenses; the charge on the expenses route makes the
# allowance cheaper.
CHARGE_YEAR = 2026


class winter_fuel_payment_charge(Variable):
    """A reform's charge: half the payment, over £30,000 of total income."""

    value_type = float
    entity = Person
    label = "Winter fuel payment charge, tapered"
    definition_period = "year"
    unit = GBP

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc.income_tax.charges.winter_fuel_payment
        payment = add(
            person,
            period,
            ["winter_fuel_payment", "pension_age_winter_heating_payment"],
        )
        on_relevant_benefit = add(person, period, p.relevant_benefits) > 0
        over_threshold = person("total_income", period) > 30_000
        return p.in_effect * 0.5 * payment * over_threshold * ~on_relevant_benefit


class tapered_charge(Reform):
    def apply(self):
        self.update_variable(winter_fuel_payment_charge)


class neutralised_ceiling(Reform):
    def apply(self):
        self.neutralize_variable("winter_fuel_payment_charge_ceiling")


class neutralised_income_tax(Reform):
    def apply(self):
        self.neutralize_variable("income_tax")


def landlord(age, **values):
    person = dict(
        age=age,
        property_rental_income=3_300,
        property_income=3_100,
        property_finance_costs=1_200,
    )
    person.update(values)
    return {
        "people": {
            "landlord": {name: {CHARGE_YEAR: value} for name, value in person.items()}
        },
        "households": {
            "home": {"members": ["landlord"], "region": {CHARGE_YEAR: "NORTH_WEST"}}
        },
    }


def taxes_on_route(situation, reform, uses_allowance):
    situation["people"]["landlord"]["uses_property_allowance"] = {
        CHARGE_YEAR: uses_allowance
    }
    sim = Simulation(situation=situation, reform=reform)
    return [
        float(sim.calculate(variable, CHARGE_YEAR)[0])
        for variable in ("income_tax", "income_tax_before_winter_fuel_payment_charge")
    ]


CHARGE_BEYOND_THE_CEILING = {
    # Review r1's case: a payment given to someone under pensionable age.
    "payment_given_under_pensionable_age": (
        60,
        dict(employment_income=32_000, winter_fuel_payment=200),
        None,
    ),
    "entitlement_given_under_pensionable_age": (
        60,
        dict(employment_income=32_000, winter_fuel_payment_eligible=True),
        None,
    ),
    # Tax before the charge is £400 lower with expenses, beyond the £300
    # higher Winter Fuel Payment, but the £500 payment given exceeds it.
    "payment_given_above_the_largest_amount": (
        70,
        dict(
            private_pension_income=32_000,
            property_finance_costs=2_800,
            winter_fuel_payment=500,
        ),
        None,
    ),
    "charge_tapered_by_a_reform": (
        70,
        dict(private_pension_income=27_000),
        tapered_charge,
    ),
    # Total income £35,100 with expenses and £34,300 with the allowance, so
    # the £200 charge falls only on the expenses route.
    "ceiling_given_as_nothing": (
        70,
        dict(private_pension_income=32_000, winter_fuel_payment_charge_ceiling=0),
        None,
    ),
    "ceiling_neutralised_by_a_reform": (
        70,
        dict(private_pension_income=32_000),
        neutralised_ceiling,
    ),
}


@pytest.mark.parametrize(
    "age, values, reform",
    CHARGE_BEYOND_THE_CEILING.values(),
    ids=CHARGE_BEYOND_THE_CEILING,
)
def test_a_charge_beyond_the_ceiling_is_still_compared(age, values, reform):
    chosen = Simulation(situation=landlord(age, **values), reform=reform)
    route = bool(chosen.calculate("uses_property_allowance", CHARGE_YEAR)[0])
    tax, before_charge = taxes_on_route(landlord(age, **values), reform, route)
    other_tax, other_before_charge = taxes_on_route(
        landlord(age, **values), reform, not route
    )
    assert tax < other_tax
    # Tax before the charge alone would choose the other route.
    assert before_charge > other_before_charge


INCOME_TAX_THE_SAME_ON_BOTH_ROUTES = {
    "income_tax_given_as_an_input": (dict(income_tax=6_000), None),
    # Review r2: a neutralised variable keeps the parts it adds.
    "income_tax_neutralised_by_a_reform": (dict(), neutralised_income_tax),
}


@pytest.mark.parametrize(
    "values, reform",
    INCOME_TAX_THE_SAME_ON_BOTH_ROUTES.values(),
    ids=INCOME_TAX_THE_SAME_ON_BOTH_ROUTES,
)
def test_income_tax_the_same_on_both_routes_leaves_the_default(values, reform):
    """Income tax is the same on both routes, so the choice is a tie and the
    default, expenses for receipts above the allowance, stands, although tax
    before the charge is lower with the allowance."""
    values = dict(employment_income=40_000, property_finance_costs=100, **values)
    sim = Simulation(situation=landlord(50, **values), reform=reform)
    assert not sim.calculate("uses_property_allowance", CHARGE_YEAR)[0]
    _, before_charge_using = taxes_on_route(landlord(50, **values), reform, True)
    _, before_charge_not_using = taxes_on_route(landlord(50, **values), reform, False)
    assert before_charge_using < before_charge_not_using
