"""Carer Support Payment in Council Tax Reduction income.

Scottish carers receive Carer Support Payment in place of Carer's Allowance.
Council Tax Reduction income counted Carer's Allowance but left Carer Support
Payment out, so a Scottish carer's reduction was assessed as if the carer's
benefit were not paid. Scottish Council Tax Reduction counts the Carer Support
Payment component, with no cap at the Carer's Allowance amount: the Council
Tax Reduction (Scotland) Regulations
2021 (SSI 2021/249) reg 57(1)(b)(iva) at working age, and the Council Tax
Reduction (State Pension Credit) (Scotland) Regulations 2012 (SSI 2012/319)
reg 27(1)(j) at pension age.

Neither counts the Scottish Carer Supplement, paid with Carer Support Payment
from 15 March 2026: reg 57(1) is a closed list that leaves it out, and reg
27(1)(j)(xxib) excepts it. Nor does the tax on the supplement count: at
working age the Scottish Ministers let the council deduct income tax only from
earnings (SSI 2021/249 Part 6 Chapter 3), and at pension age the council
disregards the tax payable on income taken into account (SSI 2012/319 reg
31(12)), which the supplement is not. The supplement is taxable (SI 2026/93).
The model deducts the tax and National Insurance each scheme allows
(council_tax_reduction_tax_deduction). At working age that includes the extra
tax earnings cause, with the earnings as the top slice of income (the choice
settled for Pension Credit on PolicyEngine/policyengine-uk#2019, option (a)),
so the supplement beneath the earnings can raise the tax the earnings add. At
pension age the formula deducts the tax on the counted income with the
supplement above it.

Invariants, for single people and couples in Scotland in 2026 in which one
member is a carer, all of working age and taking no Universal Credit or all
over State Pension age:

1. Counts the component: claiming Carer Support Payment raises Council Tax
   Reduction income, before the income tax and National Insurance it deducts
   and apart from the other benefits it counts, by exactly the Carer Support Payment
   component paid after any overlapping-benefit reduction (86.45 a week where
   there is none), not by the component plus the supplement. The carer
   premium comes with the claim, even where the payment is reduced to nil, so
   the reduction moves against the rise in income less the rise in the
   applicable amount, and by 20% of it where both awards are partial.
2. Invariant to the supplement, apart from the tax earnings add: setting the
   Scottish Carer Supplement to zero leaves Carer Support Payment and the
   other benefits counted in Council Tax Reduction income (Child Benefit, the
   income-related benefits, Universal Credit and tax credits) unchanged.
   Under the general rules it changes Council Tax Reduction income only by
   the change in the deduction for income tax and National Insurance, and in
   a family with no earnings it changes neither that income nor the
   reduction when each person's actual Personal Allowance and Marriage
   Allowance entitlement and debit are unchanged. The pensioner tax
   counterfactual preserves those no-earnings baseline facts: removing the
   supplement cannot create a new income-tested relief. A taxable supplement
   can make a Marriage Allowance election worthwhile, reducing the donor's
   Personal Allowance and creating deductible tax on counted pension
   (ITA 2007 s 55B(6); SSI 2012/319 reg 31(12)). The supplement never lowers
   the reduction.
3. Differential: Council Tax Reduction and Housing Benefit assess the same
   carer income. Where Guarantee Credit does not passport Housing Benefit,
   Housing Benefit applicable income, before its disregard, childcare element
   and tariff income, equals Council Tax Reduction income less the income tax
   and National Insurance that Housing Benefit deducts and Council Tax
   Reduction does not. Both count the carer's benefit after any
   overlapping-benefit reduction (HB (SPC) Regs reg 29(4)(a) and (g)). This
   holds in Scotland, where the carer's
   benefit is Carer Support Payment, and in England and Wales, where it is
   Carer's Allowance.

Invariants 1 to 3 concern Council Tax Reduction income under the general rules.
A pension-age family in receipt of a guarantee credit has its whole income
disregarded (SSI 2012/319 reg 24), and one in receipt of savings credit only is
assessed on the Secretary of State's Pension Credit income plus the savings
credit (reg 25), so those cells are left out of 1 to 3 and checked instead by:

4. Pension Credit routes: where the family is in receipt of a guarantee credit,
   Council Tax Reduction income is nil; where it is in receipt of savings credit
   only, it equals Pension Credit income plus the Pension Credit paid.

Invariants 1 to 4 concern claims that follow the shared formula (Council Tax
Reduction income and the Housing Benefit applicable amounts). A working-age
Scottish or Welsh claim (council_tax_reduction_devolved_working_age) follows
the devolved working-age route instead, which has its own income, applicable
amount and earnings disregards, so invariants 1 and 2 are checked there only
where council_tax_reduction_devolved_working_age is false, and these hold
where it is true:

5. Counts the component on the devolved route: claiming Carer Support Payment
   raises the working-age unearned income by exactly the Carer Support Payment
   paid after any overlapping-benefit reduction (SSI 2021/249 reg
   57(1)(b)(iva)), and, where the claim is not passported, raises the
   working-age income less net earnings after the disregard by the same
   amount: without children or Universal Credit that income is net earnings
   less the disregard (never more than the earnings), plus unearned income,
   plus tariff income, and the claim changes no capital. The working-age
   applicable amount rises by exactly one Scottish carer premium (Sch 1 para
   6(1)), even where an overlapping benefit reduces the payment to nil.
   Where the claim is not passported, the reduction moves against the rise
   in working-age income less the rise in the working-age applicable amount:
   it never rises where that difference is positive, never falls where it is
   negative, and where both awards are partial it falls by 20% of it.
6. The supplement on the devolved route: setting the Scottish Carer
   Supplement to zero leaves the working-age unearned income, the working-age
   applicable amount, and the working-age income less net earnings after the
   disregard unchanged. Reg 57(1) is a closed list that leaves the supplement
   out, and the route counts unearned income gross (reg 57): it deducts income
   tax only from earnings (reg 50(3)(a)), taking earnings as the lowest slice
   of the earner's income. So where the net earnings are unchanged, the
   income and the reduction are unchanged, and the supplement never lowers
   the reduction.

   Net earnings can move: the model's marriage allowance transfers the
   transferor's unused personal allowance, up to its cap
   (partners_unused_personal_allowance), so a taxable supplement or Carer
   Support Payment paid to a transferor shrinks the transfer and raises the
   income tax the recipient partner pays on earnings. That is tax on the
   partner's earnings, which the route deducts, not tax on the supplement.

These compare the model's own income measures, so they hold whatever carer's
benefit the model pays. The model reduces Carer Support Payment by
overlapping benefits such as State Pension (the Carer's Assistance (Carer
Support Payment) (Scotland) Regulations 2023 reg 16(2)), and the supplement
with it. The devolved working-age route and the shared formula, which
pension-age Scottish claims follow, both count the payment after that
reduction (carer_support_payment). At pension age that is a reading of SSI
2012/319 reg 27(3) and (5), which council_tax_reduction_applicable_income
explains. The model applies the Housing Benefit applicable amounts to every
nation's Council Tax Reduction.
"""

import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.system import system

YEAR = 2026
PENSIONS = np.arange(0, 40_001, 2_000)
WEEKS = 52
CARER_SUPPORT_PAYMENT = 86.45 * WEEKS
SCOTTISH_CARER_SUPPLEMENT = 11.70 * WEEKS
WITHDRAWAL_RATE = 0.2
# A year of the Scottish working-age carer premium in the model year (SSI
# 2021/249 Sch 1, as uprated), read from the parameter the route uses.
_SCOTTISH_CTR = system.parameters(
    str(YEAR)
).gov.local_authorities.scotland.council_tax_reduction
SCOTTISH_CARER_PREMIUM = _SCOTTISH_CTR.working_age.adult_premiums.carer_premium * WEEKS
# Liability before the winter fuel payment charge and before excluding
# tax on income that Housing Benefit disregards.
INCOME_TAX = "income_tax_before_winter_fuel_payment_charge"
# The income tax Housing Benefit deducts.
HB_TAX = "legacy_means_test_deducted_income_tax"
# The income tax and National Insurance Council Tax Reduction income deducts.
CTR_TAX = "council_tax_reduction_tax_deduction"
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
NO_SCOTTISH_CARER_SUPPLEMENT = {
    "gov.social_security_scotland.carer_support_payment.supplement": {
        "2026-01-01.2100-12-31": 0
    }
}
# The benefits Council Tax Reduction income counts besides the personal ones.
OTHER_COUNTED_BENEFITS = [
    "child_benefit",
    "income_support",
    "jsa_income",
    "esa_income",
    "universal_credit",
    "tax_credits",
]
BENUNIT_VARIABLES = [
    "council_tax_reduction_applicable_income",
    CTR_TAX,
    "council_tax_reduction_applicable_amount",
    "council_tax_benefit",
    "guarantee_credit",
    "housing_benefit_applicable_income",
    "housing_benefit_applicable_income_disregard",
    "housing_benefit_applicable_income_childcare_element",
    "housing_benefit_tariff_income",
    "in_receipt_of_guarantee_credit",
    "in_receipt_of_savings_credit_only",
    "pension_credit_income",
    "pension_credit",
    "council_tax_reduction_devolved_working_age",
    "council_tax_reduction_working_age_applicable_income",
    "council_tax_reduction_working_age_applicable_amount",
    "council_tax_reduction_working_age_unearned_income",
    "council_tax_reduction_working_age_earnings_disregard",
    "council_tax_reduction_working_age_earned_income",
    "council_tax_reduction_working_age_passported",
    *OTHER_COUNTED_BENEFITS,
]
PERSON_VARIABLES = [
    "carers_allowance",
    "carers_allowance_pre_overlap",
    "carer_support_payment",
    "carer_support_payment_pre_overlap",
    "scottish_carer_supplement",
    INCOME_TAX,
    HB_TAX,
    "national_insurance",
]
# Read each person's actual relief facts before comparing benefit units.
# Retain the debit as well as the receipt so an election-direction swap cannot
# disappear in a benefit-unit total (ITA 2007 s 55B(1), (6)).
INCOME_TESTED_RELIEF_FACTS = (
    "personal_allowance",
    "marriage_allowance",
    "marriage_allowance_relinquished",
)
CLAIMS = (True, False)
# A Scottish pensioner carer with no State Pension: across the private pension
# grid this family moves between the general rules and savings credit only.
SAVINGS_CREDIT_CARER = dict(
    pension_age=True,
    adults=[dict(age=80, state_pension=0.0)],
    carer=0,
    by_hours=True,
    country="SCOTLAND",
    council_tax=2_000.0,
)
# A Scottish working-age carer whose contributory ESA (96.15 a week) reduces
# Carer Support Payment to nil: on the devolved route the claim brings only
# the carer premium, so it can raise the reduction.
ESA_OVERLAP_CARER = dict(
    pension_age=False,
    adults=[dict(age=40, employment_income=0.0, esa_contrib_reported=5_000.0)],
    carer=0,
    by_hours=True,
    country="SCOTLAND",
    council_tax=2_000.0,
)
# A Scottish pensioner carer whose State Pension reduces Carer Support Payment
# to nil: on the shared formula too, the claim brings only the carer premium.
STATE_PENSION_OVERLAP_CARER = dict(
    pension_age=True,
    adults=[dict(age=70, state_pension=6_000.0)],
    carer=0,
    by_hours=True,
    country="SCOTLAND",
    council_tax=2_000.0,
)


def money(high):
    return st.floats(0, high, allow_nan=False, allow_infinity=False)


@st.composite
def family(draw, countries=("SCOTLAND",)):
    pension_age = draw(st.booleans())
    adults = []
    for _ in range(draw(st.integers(1, 2))):
        if pension_age:
            adult = dict(
                age=draw(st.integers(67, 95)),
                state_pension=draw(money(15_000)),
            )
        else:
            adult = dict(
                age=draw(st.integers(25, 60)),
                employment_income=draw(st.one_of(st.just(0.0), money(30_000))),
            )
        adults.append(adult)
    return dict(
        pension_age=pension_age,
        adults=adults,
        carer=draw(st.integers(0, len(adults) - 1)),
        # The carer qualifies either by caring hours or by a reported award.
        by_hours=draw(st.booleans()),
        country=draw(st.sampled_from(countries)),
        council_tax=draw(st.floats(500, 3_000, allow_nan=False)),
    )


def situation(families):
    """Each family at each private pension, claiming and not claiming."""
    people, benunits, households = {}, {}, {}
    for i, fam in enumerate(families):
        for k, pension in enumerate(PENSIONS):
            for c, claims in enumerate(CLAIMS):
                names = []
                for j, a in enumerate(fam["adults"]):
                    name = f"p{i}_{k}_{c}_{j}"
                    person = {
                        "age": {YEAR: a["age"]},
                        # The drawn adults are the claimant and partner,
                        # however far apart their ages; the age presumption
                        # alone would read a partner 20 or more years younger
                        # as the claimant's child.
                        "is_claimant_or_partner": {YEAR: True},
                        "state_pension": {YEAR: a.get("state_pension", 0.0)},
                        "employment_income": {YEAR: a.get("employment_income", 0.0)},
                        # All private pension goes to the first adult.
                        "private_pension_income": {YEAR: float(pension) * (j == 0)},
                    }
                    if "esa_contrib_reported" in a:
                        person["esa_contrib_reported"] = {
                            YEAR: a["esa_contrib_reported"]
                        }
                    if j == fam["carer"]:
                        # Keep the carer's pay within the Carer's Allowance
                        # earnings limit (£204 a week in 2026-27), so the
                        # carer stays entitled; £10,000 is £192 a week.
                        person["employment_income"] = {
                            YEAR: min(a.get("employment_income", 0.0), 10_000.0)
                        }
                        if fam["by_hours"]:
                            person["care_hours"] = {YEAR: 35}
                        else:
                            person["carers_allowance_reported"] = {YEAR: 1}
                        person["would_claim_carers_allowance"] = {YEAR: claims}
                    people[name] = person
                    names.append(name)
                benunits[f"b{i}_{k}_{c}"] = {
                    "members": names,
                    "would_claim_uc": {YEAR: False},
                }
                households[f"h{i}_{k}_{c}"] = {
                    "members": names,
                    "country": {YEAR: fam["country"]},
                    "region": {YEAR: REGIONS[fam["country"]]},
                    "council_tax": {YEAR: fam["council_tax"]},
                    "savings": {YEAR: 0.0},
                }
    return {"people": people, "benunits": benunits, "households": households}


def grid(families, reform=None):
    """Arrays indexed by family, private pension and whether the carer claims
    (index 0 claims, index 1 does not)."""
    simulation = Simulation(situation=situation(families), reform=reform)
    shape = (len(families), len(PENSIONS), len(CLAIMS))
    g = {
        variable: np.asarray(simulation.calculate(variable, YEAR)).reshape(shape)
        for variable in BENUNIT_VARIABLES
    }
    for variable in PERSON_VARIABLES:
        values = simulation.calculate(variable, YEAR, map_to="benunit")
        g[variable] = np.asarray(values).reshape(shape)
    g["other_counted_benefits"] = sum(g[v] for v in OTHER_COUNTED_BENEFITS)
    # Council Tax Reduction income before the taxes deducted from it and apart
    # from the other benefits it counts.
    g["income_before_tax"] = (
        g["council_tax_reduction_applicable_income"]
        + g[CTR_TAX]
        - g["other_counted_benefits"]
    )
    # Cells whose Council Tax Reduction income follows the general rules, not
    # the Pension Credit routes of SSI 2012/319 regs 24 and 25.
    g["general_rules"] = ~(
        g["in_receipt_of_guarantee_credit"].astype(bool)
        | g["in_receipt_of_savings_credit_only"].astype(bool)
    )
    # Cells on the devolved working-age route, and those on the shared
    # formula.
    g["devolved"] = g["council_tax_reduction_devolved_working_age"].astype(bool)
    g["shared"] = ~g["devolved"]
    # These are actual individual PA/MA facts, independent of the CTR result.
    g["relief_facts"] = np.column_stack(
        [
            simulation.calculate(variable, YEAR)
            for variable in INCOME_TESTED_RELIEF_FACTS
        ]
    ).copy()
    g["person_benunit"] = simulation.populations["benunit"].members_entity_id.copy()
    return g


def unchanged_income_tested_reliefs(g, without):
    """A grid cell qualifies only if every member's actual PA/MA facts agree."""
    np.testing.assert_array_equal(g["person_benunit"], without["person_benunit"])
    changed = np.any(g["relief_facts"] != without["relief_facts"], axis=1)
    changed_by_benunit = np.zeros(g["shared"].size, dtype=bool)
    np.logical_or.at(changed_by_benunit, g["person_benunit"], changed)
    return ~changed_by_benunit.reshape(g["shared"].shape)


def partial(g, i):
    """Where the award is neither nil nor the whole council tax bill."""
    award = g["council_tax_benefit"][i]
    return (award > 0.01) & (award < np.max(award) - 0.01)


def income_other_than_earnings(g):
    """Working-age income less net earnings after the disregard."""
    return (
        g["council_tax_reduction_working_age_applicable_income"]
        - g["council_tax_reduction_working_age_earned_income"]
        + g["council_tax_reduction_working_age_earnings_disregard"]
    )


def check_devolved_carer_claim(g, i, fam):
    """Invariant 5: claiming Carer Support Payment on the devolved
    working-age route."""
    devolved = g["devolved"][i, :, 0] & g["devolved"][i, :, 1]
    if not devolved.any():
        return
    # The scheme follows the family's ages, not the claim.
    assert np.all(g["devolved"][i, :, 0] == g["devolved"][i, :, 1]), fam
    unearned = g["council_tax_reduction_working_age_unearned_income"][i]
    paid = g["carer_support_payment"][i, :, 0]
    pre_overlap = g["carer_support_payment_pre_overlap"][i, :, 0]
    assert np.allclose(
        (unearned[:, 0] - unearned[:, 1])[devolved], paid[devolved], atol=0.01
    ), (fam, unearned)
    # The claim is a full award before any overlapping-benefit reduction,
    # which never adds to it.
    assert np.allclose(pre_overlap[devolved], CARER_SUPPORT_PAYMENT, atol=0.01), fam
    assert np.all((paid <= pre_overlap + 0.01)[devolved]), fam
    income = g["council_tax_reduction_working_age_applicable_income"][i]
    passported = g["council_tax_reduction_working_age_passported"][i].astype(bool)
    assessed = devolved & ~passported[:, 0] & ~passported[:, 1]
    other_income = income_other_than_earnings(g)[i]
    other_income_rise = other_income[:, 0] - other_income[:, 1]
    assert np.allclose(other_income_rise[assessed], paid[assessed], atol=0.05), (
        fam,
        other_income_rise[assessed],
        paid[assessed],
    )
    amount = g["council_tax_reduction_working_age_applicable_amount"][i]
    amount_rise = amount[:, 0] - amount[:, 1]
    assert np.allclose(amount_rise[devolved], SCOTTISH_CARER_PREMIUM, atol=0.01), (
        fam,
        amount_rise[devolved],
    )
    award = g["council_tax_benefit"][i]
    excess_rise = (income[:, 0] - amount[:, 0]) - (income[:, 1] - amount[:, 1])
    fall = award[:, 1] - award[:, 0]
    # The award moves against the excess of working-age income over the
    # applicable amount. Where an overlapping benefit cuts the payment below
    # the carer premium, claiming raises the reduction.
    assert np.all((fall >= -0.01)[assessed & (excess_rise > 0)]), fam
    assert np.all((fall <= 0.01)[assessed & (excess_rise < 0)]), fam
    both_partial = partial(g, i)[:, 0] & partial(g, i)[:, 1] & assessed
    assert np.allclose(
        fall[both_partial], WITHDRAWAL_RATE * excess_rise[both_partial], atol=0.05
    ), (fam, fall[both_partial], excess_rise[both_partial])


@PROPERTY_SETTINGS
@given(st.lists(family(), min_size=1, max_size=3))
@example([SAVINGS_CREDIT_CARER])
@example([ESA_OVERLAP_CARER])
@example([STATE_PENSION_OVERLAP_CARER])
def test_council_tax_reduction_income_counts_the_carer_support_payment_component(
    families,
):
    g = grid(families)
    income = g["council_tax_reduction_applicable_income"]
    award = g["council_tax_benefit"]
    for i, fam in enumerate(families):
        claimed, unclaimed = g["carer_support_payment_pre_overlap"][i].T
        assert np.allclose(claimed, CARER_SUPPORT_PAYMENT, atol=0.01), fam
        assert np.all(unclaimed == 0), fam
        # The supplement is paid in full in each week some Carer Support
        # Payment is paid after any overlapping-benefit reduction.
        paid = g["carer_support_payment"][i, :, 0]
        assert np.allclose(
            g["scottish_carer_supplement"][i, :, 0],
            SCOTTISH_CARER_SUPPLEMENT * (paid > 0),
            atol=0.01,
        ), fam
        assert np.all(g["carers_allowance"][i] == 0), fam
        # Invariant 1 on the shared formula: both runs on it, and only where
        # the zero floor on income does not bind in either run and both runs
        # follow the general rules.
        shared = g["shared"][i, :, 0] & g["shared"][i, :, 1]
        general = g["general_rules"][i, :, 0] & g["general_rules"][i, :, 1] & shared
        compared = (income[i, :, 0] > 0) & (income[i, :, 1] > 0) & general
        # At the top of the pension grid every family on the shared formula
        # follows the general rules with positive income, so the comparison
        # is never empty.
        assert compared.any() or not shared.any(), fam
        check_devolved_carer_claim(g, i, fam)
        rise = g["income_before_tax"][i, :, 0] - g["income_before_tax"][i, :, 1]
        assert np.allclose(rise[compared], paid[compared], atol=0.05), (
            fam,
            rise[compared],
            paid[compared],
        )
        both_partial = partial(g, i)[:, 0] & partial(g, i)[:, 1] & general
        amount = g["council_tax_reduction_applicable_amount"][i]
        excess_rise = (income[i, :, 0] - amount[:, 0]) - (
            income[i, :, 1] - amount[:, 1]
        )
        fall = award[i, :, 1] - award[i, :, 0]
        # The award moves against the excess of income over the applicable
        # amount. Where an overlapping benefit cuts the payment below the
        # carer premium, claiming raises the reduction.
        assert np.all((fall >= -0.01)[general & (excess_rise > 0)]), fam
        assert np.all((fall <= 0.01)[general & (excess_rise < 0)]), fam
        assert np.allclose(
            fall[both_partial],
            WITHDRAWAL_RATE * excess_rise[both_partial],
            atol=0.05,
        ), (fam, fall[both_partial], excess_rise[both_partial])


@PROPERTY_SETTINGS
@given(st.lists(family(), min_size=1, max_size=3))
@example([SAVINGS_CREDIT_CARER])
def test_council_tax_reduction_income_ignores_the_scottish_carer_supplement(
    families,
):
    g = grid(families)
    without = grid(families, reform=NO_SCOTTISH_CARER_SUPPLEMENT)
    same_reliefs = unchanged_income_tested_reliefs(g, without)
    for i, fam in enumerate(families):
        # The carer claims in column 0; the supplement is paid where some
        # Carer Support Payment is paid.
        paid = g["carer_support_payment"][i, :, 0] > 0
        assert np.all((g["scottish_carer_supplement"][i, :, 0] > 0) == paid), fam
        assert np.all(without["scottish_carer_supplement"][i] == 0), fam
        for variable in [
            "carer_support_payment",
            "carer_support_payment_pre_overlap",
            "other_counted_benefits",
        ]:
            assert np.allclose(g[variable][i], without[variable][i], atol=0.01), (
                fam,
                variable,
            )
        # Invariant 6: on the devolved working-age route the supplement
        # reaches neither the unearned income nor the applicable amount, and
        # moves the income only through net earnings.
        devolved = g["devolved"][i] & without["devolved"][i]
        assert np.all(g["devolved"][i] == without["devolved"][i]), fam
        for variable in [
            "council_tax_reduction_working_age_unearned_income",
            "council_tax_reduction_working_age_applicable_amount",
        ]:
            assert np.allclose(
                g[variable][i][devolved], without[variable][i][devolved], atol=0.01
            ), (fam, variable)
        assert np.allclose(
            income_other_than_earnings(g)[i][devolved],
            income_other_than_earnings(without)[i][devolved],
            atol=0.05,
        ), fam
        same_earnings = devolved & np.isclose(
            g["council_tax_reduction_working_age_earned_income"][i],
            without["council_tax_reduction_working_age_earned_income"][i],
            atol=0.01,
        )
        for variable in [
            "council_tax_reduction_working_age_applicable_income",
            "council_tax_benefit",
        ]:
            assert np.allclose(
                g[variable][i][same_earnings],
                without[variable][i][same_earnings],
                atol=0.01,
            ), (fam, variable)
        # Invariant 2 on the shared formula: both runs on it, and only where
        # the zero floor on income does not bind in either run and both runs
        # follow the general rules.
        shared = g["shared"][i] & without["shared"][i]
        income = g["council_tax_reduction_applicable_income"][i]
        income_without = without["council_tax_reduction_applicable_income"][i]
        # Where both runs are on the shared formula and follow the general
        # rules.
        general = g["general_rules"][i] & without["general_rules"][i] & shared
        assert general.any() or not shared.any(), fam
        # The supplement reaches the income only through the deduction.
        assert np.allclose(
            (income + g[CTR_TAX][i])[general],
            (income_without + without[CTR_TAX][i])[general],
            atol=0.01,
        ), (fam, income[general], income_without[general])
        has_earnings = any(a.get("employment_income", 0.0) > 0 for a in fam["adults"])
        award = g["council_tax_benefit"][i]
        award_without = without["council_tax_benefit"][i]
        # The supplement never lowers the award, even on the Pension Credit
        # routes (whose income follows invariant 4).
        assert np.all(award >= award_without - 0.01), fam
        if not has_earnings:
            # The supplement can change an actual MA election and the donor's
            # PA debit. The pensioner counterfactual retains those facts; only
            # unchanged individual facts imply the no-earnings invariance.
            unchanged = general & same_reliefs[i]
            assert np.allclose(
                income[unchanged], income_without[unchanged], atol=0.01
            ), (
                fam,
                income[general],
                income_without[general],
            )
            assert np.allclose(award[unchanged], award_without[unchanged], atol=0.01), (
                fam
            )
        # Without a claim there is no supplement, so nothing moves.
        assert np.allclose(
            income[:, 1][shared[:, 1]], income_without[:, 1][shared[:, 1]], atol=0.01
        ), fam


@PROPERTY_SETTINGS
@given(st.lists(family(countries=tuple(REGIONS)), min_size=1, max_size=3))
@example([STATE_PENSION_OVERLAP_CARER])
def test_council_tax_reduction_and_housing_benefit_assess_the_same_carer_income(
    families,
):
    g = grid(families)
    for i, fam in enumerate(families):
        carer_benefit = (
            g["carers_allowance_pre_overlap"][i]
            + g["carer_support_payment_pre_overlap"][i]
        )
        assert np.all(carer_benefit[:, 0] > 0), fam
        ctr_income = g["council_tax_reduction_applicable_income"][i]
        hb_income = g["housing_benefit_applicable_income"][i]
        # Guarantee Credit passports pension-age Housing Benefit to nil
        # income; the zero floors must not bind.
        passported = fam["pension_age"] & (g["guarantee_credit"][i] > 0)
        compared = (
            ~passported & g["general_rules"][i] & (hb_income > 0) & (ctr_income > 0)
        )
        assert compared.any(), fam
        hb_before_adjustments = (
            hb_income
            + g["housing_benefit_applicable_income_disregard"][i]
            + g["housing_benefit_applicable_income_childcare_element"][i]
            - g["housing_benefit_tariff_income"][i]
        )
        # Housing Benefit deducts the liability less the tax on the Scottish
        # Carer Supplement, which it doesn't count; Council Tax Reduction the
        # tax and National Insurance its scheme allows.
        tax_only_hb_deducts = g[HB_TAX][i] + g["national_insurance"][i] - g[CTR_TAX][i]
        ctr_after_hb_tax = ctr_income - tax_only_hb_deducts
        assert np.allclose(
            hb_before_adjustments[compared], ctr_after_hb_tax[compared], atol=0.05
        ), (fam, hb_before_adjustments[compared], ctr_after_hb_tax[compared])


@PROPERTY_SETTINGS
@given(st.lists(family(), min_size=1, max_size=3))
@example([SAVINGS_CREDIT_CARER])
def test_council_tax_reduction_income_on_the_pension_credit_routes(families):
    g = grid(families)
    for i, fam in enumerate(families):
        income = g["council_tax_reduction_applicable_income"][i]
        guarantee = g["in_receipt_of_guarantee_credit"][i].astype(bool)
        savings_only = g["in_receipt_of_savings_credit_only"][i].astype(bool)
        assert not np.any(guarantee & savings_only), fam
        assert np.all(income[guarantee] == 0), fam
        expected = g["pension_credit_income"][i] + g["pension_credit"][i]
        assert np.allclose(income[savings_only], expected[savings_only], atol=0.01), (
            fam,
            income[savings_only],
            expected[savings_only],
        )


# The exact second family of the CI counterexample. At £8,000 private pension,
# the taxable supplement makes a transfer from the other pensioner worthwhile.
MARRIAGE_ALLOWANCE_DONOR_CARER = dict(
    pension_age=True,
    adults=[
        dict(age=81, state_pension=0.0),
        dict(age=67, state_pension=11_713.697603691182),
    ],
    carer=0,
    by_hours=False,
    country="SCOTLAND",
    council_tax=500.0,
)


def test_pensioner_supplement_preserves_tax_on_the_marriage_allowance_donor():
    """SSI 2012/319 reg31(12) deducts the donor's tax on counted State Pension.

    ITA 2007 s55B(4)-(6) transfers £1,260 and cuts the donor's £12,570 PA.
    The donor's £403.6976 taxable State Pension bears the Scottish starter
    rate,19%. The recipient's credit covers their own tax in full. Without
    the supplement both incomes are below PA and there is no election.
    """
    family = MARRIAGE_ALLOWANCE_DONOR_CARER
    g = grid([family])
    without = grid([family], reform=NO_SCOTTISH_CARER_SUPPLEMENT)
    pension_index = int(np.flatnonzero(PENSIONS == 8_000)[0])
    cell = (0, pension_index, 0)
    members = g["person_benunit"] == np.ravel_multi_index(cell, g["shared"].shape)
    np.testing.assert_array_equal(
        g["relief_facts"][members], [[12_570, 1_260, 0], [11_310, 0, 1_260]]
    )
    np.testing.assert_array_equal(
        without["relief_facts"][members], [[12_570, 0, 0], [12_570, 0, 0]]
    )
    assert not unchanged_income_tested_reliefs(g, without)[cell]
    assert g["general_rules"][cell] and without["general_rules"][cell]
    expected_tax = (family["adults"][1]["state_pension"] - (12_570 - 1_260)) * 0.19
    counted_income = (
        8_000 + family["adults"][1]["state_pension"] + CARER_SUPPORT_PAYMENT
    )
    for result in (g, without):
        np.testing.assert_allclose(
            result["income_before_tax"][cell], counted_income, atol=0.01, rtol=0
        )
    np.testing.assert_allclose(g[CTR_TAX][cell], expected_tax, atol=0.01, rtol=0)
    assert without[CTR_TAX][cell] == 0
    np.testing.assert_allclose(
        g["council_tax_reduction_applicable_income"][cell],
        counted_income - expected_tax,
        atol=0.01,
        rtol=0,
    )
    np.testing.assert_allclose(
        without["council_tax_reduction_applicable_income"][cell],
        counted_income,
        atol=0.01,
        rtol=0,
    )
    for result in (g, without):
        assert 0 < result["council_tax_benefit"][cell] < family["council_tax"]
    np.testing.assert_allclose(
        g["council_tax_benefit"][cell] - without["council_tax_benefit"][cell],
        WITHDRAWAL_RATE * expected_tax,
        atol=0.01,
        rtol=0,
    )


def test_no_earnings_supplement_invariance_when_individual_reliefs_are_unchanged():
    """No-election and unchanged-election cells retain the original invariant."""
    for family in (
        SAVINGS_CREDIT_CARER,
        {**MARRIAGE_ALLOWANCE_DONOR_CARER, "council_tax": 2_000.0},
    ):
        g = grid([family])
        without = grid([family], reform=NO_SCOTTISH_CARER_SUPPLEMENT)
        same = unchanged_income_tested_reliefs(g, without)
        general = g["general_rules"] & without["general_rules"] & g["shared"]
        compared = general & same
        assert compared.any()
        if family is SAVINGS_CREDIT_CARER:
            assert same.all()
            np.testing.assert_array_equal(g["relief_facts"][:, 1:], 0)
        else:
            # Both runs elect at £10,000: keep this couple in the comparison.
            cell = (0, int(np.flatnonzero(PENSIONS == 10_000)[0]), 0)
            assert compared[cell]
            assert g[CTR_TAX][cell] > 0
            assert 0 < g["council_tax_benefit"][cell] < family["council_tax"]
        for variable in (
            "council_tax_reduction_applicable_income",
            "council_tax_benefit",
        ):
            np.testing.assert_allclose(
                g[variable][compared], without[variable][compared], atol=0.01, rtol=0
            )
