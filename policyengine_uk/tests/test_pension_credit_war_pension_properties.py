"""War pensions and AFCS payments in Pension Credit income.

State Pension Credit Act 2002 s.15(1)(g) counts "a war disablement pension or
war widow's or widower's pension", and the State Pension Credit Regulations
2002 reg 15(5)(aa) count "a guaranteed income payment" of the Armed Forces
Compensation Scheme. Reg 17(7) applies Sch IV, whose para 1 disregards "£10 of
any of the following". `pension_credit_war_pension_income` counts the
claimant's and partner's `afcs` and `war_widows_pension`, each payment less
£10 a week, and Pension Credit income includes it.

Invariants, for single people and couples over State Pension age renting from
the council in 2026, with any mix of AFCS payments and war widow's pensions,
and with a carer receiving Carer's Allowance or Carer Support Payment in some
families (the sources #1952 added):

1. Differential with Housing Benefit. Where neither Guarantee Credit nor
   Savings Credit is due (with a savings-credit-only award Housing Benefit
   uses the Pension Credit assessment plus the savings credit, HB (SPC) Regs
   2006 reg 27) and neither income floor binds, Housing Benefit applicable income plus its
   income disregard equals Pension Credit income less the counted war pension
   income. The difference is intended: the Housing Benefit (Persons who have
   attained the qualifying age for state pension credit) Regulations 2006 reg
   29(1) count these payments and Sch 5 para 1 disregards £10 of them, but the
   Social Security Administration Act 1992 s.134(8) lets an authority modify
   its scheme to disregard "the whole or part" of a prescribed war
   disablement or war widow's pension, and `housing_benefit_applicable_income`
   counts neither `afcs` nor `war_widows_pension` (on the savings-credit-only
   route it removes the war pension income the Pension Credit assessment
   counts; see invariant 5). That is an assumption that
   the authority runs such a local scheme with a full disregard; it is not a
   statement about any particular authority. The draws have no earnings, no
   pension contributions and capital of at most £10,000, so neither tariff
   income nor the earnings rules apply.
2. Bounds and closed form. The counted amount is between 0 and the gross
   payments of the claimant and partner, and equals the sum over the
   claimant's and partner's payments of max(0, payment - £520 a year).
3. Monotone. Guarantee Credit does not rise as one person's AFCS payment
   rises, and does not change while that payment is at or below £10 a week,
   whatever war widow's pension the person also receives.
4. Metamorphic. Each payment has its own £10 a week disregard. Reassigning
   payments across sources and partners preserves Pension Credit income and
   Guarantee Credit when payable Carer Support Payment is the same.
5. Housing Benefit and Council Tax Reduction disregard war pensions in full on
   every route. Comparing each family with and without its payments, where
   neither run pays Guarantee Credit, both runs take the same route
   (savings-credit-only or general), payable Carer Support Payment is the same
   and neither income floor binds, Housing
   Benefit applicable income and Council Tax Reduction applicable income
   change by exactly the change in Pension Credit paid: on the
   savings-credit-only route they add the savings credit payable (HB (SPC)
   Regs 2006 reg 27), which the payments reduce, and nothing else.
"""

import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

YEAR = 2026
WEEKS = 52
# Sch IV para 1: £10 a week of each payment.
DISREGARD = 10 * WEEKS
PENSIONS = np.arange(0, 20_001, 1_000)
# Weekly AFCS payments for invariant 3, through the disregard and beyond.
AFCS_GRID = np.arange(0, 60.01, 2.5)
PROPERTY_SETTINGS = settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
REGIONS = {
    "ENGLAND": "NORTH_WEST",
    "WALES": "WALES",
    "SCOTLAND": "SCOTLAND",
}


def money(high):
    return st.floats(0, high, allow_nan=False, allow_infinity=False)


def weekly_payment():
    """Annual amount of a weekly payment, often at or near £10 a week."""
    weekly = st.one_of(
        st.just(0.0),
        st.sampled_from([5.0, 9.99, 10.0, 10.01, 25.0, 80.0]),
        money(150),
    )
    return weekly.map(lambda w: w * WEEKS)


@st.composite
def adult(draw, min_age=67):
    return dict(
        age=draw(st.integers(min_age, 95)),
        state_pension=draw(money(15_000)),
        afcs=draw(weekly_payment()),
        war_widows_pension=draw(weekly_payment()),
    )


@st.composite
def family(draw, min_age=67):
    adults = [draw(adult(min_age)) for _ in range(draw(st.integers(1, 2)))]
    return dict(
        adults=adults,
        # A carer in some families, by caring hours or a reported award.
        carer=draw(st.one_of(st.none(), st.integers(0, len(adults) - 1))),
        by_hours=draw(st.booleans()),
        country=draw(st.sampled_from(tuple(REGIONS))),
        rent=draw(money(12_000)),
        council_tax=draw(money(3_000)),
        savings=draw(st.one_of(st.just(0.0), money(10_000))),
        private_pension=draw(money(15_000)),
        # Invariant 4 reassigns the payments in this order.
        order=draw(st.permutations(range(2 * len(adults)))),
    )


def person_inputs(fam, j, a, private_pension, afcs, war_widows_pension):
    person = {
        "age": {YEAR: a["age"]},
        # The drawn adults are the claimant and partner, however far apart
        # their ages; the age presumption alone would read a partner 20 or
        # more years younger as the claimant's child.
        "is_claimant_or_partner": {YEAR: True},
        "state_pension": {YEAR: a["state_pension"]},
        # All private pension goes to the first adult.
        "private_pension_income": {YEAR: float(private_pension) * (j == 0)},
        "afcs": {YEAR: float(afcs)},
        "war_widows_pension": {YEAR: float(war_widows_pension)},
    }
    if fam["carer"] == j:
        if fam["by_hours"]:
            person["care_hours"] = {YEAR: 35}
        else:
            person["carers_allowance_reported"] = {YEAR: 1}
    return person


def household(fam, names):
    return {
        "members": names,
        "country": {YEAR: fam["country"]},
        "region": {YEAR: REGIONS[fam["country"]]},
        "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
        "rent": {YEAR: fam["rent"]},
        "council_tax": {YEAR: fam["council_tax"]},
        "savings": {YEAR: fam["savings"]},
    }


def simulate(rows):
    """One Simulation with one benefit unit per row.

    Each row is (family, private pension, [(afcs, war widow's pension) per
    adult]). Returns a function giving a benefit-unit array per variable.
    """
    people, benunits, households = {}, {}, {}
    for r, (fam, private_pension, payments) in enumerate(rows):
        names = []
        for j, (a, (afcs, wwp)) in enumerate(zip(fam["adults"], payments)):
            name = f"p{r}_{j}"
            people[name] = person_inputs(fam, j, a, private_pension, afcs, wwp)
            names.append(name)
        benunits[f"b{r}"] = {"members": names}
        households[f"h{r}"] = household(fam, names)
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": households,
        }
    )

    def get(variable):
        return np.asarray(simulation.calculate(variable, YEAR, map_to="benunit"))

    return get


def drawn_payments(fam):
    return [(a["afcs"], a["war_widows_pension"]) for a in fam["adults"]]


def reassigned_payments(fam):
    """The family's payments, reassigned among sources and adults by `order`."""
    amounts = [amount for pair in drawn_payments(fam) for amount in pair]
    moved = [amounts[k] for k in fam["order"]]
    return [(moved[2 * j], moved[2 * j + 1]) for j in range(len(fam["adults"]))]


def pension_grid(families, payments=drawn_payments):
    """Each family once per private pension on the PENSIONS grid."""
    rows = [(fam, pension, payments(fam)) for fam in families for pension in PENSIONS]
    get = simulate(rows)
    shape = (len(families), len(PENSIONS))
    return lambda variable: get(variable).reshape(shape)


@PROPERTY_SETTINGS
@given(st.lists(family(), min_size=1, max_size=4))
def test_pension_credit_and_housing_benefit_differ_only_by_war_pensions(
    families,
):
    get = pension_grid(families)
    gc = get("guarantee_credit")
    sc = get("savings_credit")
    hb_income = get("housing_benefit_applicable_income")
    hb_eligible = get("housing_benefit_eligible").astype(bool)
    pc_income = get("pension_credit_income")
    war = get("pension_credit_war_pension_income")
    before_disregard = hb_income + get("housing_benefit_applicable_income_disregard")
    for i, fam in enumerate(families):
        # Where neither credit is due: with a savings-credit-only award,
        # Housing Benefit takes the Secretary of State's assessment plus the
        # savings credit (HB (SPC) Regs 2006 reg 27), by design.
        compared = (gc[i] <= 0) & (sc[i] <= 0) & hb_eligible[i] & (hb_income[i] > 0)
        compared &= pc_income[i] > 0
        assert np.allclose(
            before_disregard[i][compared],
            (pc_income[i] - war[i])[compared],
            atol=0.01,
        ), (fam, before_disregard[i][compared], pc_income[i][compared])


@PROPERTY_SETTINGS
@given(st.lists(family(), min_size=1, max_size=4))
def test_counted_war_pension_income_bounds_and_closed_form(families):
    get = pension_grid(families)
    war = get("pension_credit_war_pension_income")
    gross = get("afcs") + get("war_widows_pension")
    for i, fam in enumerate(families):
        expected = sum(
            max(0.0, payment - DISREGARD)
            for pair in drawn_payments(fam)
            for payment in pair
        )
        assert np.all(war[i] >= 0), fam
        assert np.all(war[i] <= gross[i] + 0.01), fam
        assert np.allclose(war[i], expected, atol=0.01), (fam, war[i], expected)


@PROPERTY_SETTINGS
@given(st.lists(family(), min_size=1, max_size=4))
def test_guarantee_credit_does_not_rise_with_an_afcs_payment(families):
    # The first adult's AFCS payment runs over the grid; their war widow's
    # pension and the partner's payments stay as drawn.
    # No private pension, so that Guarantee Credit is usually paid and the
    # property is not met vacuously by a Guarantee Credit of nil throughout.
    rows = [
        (
            fam,
            0.0,
            [(weekly * WEEKS, fam["adults"][0]["war_widows_pension"])]
            + drawn_payments(fam)[1:],
        )
        for fam in families
        for weekly in AFCS_GRID
    ]
    gc = simulate(rows)("guarantee_credit").reshape(len(families), len(AFCS_GRID))
    within_disregard = AFCS_GRID <= 10
    for i, fam in enumerate(families):
        assert np.all(np.diff(gc[i]) <= 0.01), (fam, gc[i])
        assert np.allclose(gc[i][within_disregard], gc[i][0], atol=0.01), (
            fam,
            gc[i],
        )


def scottish_carer_family(private_pension):
    return dict(
        adults=[dict(age=77, state_pension=0, afcs=0, war_widows_pension=2_600)],
        carer=0,
        by_hours=True,
        country="SCOTLAND",
        rent=6_000,
        council_tax=1_500,
        savings=0,
        private_pension=private_pension,
        order=(1, 0),
    )


@PROPERTY_SETTINGS
@example(families=[scottish_carer_family(private_pension=0)])
@given(st.lists(family(), min_size=1, max_size=4))
def test_reassigning_payments_between_sources_and_partners(families):
    get = pension_grid(families)
    get_moved = pension_grid(families, payments=reassigned_payments)
    same_csp = np.isclose(
        get("carer_support_payment"),
        get_moved("carer_support_payment"),
        rtol=0,
        atol=0.01,
    )
    for variable in ["pension_credit_income", "guarantee_credit"]:
        original, after = get(variable), get_moved(variable)
        for i, fam in enumerate(families):
            compared = same_csp[i]
            assert np.allclose(original[i, compared], after[i, compared], atol=0.01), (
                fam,
                variable,
            )


def no_payments(fam):
    return [(0.0, 0.0) for _ in fam["adults"]]


# Aged 77 or over, so that Savings Credit, and with it the savings-credit-only
# route, is often due.
@PROPERTY_SETTINGS
@example(families=[scottish_carer_family(private_pension=15_000)])
@given(st.lists(family(min_age=77), min_size=1, max_size=4))
def test_housing_benefit_and_ctr_disregard_war_pensions_on_every_route(families):
    with_payments = pension_grid(families)
    without = pension_grid(families, payments=no_payments)
    variables = [
        "guarantee_credit",
        "in_receipt_of_savings_credit_only",
        "pension_credit",
        "housing_benefit_applicable_income",
        "council_tax_reduction_applicable_income",
    ]
    a = {v: with_payments(v) for v in variables}
    b = {v: without(v) for v in variables}
    same_route = (
        (a["guarantee_credit"] <= 0)
        & (b["guarantee_credit"] <= 0)
        & (
            a["in_receipt_of_savings_credit_only"].astype(bool)
            == b["in_receipt_of_savings_credit_only"].astype(bool)
        )
    )
    same_csp = np.isclose(
        with_payments("carer_support_payment"),
        without("carer_support_payment"),
        rtol=0,
        atol=0.01,
    )
    paid_change = a["pension_credit"] - b["pension_credit"]
    for income in [
        "housing_benefit_applicable_income",
        "council_tax_reduction_applicable_income",
    ]:
        compared = same_route & same_csp & (a[income] > 0) & (b[income] > 0)
        assert np.allclose(
            (a[income] - b[income])[compared], paid_change[compared], atol=0.01
        ), (families, income)


def test_war_widows_pension_reduces_housing_benefit_income_through_csp():
    fam = scottish_carer_family(private_pension=15_000)
    get = simulate(
        [
            (fam, fam["private_pension"], payments)
            for payments in (no_payments(fam), drawn_payments(fam))
        ]
    )
    np.testing.assert_array_equal(get("pension_credit"), [0, 0])
    np.testing.assert_allclose(
        get("carer_support_payment"), [4_495.40, 1_895.40], rtol=0, atol=0.01
    )
    income = get("housing_benefit_applicable_income")
    np.testing.assert_allclose(income[1] - income[0], -2_080, rtol=0, atol=0.01)


def test_reassigning_war_widows_pension_to_afcs_preserves_only_counted_war_income():
    fam = scottish_carer_family(private_pension=0)
    get = simulate(
        [
            (fam, fam["private_pension"], payments)
            for payments in (drawn_payments(fam), reassigned_payments(fam))
        ]
    )
    np.testing.assert_allclose(
        get("pension_credit_war_pension_income"), [2_080, 2_080], rtol=0, atol=0.01
    )
    np.testing.assert_allclose(
        get("carer_support_payment"), [1_895.40, 4_495.40], rtol=0, atol=0.01
    )
    np.testing.assert_allclose(
        get("pension_credit_income"), [3_975.40, 6_575.40], rtol=0, atol=0.01
    )
