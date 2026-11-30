"""Property-based tests for Pension Credit recipients under the national
pensioner council tax reduction schemes (England pensioners, Wales, Scotland).

Law:
- Guarantee credit: "the whole of his capital and income must be disregarded"
  (SI 2012/2885 Sch 1 para 13; WSI 2013/3029 Sch 1 para 7; SSI 2012/319 reg
  24). Capital for the 16,000 limit is calculated under the same Part (SI
  2012/2885 reg 11(3); WSI 2013/3029 reg 30(2)), so the limit cannot apply.
  The award is the maximum reduction less non-dependant deductions.
- Savings credit only: councils use the Secretary of State's assessment of
  income and capital and add the savings credit payable (SI 2012/2885 Sch 1
  para 14; WSI 2013/3029 Sch 1 para 8; SSI 2012/319 reg 25).

Invariants, for any generated population of families, where L is the eligible
liability, ND the non-dependant deductions and A the applicable amount:

1. Structural: 0 <= CTR <= L; receipt of guarantee credit and receipt of
   savings credit only are mutually exclusive, and each requires Pension Credit
   eligibility and take-up.
2. Guarantee credit recipients get exactly max(0, L - ND).
3. Savings-credit-only recipients get max(0, L - 0.2 x max(0, PC income + SC -
   A) - ND) when the Pension Credit assessment of capital is within 16,000, and
   nothing otherwise.
4. Differential: everyone else keeps the general formula, max(0, L - 0.2 x
   max(0, I - A) - ND) when capital C is within 16,000, where I is the general
   income definition plus tariff income on C, both recomputed here from their
   components and the regulations rather than read from the variables under
   test, less pensioners' Child Benefit and the schemes' pensioner earnings
   disregard (recomputed from the statutory sums). C is household savings plus
   other property at 90% of its value (SI 2012/2885 Sch 1 para 32(a)), or, for
   a Welsh Universal Credit recipient, the Universal Credit assessment of
   capital (WSI 2013/3029 Sch 6 para 9(6)), or nil for a Welsh applicant on
   Income Support or income-based JSA or ESA (Sch 10 para 8). A UC award
   includes one the cap or deductions reduce to nil. Tariff income is 1 a week
   per 500, or part, over 10,000 for pensioners (Sch 1 para 37), counting
   capital up to 16,000 except in Scotland (SSI 2012/319 reg 27(2)); for people
   under pension age in Wales and Scotland 1 a week per 250, or part, over
   6,000 (WSI 2013/3029 Sch 6 para 33; SSI 2021/249 reg 63(1)(b)), or with
   Universal Credit 4.35 a month (UC Regs 2013 reg 72; SSI 2021/249 reg
   63(1)(a)), and nil on Income Support or income-based JSA or ESA.
5. Metamorphic: a guarantee credit recipient's CTR does not change when the
   State Pension changes.
6. Metamorphic: nor when its savings change.
7. Metamorphic: not claiming Pension Credit never raises a guarantee credit
   recipient's CTR, and a non-claimant is assessed under invariant 4.
8. Under the Pension Credit freeze, receipt and the savings credit payable
   follow the frozen (baseline) award, even where the reform alone would
   change which credit is received.

Invariants 2 to 4 and 7's assessment under invariant 4 are the shared
formula's, so they apply where council_tax_reduction_devolved_working_age is
false. A Scottish or Welsh claim that is not a pensioner's takes the devolved
working-age route instead, where these hold:

9. Scheme: in Scotland and Wales a claim takes the working-age route exactly
   when no applicant or partner has reached the qualifying age for State
   Pension Credit, or one has but the family has an award of Universal Credit
   with a member under that age, or is on Income Support, income-based JSA or
   income-related ESA (WSI 2013/3029 reg 3; SSI 2021/249 reg 3). So a
   mixed-age couple on Universal Credit takes it. Recomputed here from the
   generated ages (67 or over, or 60 or under) and Universal Credit
   entitlement.
10. No Pension Credit route: a working-age claim is never in receipt of a
    guarantee credit or of savings credit only.
11. Taper on the route's own measures: CTR is max(0, L - 0.2 x max(0, I_wa -
    A_wa) - ND) when the assessable capital is within 16,000, and nothing
    otherwise, where I_wa and A_wa are the working-age income and applicable
    amount.
12. Passport: a claimant on Income Support, income-based JSA or
    income-related ESA without Universal Credit has nil working-age income
    (SSI 2021/249 reg 13(11); WSI 2013/3029 Sch 9 and 10 para 8).
13. Welsh Universal Credit: a Welsh claim with Universal Credit counts the
    Secretary of State's earned income plus Universal Credit unearned income
    plus the award, against the Universal Credit maximum amount (WSI
    2013/3029 Sch 6 paras 3 and 9).
"""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

YEAR = 2026
PROPERTY_SETTINGS = settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
# Local authorities without a modelled local scheme, so each country's
# national scheme (England: pensioners only) applies.
COUNTRIES = {
    "ENGLAND": "MAIDSTONE",
    "WALES": "CARDIFF",
    "SCOTLAND": "GLASGOW_CITY",
}
# 67 and over is unambiguously over State Pension age in 2026-27. Savings
# credit needs State Pension age reached before April 2016, so half the draws
# are 80 or over.
PENSION_AGE = st.one_of(st.integers(67, 79), st.integers(80, 100))
WORKING_AGE = st.integers(18, 60)
SHAPES = {
    "single_pension": [PENSION_AGE],
    "couple_pension": [PENSION_AGE, PENSION_AGE],
    "mixed_age": [PENSION_AGE, WORKING_AGE],
    "single_working": [WORKING_AGE],
}
# Half the State Pension draws fall around the minimum guarantee, where
# guarantee credit, savings credit and the CTR taper all meet.
state_pension = st.one_of(
    st.floats(0, 25_000, allow_nan=False, allow_infinity=False),
    st.floats(10_000, 16_000, allow_nan=False, allow_infinity=False),
)
# Half the populations get a standard minimum guarantee above the CTR
# applicable amount (256.00 single, 383.35 couple a week), as an
# earnings-linked guarantee path produces, so guarantee credit recipients can
# have income above the applicable amount. Applied as a reform to the whole
# population: a minimum_guarantee input on some benefit units would set it to
# zero on every other one.
guarantees = st.one_of(st.none(), st.floats(240, 450))
CAPITAL_LIMIT = 16_000
WITHDRAWAL_RATE = 0.2
SALE_EXPENSES = 0.1


@st.composite
def families(draw):
    shape = draw(st.sampled_from(sorted(SHAPES)))
    pension_shape = shape != "single_working"
    return dict(
        shape=shape,
        ages=[draw(age) for age in SHAPES[shape]],
        country=draw(st.sampled_from(sorted(COUNTRIES))),
        council_tax=draw(st.floats(500, 4_000)),
        savings=draw(st.one_of(st.just(0.0), st.floats(0, 40_000))),
        other_property=draw(st.one_of(st.just(0.0), st.floats(0, 10_000))),
        state_pension=draw(state_pension),
        private_pension=draw(st.one_of(st.just(0.0), st.floats(0, 5_000))),
        employment_income=draw(st.one_of(st.just(0.0), st.floats(0, 20_000))),
        # Other income main's CTR definition counts, so the differential
        # (invariant 4) sees more than pensions and earnings.
        self_employment_income=draw(st.one_of(st.just(0.0), st.floats(0, 15_000))),
        property_income=draw(st.one_of(st.just(0.0), st.floats(0, 5_000))),
        carers_allowance=draw(st.one_of(st.just(0.0), st.floats(0, 4_500))),
        child_ages=draw(st.lists(st.integers(1, 15), max_size=2)),
        would_claim_uc=draw(st.booleans()),
        would_claim_pc=draw(st.sampled_from([True, True, False])),
        # A working-age non-dependant (a separate benefit unit) living with a
        # pension-age family; younger than the claimant, so never the head.
        non_dependant_income=(
            draw(st.one_of(st.none(), st.floats(0, 15_000))) if pension_shape else None
        ),
    )


@st.composite
def savings_credit_families(draw):
    """Single pensioners who reached State Pension age before April 2016 with
    income just above the minimum guarantee, the savings credit range."""
    return dict(
        shape="single_pension",
        ages=[draw(st.integers(80, 100))],
        country=draw(st.sampled_from(sorted(COUNTRIES))),
        council_tax=draw(st.floats(500, 4_000)),
        savings=draw(st.one_of(st.just(0.0), st.floats(0, 25_000))),
        other_property=draw(st.one_of(st.just(0.0), st.floats(0, 10_000))),
        state_pension=draw(st.floats(12_400, 15_000)),
        private_pension=draw(st.one_of(st.just(0.0), st.floats(0, 1_500))),
        employment_income=0.0,
        would_claim_pc=True,
        non_dependant_income=draw(st.one_of(st.none(), st.floats(0, 15_000))),
    )


@st.composite
def guarantee_credit_families(draw):
    """Pensioners claiming Pension Credit with income low enough to keep a
    guarantee credit under the State Pension and savings changes the
    metamorphic tests make."""
    shape = draw(st.sampled_from(["single_pension", "couple_pension"]))
    return dict(
        shape=shape,
        ages=[draw(PENSION_AGE) for _ in SHAPES[shape]],
        country=draw(st.sampled_from(sorted(COUNTRIES))),
        council_tax=draw(st.floats(500, 4_000)),
        savings=draw(st.one_of(st.just(0.0), st.floats(0, 40_000))),
        other_property=0.0,
        state_pension=draw(st.floats(0, 5_000)),
        private_pension=0.0,
        employment_income=0.0,
        would_claim_pc=True,
        non_dependant_income=draw(st.one_of(st.none(), st.floats(0, 15_000))),
    )


# Random families, plus a few that are sure to receive guarantee credit, so
# the metamorphic tests always have recipients to check.
populations = st.builds(
    lambda random, recipients: random + recipients,
    st.lists(families(), min_size=15, max_size=30),
    st.lists(guarantee_credit_families(), min_size=3, max_size=6),
)


def situation(
    units,
    state_pension_change=0.0,
    savings_change=0.0,
    would_claim_pc=None,
):
    people, benunits, households = {}, {}, {}
    claimant_benunits = []
    benunit_index = 0
    for i, unit in enumerate(units):
        names = []
        for j, age in enumerate(unit["ages"]):
            name = f"p{i}_{j}"
            # The generated adults are the claimant and partner (a mixed-age
            # couple may pair 67 with 18); say so, so the claimant-or-partner
            # presumption does not apply. It must be set for everyone.
            person = {"age": {YEAR: age}, "is_claimant_or_partner": {YEAR: True}}
            if age >= 67:
                person["state_pension"] = {
                    YEAR: max(0.0, unit["state_pension"] + state_pension_change)
                }
                person["private_pension_income"] = {YEAR: unit["private_pension"]}
            else:
                person["employment_income"] = {YEAR: unit["employment_income"]}
                person["self_employment_income"] = {
                    YEAR: unit.get("self_employment_income", 0.0)
                }
            if j == 0:
                person["property_income"] = {YEAR: unit.get("property_income", 0.0)}
                person["carers_allowance"] = {YEAR: unit.get("carers_allowance", 0.0)}
            people[name] = person
            names.append(name)
        for k, child_age in enumerate(unit.get("child_ages", [])):
            name = f"c{i}_{k}"
            people[name] = {
                "age": {YEAR: child_age},
                "is_claimant_or_partner": {YEAR: False},
            }
            names.append(name)
        claim_pc = unit["would_claim_pc"] if would_claim_pc is None else would_claim_pc
        benunit = {
            "members": names,
            "claims_all_entitled_benefits": {YEAR: True},
            "would_claim_pc": {YEAR: claim_pc},
            "would_claim_uc": {YEAR: unit.get("would_claim_uc", False)},
        }
        benunits[f"b{i}"] = benunit
        claimant_benunits.append(benunit_index)
        benunit_index += 1
        household_members = list(names)
        if unit["non_dependant_income"] is not None:
            name = f"n{i}"
            people[name] = {
                "age": {YEAR: 40},
                "employment_income": {YEAR: unit["non_dependant_income"]},
                # The claimant of their own benefit unit.
                "is_claimant_or_partner": {YEAR: True},
            }
            benunits[f"n{i}"] = {
                "members": [name],
                "claims_all_entitled_benefits": {YEAR: True},
                "would_claim_uc": {YEAR: False},
            }
            benunit_index += 1
            household_members.append(name)
        households[f"h{i}"] = {
            "members": household_members,
            "country": {YEAR: unit["country"]},
            "local_authority": {YEAR: COUNTRIES[unit["country"]]},
            "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
            "council_tax": {YEAR: unit["council_tax"]},
            "savings": {YEAR: max(0.0, unit["savings"] + savings_change)},
            "other_residential_property_value": {YEAR: unit["other_property"]},
        }
    return (
        {"people": people, "benunits": benunits, "households": households},
        np.array(claimant_benunits),
    )


BENUNIT_VARIABLES = [
    "simulated_council_tax_reduction_benunit",
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_non_dep_deductions",
    "in_receipt_of_guarantee_credit",
    "in_receipt_of_savings_credit_only",
    "is_pension_credit_eligible",
    "would_claim_pc",
    "guarantee_credit",
    "savings_credit",
    "pension_credit_income",
    "pension_credit_assessable_capital",
    "council_tax_reduction_pensioner",
    "council_tax_reduction_devolved_working_age",
    "council_tax_reduction_working_age_applicable_amount",
    "council_tax_reduction_working_age_applicable_income",
    "council_tax_reduction_assessable_capital",
    "council_tax_reduction_working_age_passported",
    "council_tax_reduction_working_age_has_universal_credit",
    "council_tax_reduction_working_age_earned_income",
    "council_tax_reduction_working_age_universal_credit_award",
    "council_tax_reduction_relevant_income_based_benefit",
    "is_uc_entitled",
    "uc_unearned_income",
    "uc_maximum_amount",
    "universal_credit",
    "uc_assessable_capital",
    "claims_universal_credit",
    "universal_credit_pre_benefit_cap",
    "council_tax_reduction_head_applies_alone",
    "legacy_benefits_home_letting_income",
]
# council_tax_reduction_applicable_income outside the Pension Credit routes:
# these incomes and benefits, less the income tax on them, National Insurance,
# half of pension contributions and, for pensioner families, Child Benefit and
# the pensioner earnings disregard (since #2033), floored at zero. Rent from property,
# interest and dividends are income from capital and do not count, and nor
# does the tax on them; rent for part of the home counts less £20 a week.
MAIN_INCOME_COMPONENTS = [
    "employment_income",
    "self_employment_income",
    "legacy_benefits_home_letting_income",
    "private_pension_income",
    "carers_allowance",
    "esa_contrib",
    "jsa_contrib",
    "state_pension",
    "maternity_allowance",
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "ssmg",
    "tax_credits",
    "child_benefit",
    "income_support",
    "jsa_income",
    "esa_income",
    "universal_credit",
]
# The income tax and National Insurance each scheme allows
# (council_tax_reduction_tax_deduction), a benefit unit total for the
# applicant and partner. It starts from income tax before the winter fuel
# payment charge (ITEPA 2003 s.681I), because the charge recovers a payment
# rather than taxing the income the schemes assess; a pensioner over £35,000
# of total income pays it. The deduction's own tests
# (test_council_tax_reduction_tax_deduction_properties.py and
# council_tax_reduction_tax_deduction.yaml) check it against the law; this file
# checks the routes around it.
MAIN_DEDUCTIONS = ["council_tax_reduction_tax_deduction"]
# The pensioner earnings disregards in 2026, written out from the law, not
# read from the parameters: £25 a week for a lone parent, £10 with a partner,
# £5 otherwise, plus £17.10 (SI 2012/2885 Sch 4 paras 2, 8 and 10; WSI
# 2013/3029 Sch 3; SSI 2012/319 Sch 2).
PENSIONER_FLAT_DISREGARD = {"lone_parent": 25, "couple": 10, "single": 5}
PENSIONER_ADDITIONAL_DISREGARD = 17.10
HOUSEHOLD_VARIABLES = [
    "council_tax_reduction_maximum_eligible_liability",
    "savings",
    "other_residential_property_value",
]


def guarantee_reform(single_weekly):
    if single_weekly is None:
        return None
    period = f"{YEAR}-01-01.{YEAR}-12-31"
    minimum_guarantee = "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee"
    return {
        f"{minimum_guarantee}.SINGLE": {period: single_weekly},
        f"{minimum_guarantee}.COUPLE": {period: single_weekly * 1.53},
    }


def pensioner_earnings_disregard(sim, claimants):
    """The schemes' pensioner earnings disregard from the statutory sums.

    Net earnings and the work conditions are Housing Benefit's (tested with
    #1908); the amounts, the cap at net earnings and the "equal or exceed"
    earnings test are recomputed here. Zero for families that are not the
    schemes' pensioners.
    """

    def read(variable):
        return np.asarray(sim.calculate(variable, YEAR))[claimants]

    net = read("housing_benefit_net_earnings").astype(float)
    lone_parent = read("is_lone_parent").astype(bool)
    couple = read("is_couple").astype(bool)
    weekly = np.where(
        lone_parent,
        PENSIONER_FLAT_DISREGARD["lone_parent"],
        np.where(
            couple,
            PENSIONER_FLAT_DISREGARD["couple"],
            PENSIONER_FLAT_DISREGARD["single"],
        ),
    )
    standard = np.minimum(weekly * 52, net)
    additional = PENSIONER_ADDITIONAL_DISREGARD * 52
    covers = np.round(net, 2) >= np.round(standard + additional, 2)
    conditions = read(
        "meets_housing_benefit_additional_earnings_disregard_conditions"
    ).astype(bool)
    disregard = standard + np.where(conditions & covers, additional, 0)
    return np.where(read("council_tax_reduction_pensioner"), disregard, 0)


def calculate(units, guarantee=None, **kwargs):
    data, claimants = situation(units, **kwargs)
    sim = Simulation(situation=data, reform=guarantee_reform(guarantee))
    values = {
        v: np.asarray(sim.calculate(v, YEAR))[claimants] for v in BENUNIT_VARIABLES
    }
    # One household per family, in the same order as the claimant benefit units.
    for v in HOUSEHOLD_VARIABLES:
        values[v] = np.asarray(sim.calculate(v, YEAR))

    def benunit_total(names):
        return sum(
            np.asarray(sim.calculate(v, YEAR, map_to="benunit"))[claimants]
            for v in names
        )

    values["income_under_main_definition"] = np.maximum(
        0,
        benunit_total(MAIN_INCOME_COMPONENTS)
        - np.where(
            values["council_tax_reduction_pensioner"],
            benunit_total(["child_benefit"]),
            0,
        )
        - sum(np.asarray(sim.calculate(v, YEAR))[claimants] for v in MAIN_DEDUCTIONS)
        - 0.5 * benunit_total(["pension_contributions"])
        - pensioner_earnings_disregard(sim, claimants),
    )
    # Each claim's scheme follows its own family's pensioner status.
    values["national"] = np.array(
        [
            unit["country"] != "ENGLAND" or pensioner
            for unit, pensioner in zip(units, values["council_tax_reduction_pensioner"])
        ]
    )
    return values


def universal_credit_route(values, i):
    """A working-age applicant with an award of Universal Credit: paid, or
    claimed and entitled before the cap and deductions (UC Regs 2013 reg 81),
    unless the household head applies alone."""
    award = values["universal_credit"][i] > 0 or (
        values["claims_universal_credit"][i]
        and values["universal_credit_pre_benefit_cap"][i] > 0
    )
    return (
        award
        and not values["council_tax_reduction_head_applies_alone"][i]
        and not values["council_tax_reduction_pensioner"][i]
    )


def passported(values, i):
    # council_tax_reduction_relevant_income_based_benefit already leaves out a
    # household head who applies alone (#2078).
    return (
        values["council_tax_reduction_relevant_income_based_benefit"][i]
        and not values["council_tax_reduction_pensioner"][i]
    )


def expected_capital(unit, values, i):
    # In 2026 Wales takes a UC award's capital from the Secretary of State
    # (WSI 2013/3029 Sch 6 para 9(6)) and disregards a passported applicant's
    # whole capital (Sch 10 para 8); Scotland does neither (SSI 2021/249).
    if unit["country"] == "WALES" and universal_credit_route(values, i):
        return values["uc_assessable_capital"][i]
    if unit["country"] == "WALES" and passported(values, i):
        return 0.0
    return (
        values["savings"][i]
        + (1 - SALE_EXPENSES) * values["other_residential_property_value"][i]
    )


def expected_tariff_income(unit, values, i, capital):
    def steps(threshold, step, limit=CAPITAL_LIMIT):
        return np.ceil(max(0.0, min(capital, limit) - threshold) / step)

    if values["council_tax_reduction_pensioner"][i]:
        # SSI 2012/319 reg 27(2) sets no ceiling on a Scottish pensioner's
        # counted capital.
        limit = np.inf if unit["country"] == "SCOTLAND" else CAPITAL_LIMIT
        return steps(10_000, 500, limit) * 52
    if unit["country"] == "ENGLAND":
        return 0.0
    if universal_credit_route(values, i):
        return steps(6_000, 250) * 4.35 * 12
    if passported(values, i):
        return 0.0
    return steps(6_000, 250) * 52


def tapered(liability, income, applicable_amount, non_dep):
    excess = max(0.0, income - applicable_amount)
    return max(0.0, liability - WITHDRAWAL_RATE * excess - non_dep)


def check_structural(values):
    ctr = values["simulated_council_tax_reduction_benunit"]
    liability = values["council_tax_reduction_maximum_eligible_liability"]
    gc = values["in_receipt_of_guarantee_credit"].astype(bool)
    sc_only = values["in_receipt_of_savings_credit_only"].astype(bool)
    received = gc | sc_only
    assert np.all(ctr >= 0)
    assert np.all(ctr <= liability + 0.01)
    assert not np.any(gc & sc_only)
    assert np.all(values["is_pension_credit_eligible"][received])
    assert np.all(values["would_claim_pc"][received])
    assert np.all(values["guarantee_credit"][gc] > 0)
    assert np.all(values["savings_credit"][sc_only] > 0)


@PROPERTY_SETTINGS
@given(st.lists(families(), min_size=20, max_size=40), guarantees)
def test_awards_follow_the_pension_credit_routes(units, guarantee):
    check_routes(units, calculate(units, guarantee))


@PROPERTY_SETTINGS
@given(st.lists(savings_credit_families(), min_size=10, max_size=20))
def test_savings_credit_only_awards_use_the_pension_credit_assessment(units):
    values = calculate(units)
    assert values["in_receipt_of_savings_credit_only"].any()
    check_routes(units, values)


def check_devolved_route(unit, values, i):
    """Invariants 9 to 13 for a Scottish or Welsh claim."""
    pension_age = any(age >= 67 for age in unit["ages"])
    working_age = any(age <= 60 for age in unit["ages"])
    universal_credit = bool(values["is_uc_entitled"][i])
    income_based = bool(
        values["council_tax_reduction_relevant_income_based_benefit"][i]
    )
    expected = not pension_age or (universal_credit and working_age) or income_based
    devolved = bool(values["council_tax_reduction_devolved_working_age"][i])
    assert devolved == expected, (unit, devolved)
    if not devolved:
        return
    assert not values["in_receipt_of_guarantee_credit"][i], unit
    assert not values["in_receipt_of_savings_credit_only"][i], unit
    ctr = values["simulated_council_tax_reduction_benunit"][i]
    liability = values["council_tax_reduction_maximum_eligible_liability"][i]
    non_dep = values["council_tax_reduction_non_dep_deductions"][i]
    income = values["council_tax_reduction_working_age_applicable_income"][i]
    amount = values["council_tax_reduction_working_age_applicable_amount"][i]
    has_universal_credit = values[
        "council_tax_reduction_working_age_has_universal_credit"
    ][i]
    if values["council_tax_reduction_working_age_passported"][i]:
        assert not has_universal_credit, unit
        assert income == 0, unit
    if unit["country"] == "WALES" and has_universal_credit:
        assert (
            abs(
                income
                - values["council_tax_reduction_working_age_earned_income"][i]
                - values["uc_unearned_income"][i]
                - values["council_tax_reduction_working_age_universal_credit_award"][i]
            )
            < 0.01
        ), unit
        assert abs(amount - values["uc_maximum_amount"][i]) < 0.01, unit
    expected_ctr = tapered(liability, income, amount, non_dep) * (
        values["council_tax_reduction_assessable_capital"][i] <= CAPITAL_LIMIT
    )
    assert abs(ctr - expected_ctr) < 0.01, (unit, ctr, expected_ctr)


def check_routes(units, values):
    check_structural(values)
    for i, unit in enumerate(units):
        if not values["national"][i]:
            continue
        if unit["country"] != "ENGLAND":
            check_devolved_route(unit, values, i)
            if values["council_tax_reduction_devolved_working_age"][i]:
                continue
        ctr = values["simulated_council_tax_reduction_benunit"][i]
        liability = values["council_tax_reduction_maximum_eligible_liability"][i]
        non_dep = values["council_tax_reduction_non_dep_deductions"][i]
        applicable_amount = values["council_tax_reduction_applicable_amount"][i]
        if values["in_receipt_of_guarantee_credit"][i]:
            expected = max(0.0, liability - non_dep)
            assert values["council_tax_reduction_applicable_income"][i] == 0, unit
        elif values["in_receipt_of_savings_credit_only"][i]:
            income = values["pension_credit_income"][i] + values["savings_credit"][i]
            assert (
                abs(values["council_tax_reduction_applicable_income"][i] - income)
                < 0.01
            ), unit
            expected = tapered(liability, income, applicable_amount, non_dep) * (
                values["pension_credit_assessable_capital"][i] <= CAPITAL_LIMIT
            )
        else:
            capital = expected_capital(unit, values, i)
            # A UC award's income is the Secretary of State's assessment, which
            # has no head for rent from part of the home.
            home_letting = (
                values["legacy_benefits_home_letting_income"][i]
                if universal_credit_route(values, i)
                else 0.0
            )
            income = (
                values["income_under_main_definition"][i]
                - home_letting
                + expected_tariff_income(unit, values, i, capital)
            )
            assert (
                abs(values["council_tax_reduction_applicable_income"][i] - income)
                < 0.01
            ), unit
            expected = tapered(liability, income, applicable_amount, non_dep) * (
                capital <= CAPITAL_LIMIT
            )
        assert abs(ctr - expected) < 0.01, (unit, ctr, expected)


@PROPERTY_SETTINGS
@given(
    populations,
    guarantees,
    st.floats(-3_000, 3_000, allow_nan=False, allow_infinity=False),
)
def test_guarantee_credit_recipients_ctr_is_invariant_to_state_pension(
    units, guarantee, change
):
    before = calculate(units, guarantee)
    after = calculate(units, guarantee, state_pension_change=change)
    assert before["in_receipt_of_guarantee_credit"].any()
    for i, unit in enumerate(units):
        if (
            before["in_receipt_of_guarantee_credit"][i]
            and after["in_receipt_of_guarantee_credit"][i]
        ):
            assert (
                abs(
                    before["simulated_council_tax_reduction_benunit"][i]
                    - after["simulated_council_tax_reduction_benunit"][i]
                )
                < 0.01
            ), (unit, change)


@PROPERTY_SETTINGS
@given(
    populations,
    guarantees,
    st.floats(0, 30_000, allow_nan=False, allow_infinity=False),
)
def test_guarantee_credit_recipients_ctr_is_invariant_to_savings(
    units, guarantee, change
):
    before = calculate(units, guarantee)
    after = calculate(units, guarantee, savings_change=change)
    assert before["in_receipt_of_guarantee_credit"].any()
    for i, unit in enumerate(units):
        if (
            before["in_receipt_of_guarantee_credit"][i]
            and after["in_receipt_of_guarantee_credit"][i]
        ):
            assert (
                abs(
                    before["simulated_council_tax_reduction_benunit"][i]
                    - after["simulated_council_tax_reduction_benunit"][i]
                )
                < 0.01
            ), (unit, change)


@PROPERTY_SETTINGS
@given(populations, guarantees)
def test_not_claiming_pension_credit_never_raises_a_recipients_ctr(units, guarantee):
    claiming = calculate(units, guarantee, would_claim_pc=True)
    not_claiming = calculate(units, guarantee, would_claim_pc=False)
    assert claiming["in_receipt_of_guarantee_credit"].any()
    assert not np.any(not_claiming["in_receipt_of_guarantee_credit"])
    check_routes(units, not_claiming)
    for i, unit in enumerate(units):
        if claiming["in_receipt_of_guarantee_credit"][i]:
            assert (
                not_claiming["simulated_council_tax_reduction_benunit"][i]
                <= claiming["simulated_council_tax_reduction_benunit"][i] + 0.01
            ), unit


def test_ctr_income_deducts_tax_before_the_winter_fuel_payment_charge():
    """This pensioner's total income of £39,500 exceeds £35,000, so they owe
    income tax equal to their Winter Fuel Payment (ITEPA 2003 s.681I(1) and
    (3); winter_fuel_payment_charge). CTR deducts income tax before that
    charge, so the routes agree with the main definition."""
    family = dict(
        shape="single_pension",
        ages=[70],
        country="ENGLAND",
        council_tax=4_000.0,
        savings=0.0,
        other_property=0.0,
        state_pension=25_000.0,
        private_pension=5_000.0,
        employment_income=0.0,
        self_employment_income=0.0,
        property_income=5_000.0,
        carers_allowance=4_500.0,
        child_ages=[],
        would_claim_uc=False,
        would_claim_pc=True,
        non_dependant_income=None,
    )
    data, _ = situation([family])
    sim = Simulation(situation=data)
    assert sim.calculate("winter_fuel_payment_charge", YEAR).sum() > 0
    check_routes([family], calculate([family]))


def test_savings_credit_only_award_counts_the_frozen_savings_credit():
    # A savings credit rate rise raises the reform's savings credit from
    # 559.00 to 870.48, but the freeze keeps paying the baseline 559.00, and
    # that is the savings credit payable.
    person = {
        "age": {YEAR: 90},
        "state_pension": {YEAR: 12_000},
        "private_pension_income": {YEAR: 1_500},
    }
    data = {
        "people": {"pensioner": person},
        "benunits": {
            "benunit": {
                "members": ["pensioner"],
                "claims_all_entitled_benefits": {YEAR: True},
            }
        },
        "households": {
            "household": {
                "members": ["pensioner"],
                "country": {YEAR: "ENGLAND"},
                "local_authority": {YEAR: "MAIDSTONE"},
                "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
                "council_tax": {YEAR: 2_000},
                "savings": {YEAR: 0},
            }
        },
    }
    period = f"{YEAR}-01-01.{YEAR}-12-31"
    rate_rise = {"gov.dwp.pension_credit.savings_credit.rate.phase_in": {period: 0.8}}
    frozen = Simulation(
        situation=data,
        reform={**rate_rise, "gov.contrib.freeze_pension_credit": {period: True}},
    )
    unfrozen = Simulation(situation=data, reform=rate_rise)
    assert abs(frozen.calculate("savings_credit", YEAR)[0] - 870.48) < 0.01
    assert abs(frozen.calculate("pension_credit", YEAR)[0] - 559.00) < 0.01
    assert frozen.calculate("in_receipt_of_savings_credit_only", YEAR)[0]
    # Applicable income is £13,314 plus £559. Council Tax Reduction tapers by £112.20.
    frozen_income = frozen.calculate("council_tax_reduction_applicable_income", YEAR)
    assert abs(frozen_income[0] - 13_873.00) < 0.01
    assert abs(frozen.calculate("council_tax_reduction", YEAR)[0] - 1_887.80) < 0.01
    # Without the freeze the higher savings credit is paid and counted.
    unfrozen_income = unfrozen.calculate(
        "council_tax_reduction_applicable_income", YEAR
    )
    assert abs(unfrozen_income[0] - 14_184.48) < 0.01


def freeze_case(age, state_pension, private_pension, savings, reform):
    person = {
        "age": {YEAR: age},
        "state_pension": {YEAR: state_pension},
        "private_pension_income": {YEAR: private_pension},
    }
    data = {
        "people": {"pensioner": person},
        "benunits": {
            "benunit": {
                "members": ["pensioner"],
                "claims_all_entitled_benefits": {YEAR: True},
            }
        },
        "households": {
            "household": {
                "members": ["pensioner"],
                "country": {YEAR: "ENGLAND"},
                "local_authority": {YEAR: "MAIDSTONE"},
                "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
                "council_tax": {YEAR: 2_000},
                "savings": {YEAR: savings},
            }
        },
    }
    period = f"{YEAR}-01-01.{YEAR}-12-31"
    reform = {key: {period: value} for key, value in reform.items()}
    frozen = Simulation(
        situation=data,
        reform={**reform, "gov.contrib.freeze_pension_credit": {period: True}},
    )
    unfrozen = Simulation(situation=data, reform=reform)
    return frozen, unfrozen


def test_freeze_keeps_savings_credit_only_receipt_when_the_reform_adds_guarantee_credit():
    # A higher guarantee gives the reform a guarantee credit, but the frozen
    # award is the baseline's savings credit of 559.00.
    frozen, unfrozen = freeze_case(
        90,
        12_000,
        1_500,
        0,
        {"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": 300},
    )
    assert unfrozen.calculate("in_receipt_of_guarantee_credit", YEAR)[0]
    assert abs(unfrozen.calculate("council_tax_reduction", YEAR)[0] - 2_000) < 0.01
    assert not frozen.calculate("in_receipt_of_guarantee_credit", YEAR)[0]
    assert frozen.calculate("in_receipt_of_savings_credit_only", YEAR)[0]
    # 2,000 - 0.2 x (13,314 + 559.00 - 13,312)
    assert abs(frozen.calculate("council_tax_reduction", YEAR)[0] - 1_887.80) < 0.01


def test_freeze_keeps_guarantee_credit_receipt_when_the_reform_removes_it():
    # With no minimum guarantee the reform pays no guarantee credit, so the
    # 20,000 savings exceed the capital limit; the frozen award is still the
    # baseline guarantee credit, so capital is disregarded.
    frozen, unfrozen = freeze_case(
        70,
        9_000,
        0,
        20_000,
        {"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": 0},
    )
    assert not unfrozen.calculate("in_receipt_of_guarantee_credit", YEAR)[0]
    assert unfrozen.calculate("council_tax_reduction", YEAR)[0] == 0
    assert frozen.calculate("in_receipt_of_guarantee_credit", YEAR)[0]
    assert abs(frozen.calculate("council_tax_reduction", YEAR)[0] - 2_000) < 0.01
