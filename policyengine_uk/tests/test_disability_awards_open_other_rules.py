"""An entered disability award opens the rules that turn on it (#3407).

UC Regs 2013 reg 24(2)(a) gives the lower disabled child addition for a child
or young person entitled to DLA, PIP or a Scottish equivalent. SI 2006/213 Sch
3 paras 12 and 13 list the benefits that give Housing Benefit's disability
premium, and Sch 4 para 17(2)(b)(iv) and (v) give a disabled worker the
additional earnings disregard on the same conditions (SI 2006/214 Sch 4 paras
5(1) and 9(2)(b)(iv) at pension age). SI 2006/213 reg 28(13) defines a disabled
child for its childcare costs, and SI 2015/448 reg 5(5) for Tax-Free Childcare.
These awards can meet a disability condition without the generic input.
The age, work, claimant and other entitlement conditions still apply.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

YEARS = range(2015, 2027)
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
# Monthly lower and higher amounts, UC Regs 2013 reg 36, 15 April each year.
LOWER = {
    2019: 126.11,
    2020: 128.25,
    2021: 128.89,
    2022: 132.89,
    2023: 146.31,
    2024: 156.11,
    2025: 158.76,
    2026: 164.79,
}
PREMIUM_AWARDS = {
    "dla care": {"dla_sc_category": "LOWER"},
    "dla mobility": {"dla_m_category": "LOWER"},
    "pip daily living": {"pip_dl_category": "STANDARD"},
    "pip mobility": {"pip_m_category": "STANDARD"},
    "afip": {"armed_forces_independence_payment": 9_000},
    "attendance allowance": {"attendance_allowance": 3_000},
    "sda": {"sda": 4_000},
    "incapacity benefit": {"incapacity_benefit": 4_000},
}


def simulate(families, year, reform=None, one_household=False):
    """One simulation of families, each a (members, region) pair and its own
    benefit unit. With one_household they all live together."""
    people, benunits, households = {}, {}, {}
    for i, (members, region) in enumerate(families):
        names = [f"p{i}_{j}" for j in range(len(members))]
        for name, member in zip(names, members):
            people[name] = {key: {year: value} for key, value in member.items()}
        benunits[f"b{i}"] = {"members": names}
        if one_household and i:
            households["h0"]["members"] += names
        else:
            households[f"h{i}"] = {"members": list(names), "region": {year: region}}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


PARENT = {"age": 35}


def child(age=8, **award):
    return {"age": age, **award}


@pytest.mark.parametrize("year", sorted(LOWER))
def test_a_child_on_dla_gets_the_lower_addition_in_every_nation(year):
    families = [
        ([PARENT, child(**award)], region)
        for region in REGIONS
        for award in (
            {},
            {"dla_sc_category": "MIDDLE"},
            {"dla_sc_category": "LOWER"},
            {"dla_m_category": "LOWER"},
        )
    ]
    simulation = simulate(families, year)
    result = simulation.calculate("uc_individual_disabled_child_element", year)
    for i in range(len(families)):
        expected = 0 if i % 4 == 0 else LOWER[year] * 12
        assert result[2 * i] == 0
        assert result[2 * i + 1] == pytest.approx(expected, abs=0.02)


def test_household_in_the_issue():
    families = [
        ([PARENT, child()], "LONDON"),
        ([PARENT, child(dla_sc_category="MIDDLE")], "LONDON"),
    ]
    award = simulate(families, 2026).calculate("universal_credit", 2026)
    assert list(award) == pytest.approx([8_746.08, 10_723.56], abs=0.02)


@pytest.mark.parametrize("year", [2015, 2020, 2026])
def test_the_higher_addition_still_replaces_the_lower(year):
    families = [([PARENT, child(dla_sc_category="HIGHER")], r) for r in REGIONS]
    simulation = simulate(families, year)
    lower = simulation.calculate("uc_individual_disabled_child_element", year)
    higher = simulation.calculate("uc_individual_severely_disabled_child_element", year)
    assert not lower.any()
    assert (higher[1::2] > 0).all()


def test_a_young_person_on_pip_counts_and_an_adult_does_not():
    student = child(
        age=17, current_education="UPPER_SECONDARY", pip_dl_category="STANDARD"
    )
    families = [
        ([PARENT, student], "LONDON"),
        ([{**PARENT, "pip_dl_category": "STANDARD"}, child()], "LONDON"),
    ]
    result = simulate(families, 2026).calculate(
        "uc_individual_disabled_child_element", 2026
    )
    assert list(result) == pytest.approx([0, 164.79 * 12, 0, 0], abs=0.02)


def test_another_familys_child_does_not_count():
    families = [
        ([PARENT, child()], "LONDON"),
        ([PARENT, child(dla_sc_category="MIDDLE")], "LONDON"),
    ]
    result = simulate(families, 2026, one_household=True).calculate(
        "uc_disability_elements", 2026
    )
    assert list(result) == pytest.approx([0, 164.79 * 12], abs=0.02)


@pytest.mark.parametrize("amount", [0, -100])
def test_no_award_or_a_negative_one_opens_nothing(amount):
    families = [
        ([{**PARENT, "pip": amount}, child(dla=amount)], "LONDON"),
    ]
    simulation = simulate(families, 2026)
    assert not simulation.calculate("uc_individual_disabled_child_element", 2026).any()
    assert simulation.calculate("disability_premium", 2026)[0] == 0


def test_a_reform_to_the_list_changes_who_gets_the_addition():
    path = "gov.dwp.universal_credit.elements.child.disabled.qualifying_benefits"
    families = [([PARENT, child(dla_sc_category="MIDDLE")], "LONDON")]
    result = simulate(families, 2026, reform={path: {"2026": ["pip"]}}).calculate(
        "uc_disability_elements", 2026
    )
    assert result[0] == 0


@pytest.mark.parametrize("year", [2015, 2019, 2022, 2026])
def test_each_listed_benefit_gives_the_disability_premium(year):
    # SI 2006/213 Sch 3 Part 4 single and couple rates, checked against the
    # input that already worked rather than typed in for every year.
    families = [([PARENT], "LONDON"), ([PARENT, PARENT], "LONDON")]
    flag = {**PARENT, "is_disabled_for_benefits": True}
    families += [([flag], "LONDON"), ([PARENT, flag], "LONDON")]
    for region in REGIONS:
        for award in PREMIUM_AWARDS.values():
            families.append(([{**PARENT, **award}], region))
            families.append(([PARENT, {**PARENT, **award}], region))
    result = simulate(families, year).calculate("disability_premium", year)
    assert result[0] == result[1] == 0
    single, couple = result[2], result[3]
    assert 0 < single < couple
    for i, (members, region) in enumerate(families[4:], start=4):
        pre_pip = (
            region == "NORTHERN_IRELAND"
            and year < 2017
            and any(key.startswith("pip_") for key in members[-1])
        )
        assert result[i] == (0 if pre_pip else single if len(members) == 1 else couple)


def test_the_premium_is_44_85_and_64_pounds_a_week_in_2026():
    # GOV.UK, Disability premiums: what you'll get.
    award = {**PARENT, "pip_dl_category": "STANDARD"}
    families = [([award], "LONDON"), ([award, PARENT], "LONDON")]
    result = simulate(families, 2026).calculate("disability_premium", 2026)
    assert list(result) == pytest.approx([44.85 * 52, 64.00 * 52], abs=0.02)


def test_a_child_or_another_adult_does_not_bring_the_premium():
    families = [
        ([PARENT, child(dla_sc_category="MIDDLE")], "LONDON"),
        ([{**PARENT, "pip_dl_category": "STANDARD"}], "LONDON"),
    ]
    result = simulate(families, 2026, one_household=True).calculate(
        "disability_premium", 2026
    )
    assert list(result) == pytest.approx([0, 44.85 * 52], abs=0.02)


@pytest.mark.parametrize("year", [2018, 2026])
def test_tax_free_childcare_treats_a_child_on_dla_as_disabled(year):
    # Reg 5: to the September after 11, or after 16 if disabled.
    children = [
        child(age=13),
        child(age=13, dla_m_category="LOWER"),
        child(age=16, armed_forces_independence_payment=100),
        child(age=17, dla_m_category="LOWER"),
    ]
    simulation = simulate([([PARENT, c], "LONDON") for c in children], year)
    result = simulation.calculate("tax_free_childcare_child_age_eligible", year)
    assert list(result[1::2]) == [False, True, True, False]


def test_tax_free_childcare_doubles_the_most_for_a_child_on_dla():
    # The family's other conditions are entered as met.
    costs = {"childcare_expenses": 30_000, "tax_free_childcare_qualifying_child": True}
    simulation = Simulation(
        situation={
            "people": {
                "plain": {k: {2026: v} for k, v in child(**costs).items()},
                "disabled": {
                    k: {2026: v}
                    for k, v in child(**costs, dla_sc_category="MIDDLE").items()
                },
            },
            "benunits": {
                "b": {
                    "members": ["plain", "disabled"],
                    "tax_free_childcare_eligible": {2026: True},
                }
            },
            "households": {"h": {"members": ["plain", "disabled"]}},
        }
    )
    result = simulation.calculate("tax_free_childcare", 2026)
    # Childcare Payments Act 2014: £500 a quarter, £1,000 for a disabled child.
    assert list(result) == pytest.approx([2_000, 4_000], abs=0.02)


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.sampled_from(list(YEARS)),
    cases=st.lists(
        st.tuples(
            st.sampled_from(REGIONS),
            st.integers(5, 15),
            st.sampled_from(["NONE", "LOWER", "MIDDLE", "HIGHER"]),
            st.sampled_from(["NONE", "LOWER", "HIGHER"]),
            st.booleans(),
        ),
        min_size=8,
        max_size=30,
    ),
)
def test_a_child_with_any_award_gets_exactly_one_addition(year, cases):
    families = [
        (
            [
                PARENT,
                child(
                    age=age,
                    dla_sc_category=care,
                    dla_m_category=mobility,
                    is_blind=blind,
                ),
            ],
            region,
        )
        for region, age, care, mobility, blind in cases
    ]
    simulation = simulate(families, year)
    lower = simulation.calculate("uc_individual_disabled_child_element", year)
    higher = simulation.calculate("uc_individual_severely_disabled_child_element", year)
    for i, (_, _, care, mobility, blind) in enumerate(cases):
        wants_higher = care == "HIGHER" or blind
        wants_lower = not wants_higher and (care != "NONE" or mobility != "NONE")
        assert (higher[2 * i + 1] > 0) == wants_higher
        assert (lower[2 * i + 1] > 0) == wants_lower
        assert lower[2 * i] == higher[2 * i] == 0


def test_only_a_member_under_pension_age_brings_the_premium():
    # GOV.UK: "You or your partner must be under pension credit age and either
    # registered blind or getting" a listed benefit.
    award = {"dla_sc_category": "HIGHER"}
    families = [
        ([{"age": 60}, {"age": 70, **award}], "LONDON"),
        ([{"age": 60, **award}, {"age": 70}], "LONDON"),
        ([{"age": 60, "is_blind": True}, {"age": 70}], "LONDON"),
        ([{"age": 60}, {"age": 70, "is_blind": True}], "LONDON"),
    ]
    result = simulate(families, 2026).calculate("disability_premium", 2026)
    assert list(result) == pytest.approx([0, 64.00 * 52, 64.00 * 52, 0], abs=0.02)


def test_scottish_children_keep_tax_free_childcare_terms_after_transfer():
    # GOV.UK lists Child and Adult Disability Payment for Scotland.
    for year in (2024, 2026):
        families = [([PARENT, child(age=14, dla_sc_category="MIDDLE")], "SCOTLAND")]
        simulation = simulate(families, year)
        if year == 2026:
            assert simulation.calculate("child_disability_payment", year)[1] > 0
        eligible = simulation.calculate("tax_free_childcare_child_age_eligible", year)
        assert eligible[1]


def test_a_negative_input_does_not_cancel_another_award():
    person = {**PARENT, "sda_reported": -100, "incapacity_benefit": 50}
    result = simulate([([person], "LONDON")], 2026).calculate(
        "disability_premium", 2026
    )
    assert list(result) == pytest.approx([44.85 * 52], abs=0.02)


def test_housing_benefit_of_a_worker_on_pip():
    # 2024-25, no other income. Pay of £13,000 less tax of £86.00 and National
    # Insurance of £34.40 is £12,879.60. PIP's mobility part gives the premium:
    # an applicable amount of (£90.50 + £42.50) x 52 = £6,916. It also gives
    # disregards of £20 and £17.10 a week, £1,929.20 in all.
    # £7,000 rent - 65% x (£12,879.60 - £1,929.20 - £6,916) = £4,377.64.
    worker = {
        "age": 40,
        "employment_income": 13_000,
        "weekly_hours": 20,
        "housing_benefit_reported": 1,
    }
    people = {
        "plain": worker,
        "pip": {**worker, "pip_m_category": "STANDARD"},
        "15 hours": {**worker, "pip_m_category": "STANDARD", "weekly_hours": 15},
    }
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {2024: value} for key, value in person.items()}
                for name, person in people.items()
            },
            "benunits": {
                name: {"members": [name], "would_claim_uc": {2024: False}}
                for name in people
            },
            "households": {
                name: {
                    "members": [name],
                    "region": {2024: "NORTH_EAST"},
                    "rent": {2024: 7_000},
                    "tenure_type": {2024: "RENT_FROM_COUNCIL"},
                }
                for name in people
            },
        }
    )
    award = simulation.calculate("housing_benefit", 2024)
    # Without PIP: £4,706 applicable amount and a £5 disregard. At 15 hours the
    # worker has the premium and its £20, but not the £17.10.
    assert list(award) == pytest.approx([1_856.16, 4_377.64, 3_799.66], abs=0.02)


MEETS_WORK_CONDITION = "meets_housing_benefit_additional_earnings_disregard_conditions"


@pytest.mark.parametrize("year", [2015, 2022, 2026])
def test_each_listed_benefit_gives_a_worker_the_additional_disregard(year):
    families, expected = [], []
    for region in REGIONS:
        for award in PREMIUM_AWARDS.values():
            for hours in (16, 15.9):
                families.append(([{**PARENT, "weekly_hours": hours, **award}], region))
                pre_pip = (
                    region == "NORTHERN_IRELAND"
                    and year < 2017
                    and any(key.startswith("pip_") for key in award)
                )
                expected.append(hours == 16 and not pre_pip)
            # The person with the award must be the one who works.
            families.append(
                ([{**PARENT, "weekly_hours": 16}, {**PARENT, **award}], region)
            )
            expected.append(False)
    result = simulate(families, year).calculate(MEETS_WORK_CONDITION, year)
    assert list(result) == expected


@pytest.mark.parametrize("pension_age_rules", [False, True])
def test_the_premiums_age_limit_is_only_in_the_working_age_regulations(
    pension_age_rules,
):
    worker = {"age": 70, "weekly_hours": 16, "attendance_allowance": 3_000}
    simulation = simulate([([worker], region) for region in REGIONS], 2026)
    simulation.set_input(
        "housing_benefit_pension_age_regulations_apply",
        2026,
        [pension_age_rules] * len(REGIONS),
    )
    result = simulation.calculate(MEETS_WORK_CONDITION, 2026)
    assert list(result) == [pension_age_rules] * len(REGIONS)


@pytest.mark.parametrize("year", [2015, 2020, 2026])
def test_an_award_raises_housing_benefits_childcare_age_limit(year):
    # Reg 28(6): to the September after the 15th birthday, or after the 16th.
    pupil = {"current_education": "UPPER_SECONDARY"}
    awards = [
        {},
        {"dla_m_category": "LOWER"},
        {"pip_dl_category": "STANDARD"},
        {"armed_forces_independence_payment": 100},
    ]
    families = [
        ([PARENT, child(age=age, **pupil, **award)], region)
        for region in REGIONS
        for age in (15, 16, 17)
        for award in awards
    ]
    result = simulate(families, year).calculate(
        "num_relevant_children_for_housing_benefit_childcare", year
    )
    expected = ([1] * 4 + [0, 1, 1, 1] + [0] * 4) * len(REGIONS)
    if year == 2015:
        # NI SR 2006/405 reg 25(13) did not yet include PIP.
        expected[REGIONS.index("NORTHERN_IRELAND") * 12 + 6] = 0
    assert list(result) == expected


def test_limited_capability_for_work_rules_the_premium_out():
    """SI 2006/213 Sch 3 para 13(9) bars the claimant, so a couple can claim
    through a partner without limited capability (para 12(b)(ii))."""
    adult = {"age": 40, "is_claimant_or_partner": True}
    pip = {**adult, "pip_m_category": "STANDARD"}
    esa = {"esa_contrib_reported": 4_000}
    credits = {"receives_limited_capability_for_work_credits": True}
    families = [
        ([pip], 1),
        ([{**pip, **esa}], 0),
        ([{**pip, "esa_income_reported": 4_000}], 0),
        ([{**pip, **credits}], 0),
        ([{**pip, "esa_contrib_reported": 0}], 1),
        ([{**pip, **esa}, adult], 1),
        ([{**pip, **esa}, {**adult, **esa}], 0),
        # The generic disability input still counts.
        ([{**pip, **esa, "is_disabled_for_benefits": True}], 1),
    ]
    simulation = simulate([(members, "LONDON") for members, _ in families], 2024)
    counted = simulation.calculate(
        "num_disabled_claimants_or_partners_for_legacy_benefits", 2024
    )
    assert counted.tolist() == [expected for _, expected in families]


def test_a_neighbours_allowance_does_not_rule_the_premium_out():
    pip = {"age": 40, "pip_m_category": "STANDARD"}
    families = [
        ([pip], "LONDON"),
        ([{**pip, "esa_contrib_reported": 4_000}], "LONDON"),
    ]
    simulation = simulate(families, 2024, one_household=True)
    premium = simulation.calculate("disability_premium", 2024)
    assert (premium > 0).tolist() == [True, False]


def test_a_negative_award_does_not_cancel_a_childs_other_award():
    disabled = {"child_disability_payment": 1_000, "dla": -2_000}
    simulation = simulate(
        [
            ([PARENT, child(**disabled)], "SCOTLAND"),
            ([PARENT, child(16, **disabled)], "SCOTLAND"),
        ],
        2024,
    )
    lower = simulation.calculate("uc_individual_disabled_child_element", 2024)
    assert lower[1] == pytest.approx(LOWER[2024] * 12, abs=0.02)
    assert simulation.calculate("tax_free_childcare_child_age_eligible", 2024)[3]


def scottish_premium(people, year, region="SCOTLAND"):
    adults = [{"is_claimant_or_partner": True, "age": 40, **p} for p in people]
    simulation = simulate([(adults, region)], year)
    return simulation.calculate(
        "council_tax_reduction_working_age_adult_premiums", year
    )[0]


@pytest.mark.parametrize(
    "year, partner_bars",
    [(2022, False), (2023, True), (2025, True)],
)
def test_limited_capability_and_scottish_council_tax_reduction(year, partner_bars):
    # On Universal Credit, whose own assessment counts. A partner's bars the
    # premium from 3 November 2022 (SSI 2022/271 reg 3(2)(c)), first
    # reflected in the annual April snapshot for 2023.
    pip = {"pip_m_category": "STANDARD"}
    limited = {"uc_limited_capability_for_work": True}
    assert scottish_premium([pip], year) > 0
    assert scottish_premium([{**pip, **limited}], year) == 0
    assert scottish_premium([pip, {}], year) > 0
    assert (scottish_premium([pip, limited], year) == 0) == partner_bars
    assert (scottish_premium([{**pip, **limited}, {}], year) == 0) == partner_bars
    # The bar on a partner's limited capability is Scotland's alone.
    assert scottish_premium([pip, limited], year, "WALES") > 0


def test_only_a_universal_credit_award_lets_a_partner_bar_the_scottish_premium():
    year = 2025
    adult = {"age": 40, "is_claimant_or_partner": True}
    pip = {**adult, "pip_m_category": "STANDARD"}
    limited = {**adult, "uc_limited_capability_for_work": True}
    not_joint = {**limited, "uc_is_ineligible_partner": True}
    # A joint award, no award, and an award to the first partner alone.
    cases = [(limited, True, False), (limited, False, True), (not_joint, True, True)]
    people, benunits, homes = {}, {}, {}
    for i, (partner, claims, _) in enumerate(cases):
        names = [f"a{i}", f"b{i}"]
        for name, facts in zip(names, [pip, partner]):
            people[name] = {key: {year: value} for key, value in facts.items()}
        benunits[f"family{i}"] = {"members": names, "would_claim_uc": {year: claims}}
        homes[f"home{i}"] = {"members": names, "region": {year: "SCOTLAND"}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": homes}
    )
    premium = simulation.calculate(
        "council_tax_reduction_working_age_adult_premiums", year
    )
    assert (premium > 0).tolist() == [expected for *_, expected in cases]


def test_credits_for_incapacity_do_not_rule_the_premium_out():
    credits = {"age": 40, "receives_limited_capability_for_work_credits": True}
    families = [
        ([{**credits, "incapacity_benefit": 9_000}], "LONDON"),
        ([{**credits, "sda_reported": 1}], "LONDON"),
        ([{**credits, "sda": 4_000}], "LONDON"),
        ([{**credits, "pip_m_category": "STANDARD"}], "LONDON"),
    ]
    premium = simulate(families, 2015).calculate("disability_premium", 2015)
    assert (premium > 0).tolist() == [True, True, True, False]


def test_a_household_head_who_applies_alone_is_the_one_tested():
    year = 2024
    pip = {"pip_m_category": "STANDARD"}
    esa = {"esa_contrib_reported": 4_000}
    cases = [(pip, {}, True), (pip, esa, True), ({**pip, **esa}, {}, False)]
    people, benunits, homes = {}, {}, {}
    for i, (gran, couple, _) in enumerate(cases):
        members = {
            f"gran{i}": {"age": 60, "is_household_head": True, **gran},
            f"mother{i}": {"age": 25, "is_claimant_or_partner": True, **couple},
            f"father{i}": {"age": 25, "is_claimant_or_partner": True, **couple},
            f"baby{i}": {"age": 1},
        }
        people |= {
            name: {key: {year: value} for key, value in facts.items()}
            for name, facts in members.items()
        }
        benunits[f"family{i}"] = {"members": list(members)}
        homes[f"home{i}"] = {"members": list(members), "region": {year: "WALES"}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": homes}
    )
    assert simulation.calculate("council_tax_reduction_head_applies_alone", year).all()
    premium = simulation.calculate(
        "council_tax_reduction_working_age_adult_premiums", year
    )
    assert (premium > 0).tolist() == [expected for *_, expected in cases]


def test_abolishing_severe_disablement_allowance_ends_its_premium():
    class abolish(Reform):
        def apply(self):
            self.neutralize_variable("sda")

    families = [([{"age": 50, "sda_reported": 1}], "LONDON")]
    premium = simulate(families, 2026).calculate("disability_premium", 2026)
    assert premium[0] == pytest.approx(44.85 * 52, abs=0.02)
    reformed = simulate(families, 2026, reform=abolish)
    assert reformed.calculate("disability_premium", 2026)[0] == 0


def test_ctr_respects_replacement_disability_premium():
    from policyengine_uk.model_api import Variable

    class disability_premium(Variable):
        def formula(benunit, period, parameters):
            return benunit("is_single", period) * 100

    class replace_premium(Reform):
        def apply(self):
            self.update_variable(disability_premium)

    families = [
        ([dict(age=40)], "WALES"),
        ([dict(age=40, is_disabled_for_benefits=True), dict(age=41)], "WALES"),
    ]
    sim = simulate(families, 2026, reform=replace_premium)
    assert sim.calculate("disability_premium", 2026).tolist() == [100, 0]
    assert sim.calculate(
        "council_tax_reduction_working_age_adult_premiums", 2026
    ).tolist() == pytest.approx([44.85 * 52, 0], abs=0.02)
