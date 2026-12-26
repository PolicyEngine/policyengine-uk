"""Properties of the Scottish and Welsh working-age council tax reduction.

Invariants, for any working-age family in Scotland or Wales:

1. The award is between 0 and the council tax liability.
2. Wales, Universal Credit: the award does not depend on the rent, given a
   housing costs element. The element sits in both the applicable amount
   (the UC maximum amount, WSI 2013/3029 Sch 6 para 3) and the income (the
   award, para 9), so it cancels. Benefit-capped awards are excluded: the cap
   lowers the award but not the maximum amount. A family without housing
   costs is also excluded, intentionally: gaining a housing costs element
   lowers the UC work allowance (UC Regs 2013 reg 22), which changes the
   award by more than the element.
3. Universal Credit, both countries: the award never rises with the
   claimant's earnings. In Wales excess income is the Secretary of State's
   income plus the award less the maximum amount, which rises by at least 45p
   for each £1 of net earnings. In Scotland only the child and childcare
   elements of the award count (SSI 2021/249 reg 57(1)(p)), so income rises
   by at least 45p for each £1 as well.
4. A claimant on income-related ESA and not on Universal Credit gets the
   maximum reduction whatever their earnings (SSI 2021/249 reg 13(11); WSI
   2013/3029 Sch 9 para 8): the whole liability less any deductions for
   non-dependants (reg 79(1); Sch 6 para 4(1)). The generated families have
   explicit roles and no non-dependants, so the award is the whole
   liability. The YAML cases cover a passported claimant's adult son.
5. The childcare cap depends on how many children have relevant childcare
   charges paid in respect of them (WSI 2013/3029 Sch 6 para 20(3); SSI
   2021/249 regs 38(4) and 42(4)). So a family whose charges sit on one child
   gets the same deduction however many other children it has. Without
   Universal Credit the deduction stays the same; a Scottish family with
   Universal Credit never deducts more than the one-child cap.
6. Scotland, without Universal Credit: the applicant's income falls by
   exactly the childcare deduction while it stays above zero, so the
   deduction reduces unearned income as well as earnings (SSI 2021/249 reg
   38(2)). The only other effect of the charges is through the earnings
   disregard: the £17.10 additional disregard needs earnings that cover the
   charges, and from April 2022 only employed earnings qualify, so the
   disregard never changes for a family with no employed earnings.
7. For a family whose taxed income is pay and a private pension, the tax the
   route takes on earnings (uc_income_tax_on_earnings) and the tax it takes on
   counted unearned income (council_tax_reduction_working_age_unearned_income_tax)
   add to the family's income tax, so a Step 6 tax reduction neither disappears
   nor counts twice.

Each example puts every family and its variants in one simulation, so the
formulas also run on arrays with several benefit units and households.
"""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

YEAR = 2026
REGIONS = ["SCOTLAND", "WALES"]


@st.composite
def families(draw):
    region = draw(st.sampled_from(REGIONS))
    couple = draw(st.booleans())
    children = draw(st.integers(0, 3))
    # Roles are explicit. Without them, of two adults at least 20 years
    # apart, the younger is presumed to be the elder's child
    # (is_claimant_or_partner) and can become a non-dependant.
    people = [
        {
            "age": draw(st.integers(18, 60)),
            "employment_income": draw(st.floats(0, 40_000)),
            "weekly_hours": draw(st.sampled_from([0, 10, 20, 35])),
            "council_tax_benefit_reported": 100,
            "is_claimant_or_partner": True,
        }
    ]
    if couple:
        people.append(
            {
                "age": draw(st.integers(18, 60)),
                "employment_income": draw(st.floats(0, 20_000)),
                "is_claimant_or_partner": True,
            }
        )
    for _ in range(children):
        people.append(
            {"age": draw(st.integers(0, 15)), "is_claimant_or_partner": False}
        )
    return {
        "region": region,
        "people": people,
        "would_claim_uc": draw(st.booleans()),
        "rent": draw(st.floats(0, 12_000)),
        "council_tax": draw(st.floats(500, 3_500)),
        "savings": draw(st.floats(0, 15_000)),
        "esa_income": 0,
    }


def situation(units):
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        names = []
        for j, inputs in enumerate(unit["people"]):
            name = f"p{i}_{j}"
            people[name] = {k: {YEAR: v} for k, v in inputs.items()}
            names.append(name)
        benunits[f"b{i}"] = {
            "members": names,
            "would_claim_uc": {YEAR: unit["would_claim_uc"]},
            "esa_income": {YEAR: unit["esa_income"]},
        }
        households[f"h{i}"] = {
            "members": names,
            "region": {YEAR: unit["region"]},
            "country": {YEAR: unit["region"]},
            "rent": {YEAR: unit["rent"]},
            "council_tax": {YEAR: unit["council_tax"]},
            "savings": {YEAR: unit["savings"]},
        }
    return {"people": people, "benunits": benunits, "households": households}


def with_earnings_raised(unit, amount):
    people = [dict(p) for p in unit["people"]]
    people[0]["employment_income"] = people[0]["employment_income"] + amount
    return {**unit, "people": people}


SETTINGS = settings(
    max_examples=20,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


@SETTINGS
@given(st.lists(families(), min_size=1, max_size=5), st.floats(100, 5_000))
def test_devolved_working_age_award_properties(units, raise_by):
    n = len(units)
    variants = (
        units
        + [{**u, "rent": u["rent"] * 2 + 1_000} for u in units]
        + [with_earnings_raised(u, raise_by) for u in units]
    )
    sim = Simulation(situation=situation(variants))
    award = sim.calculate("simulated_council_tax_reduction_benunit", YEAR)
    working_age = sim.calculate("council_tax_reduction_devolved_working_age", YEAR)
    has_uc = sim.calculate(
        "council_tax_reduction_working_age_has_universal_credit", YEAR
    )
    capped = sim.calculate("benefit_cap_reduction", YEAR) > 0
    housing = sim.calculate("uc_housing_costs_element", YEAR) > 0
    liability = sim.calculate(
        "council_tax_reduction_maximum_eligible_liability", YEAR, map_to="benunit"
    )
    for i in range(n):
        assert working_age[i], units[i]
        # 1. Bounds.
        assert -0.01 <= award[i] <= liability[i] + 0.01, units[i]
        # 2. Wales UC: the rent cancels.
        rent_i = n + i
        if (
            units[i]["region"] == "WALES"
            and housing[i]
            and housing[rent_i]
            and has_uc[i]
            and has_uc[rent_i]
            and not capped[i]
            and not capped[rent_i]
        ):
            assert abs(award[i] - award[rent_i]) < 0.01, units[i]
        # 3. UC: more earnings never raise the award.
        earn_i = 2 * n + i
        if has_uc[i] and has_uc[earn_i] and not capped[i] and not capped[earn_i]:
            assert award[earn_i] <= award[i] + 0.01, units[i]


@SETTINGS
@given(st.lists(families(), min_size=1, max_size=5))
def test_income_related_esa_passports_to_the_full_liability(units):
    passported = [
        {**u, "would_claim_uc": False, "esa_income": 4_000, "savings": 0} for u in units
    ]
    sim = Simulation(situation=situation(passported))
    award = sim.calculate("simulated_council_tax_reduction_benunit", YEAR)
    liability = sim.calculate(
        "council_tax_reduction_maximum_eligible_liability", YEAR, map_to="benunit"
    )
    flag = sim.calculate("council_tax_reduction_working_age_passported", YEAR)
    # The maximum reduction is the liability less any non-dependant
    # deductions (reg 79(1); Sch 6 para 4(1)), and these families have none.
    deductions = sim.calculate("council_tax_reduction_non_dep_deductions", YEAR)
    assert flag.all()
    assert np.allclose(deductions, 0)
    assert np.allclose(award, liability, atol=0.01)


@SETTINGS
@given(
    st.lists(
        st.tuples(
            st.sampled_from(REGIONS),
            st.booleans(),
            st.integers(0, 60_000),
            st.integers(0, 40_000),
        ),
        min_size=1,
        max_size=8,
    )
)
def test_tax_on_earnings_and_on_a_pension_add_to_the_income_tax(rows):
    # Invariant 7. A partner with no income gives a basic-rate earner Marriage
    # Allowance, a Step 6 tax reduction.
    units = []
    for region, couple, pay, pension in rows:
        people = [
            {
                "age": 40,
                "employment_income": pay,
                "private_pension_income": pension,
                "council_tax_benefit_reported": 100,
            }
        ]
        if couple:
            people.append({"age": 40})
        units.append(
            {
                "region": region,
                "people": people,
                "would_claim_uc": False,
                "rent": 0,
                "council_tax": 1_800,
                "savings": 0,
                "esa_income": 0,
            }
        )
    sim = Simulation(situation=situation(units))
    income_tax = sim.calculate("income_tax", YEAR, map_to="benunit")
    on_earnings = sim.calculate("uc_income_tax_on_earnings", YEAR, map_to="benunit")
    on_unearned = sim.calculate(
        "council_tax_reduction_working_age_unearned_income_tax", YEAR
    )
    np.testing.assert_allclose(on_earnings + on_unearned, income_tax, atol=0.01)


def welsh_universal_credit_family(earnings, rent, statutory_maternity_pay=0):
    return {
        "region": "WALES",
        "people": [
            {
                "age": 30,
                "employment_income": earnings,
                "weekly_hours": 30,
                "council_tax_benefit_reported": 100,
            },
            {"age": 30, "statutory_maternity_pay": statutory_maternity_pay},
            {"age": 0},
        ],
        "would_claim_uc": True,
        "rent": rent,
        "council_tax": 1_800,
        "savings": 0,
        "esa_income": 0,
    }


def test_welsh_universal_credit_uses_the_universal_credit_income_figure():
    """Wales with Universal Credit (WSI 2013/3029 Sch 6 paras 3 and 9).

    The applicable amount is the UC maximum amount, and income is the
    Secretary of State's income figure for the award plus the award. Earnings
    are therefore whatever the UC model counts, statutory pay included or
    not, so CTR and UC can never disagree on them. Differential check against
    the UC variables, with and without statutory maternity pay.
    """
    units = [
        welsh_universal_credit_family(6_000, 6_000),
        welsh_universal_credit_family(6_000, 6_000, statutory_maternity_pay=5_000),
        welsh_universal_credit_family(8_000, 6_000),
    ]
    sim = Simulation(situation=situation(units))
    earnings = sim.calculate("council_tax_reduction_working_age_earned_income", YEAR)
    uc_earnings = sim.calculate("uc_individual_earned_income", YEAR, map_to="benunit")
    award = sim.calculate(
        "council_tax_reduction_working_age_universal_credit_award", YEAR
    )
    income = sim.calculate("council_tax_reduction_working_age_applicable_income", YEAR)
    applicable_amount = sim.calculate(
        "council_tax_reduction_working_age_applicable_amount", YEAR
    )
    assert sim.calculate(
        "council_tax_reduction_working_age_has_universal_credit", YEAR
    ).all()
    assert np.allclose(earnings, uc_earnings, atol=0.01)
    assert np.allclose(
        income,
        earnings + sim.calculate("uc_unearned_income", YEAR) + award,
        atol=0.01,
    )
    assert np.allclose(
        applicable_amount, sim.calculate("uc_maximum_amount", YEAR), atol=0.01
    )


def test_welsh_universal_credit_partial_award_does_not_depend_on_rent():
    """A targeted case for property 2, where the award is partial.

    Couple with a baby, £11,000 earnings (above the benefit cap's earnings
    exemption) and rent of £6,000 or £13,000. The housing element raises both
    the maximum amount and the award, so excess income, 0.45 x 11,000 + 0.55
    x 5,124 work allowance = 7,768.20, and the award, 1,800 - 0.2 x 7,768.20
    = 246.36, are the same at either rent.
    """
    units = [
        welsh_universal_credit_family(11_000, 6_000),
        welsh_universal_credit_family(11_000, 13_000),
    ]
    sim = Simulation(situation=situation(units))
    award = sim.calculate("simulated_council_tax_reduction_benunit", YEAR)
    assert sim.calculate("benefit_cap_reduction", YEAR).max() == 0
    assert np.allclose(award, 246.36, atol=0.01)


def test_welsh_fixed_amounts_start_with_the_2013_scheme():
    """Wales's fixed working-age amounts apply from 1 April 2013, when the
    Council Tax Reduction Schemes (Prescribed Requirements) (Wales)
    Regulations 2012 (W.S.I. 2012/3144) set them. A parameter read before its
    first date takes its earliest value, so check the first dates."""
    from policyengine_uk.system import system

    wales = system.parameters.gov.local_authorities.wales.council_tax_reduction
    first = {
        "working_age.earnings_disregard.single": 5,
        "working_age.earnings_disregard.couple": 10,
        "working_age.earnings_disregard.lone_parent": 25,
        "working_age.earnings_disregard.disability_or_carer": 20,
        "working_age.earnings_disregard.additional": 17.10,
        "means_test.tariff_income.working_age.threshold": 6_000,
        "means_test.tariff_income.working_age.step": 250,
        "means_test.tariff_income.working_age.amount": 1,
        "working_age.childcare.maximum_one_child": 175,
        "working_age.childcare.maximum_two_or_more_children": 300,
    }
    for name, value in first.items():
        parameter = wales.get_child(name)
        earliest = parameter.values_list[-1]
        assert earliest.instant_str == "2013-04-01", name
        assert earliest.value == value, name


def test_welsh_universal_credit_rent_cancels_only_given_housing_costs():
    """Property 2's boundary, executed: an 18-year-old lone parent with a baby
    and £21,462 earnings on Universal Credit in Wales. At rents of £1,000 and
    £6,000 the housing costs element cancels and the award is the same; with
    no rent the work allowance is the higher one (UC Regs 2013 reg 22), the
    award is larger and so is the income CTR counts, so the reduction is
    lower. Intended, not a defect."""

    def family(rent):
        return {
            "region": "WALES",
            "people": [
                {
                    "age": 18,
                    "employment_income": 21_462,
                    "council_tax_benefit_reported": 100,
                },
                {"age": 0},
            ],
            "would_claim_uc": True,
            "rent": rent,
            "council_tax": 2_400,
            "savings": 0,
            "esa_income": 0,
        }

    sim = Simulation(situation=situation([family(0), family(1_000), family(6_000)]))
    award = sim.calculate("simulated_council_tax_reduction_benunit", YEAR)
    work_allowance = sim.calculate("uc_work_allowance", YEAR)
    assert work_allowance[0] > work_allowance[1] == work_allowance[2]
    assert abs(award[1] - award[2]) < 0.01
    assert award[0] < award[1]


@st.composite
def childcare_families(draw, region=None, universal_credit=None):
    region = region or draw(st.sampled_from(REGIONS))
    couple = draw(st.booleans())
    hours = st.sampled_from([0, 16, 30, 40])
    people = [
        {
            "age": draw(st.integers(25, 60)),
            "employment_income": draw(st.sampled_from([0, 4_000, 15_000, 35_000])),
            "self_employment_income": draw(st.floats(0, 25_000)),
            "private_pension_income": draw(st.floats(0, 20_000)),
            "weekly_hours": draw(hours),
            "council_tax_benefit_reported": 100,
        }
    ]
    if couple:
        people.append(
            {
                "age": draw(st.integers(25, 60)),
                "employment_income": draw(st.floats(0, 20_000)),
                "weekly_hours": draw(hours),
            }
        )
    people.append(
        {
            "age": draw(st.integers(0, 12)),
            "childcare_expenses": draw(st.floats(0, 30_000)),
        }
    )
    return {
        "region": region,
        "people": people,
        "would_claim_uc": (
            draw(st.booleans()) if universal_credit is None else universal_credit
        ),
        "rent": 0,
        "council_tax": draw(st.floats(500, 3_500)),
        "savings": draw(st.floats(0, 15_000)),
        "esa_income": 0,
    }


def with_other_children(unit, ages):
    return {**unit, "people": unit["people"] + [{"age": age} for age in ages]}


def without_charges(unit):
    people = [dict(p) for p in unit["people"]]
    people[-1]["childcare_expenses"] = 0
    return {**unit, "people": people}


@SETTINGS
@given(
    st.lists(childcare_families(), min_size=1, max_size=5),
    st.lists(st.integers(0, 15), min_size=1, max_size=3),
)
def test_childcare_cap_ignores_children_without_charges(units, other_ages):
    n = len(units)
    variants = units + [with_other_children(u, other_ages) for u in units]
    sim = Simulation(situation=situation(variants))
    deduction = sim.calculate(
        "council_tax_reduction_working_age_childcare_deduction", YEAR
    )
    has_uc = sim.calculate(
        "council_tax_reduction_working_age_has_universal_credit", YEAR
    )
    # This property uses a year with one rate throughout. A year such as
    # 2023 needs the separate interval checks in test_scottish_uc_childcare_cap_dates.
    start, stop = f"{YEAR}-04-01", f"{YEAR + 1}-04-01"
    scotland = sim.tax_benefit_system.parameters.gov.local_authorities.scotland
    childcare = scotland.council_tax_reduction.working_age.childcare
    cap = childcare.universal_credit_maximum_one_child
    assert all(
        rate.value == cap(start)
        for rate in cap.values_list
        if start < rate.instant_str < stop
    )
    scottish_uc_one_child_cap = cap(start) * 52
    for i in range(n):
        j = n + i
        if has_uc[i] != has_uc[j]:
            continue
        if not has_uc[i]:
            # 5. Without UC, the other children leave the deduction as it is.
            assert abs(deduction[j] - deduction[i]) < 0.01, (units[i], other_ages)
        elif units[i]["region"] == "SCOTLAND":
            # 5. With UC, the one-child cap holds whatever the family size.
            assert deduction[j] <= scottish_uc_one_child_cap + 0.01, (
                units[i],
                other_ages,
            )


@SETTINGS
@given(
    st.lists(
        childcare_families(region="SCOTLAND", universal_credit=False),
        min_size=1,
        max_size=5,
    )
)
def test_scottish_childcare_comes_off_earned_and_unearned_income(units):
    n = len(units)
    variants = units + [without_charges(u) for u in units]
    sim = Simulation(situation=situation(variants))
    income = sim.calculate("council_tax_reduction_working_age_applicable_income", YEAR)
    deduction = sim.calculate(
        "council_tax_reduction_working_age_childcare_deduction", YEAR
    )
    disregard = sim.calculate(
        "council_tax_reduction_working_age_earnings_disregard", YEAR
    )
    has_uc = sim.calculate(
        "council_tax_reduction_working_age_has_universal_credit", YEAR
    )
    passported = sim.calculate("council_tax_reduction_working_age_passported", YEAR)
    for i in range(n):
        j = n + i
        if has_uc[i] or passported[i]:
            continue
        employed = sum(p.get("employment_income", 0) for p in units[i]["people"])
        if employed == 0:
            assert abs(disregard[i] - disregard[j]) < 0.01, units[i]
        # 6. Income falls by the deduction, net of any change in the
        # disregard, while it stays above zero; it never falls below zero.
        assert income[i] >= 0, units[i]
        if income[i] > 0.01:
            expected = deduction[i] + disregard[i] - disregard[j]
            assert abs((income[j] - income[i]) - expected) < 0.02, units[i]
