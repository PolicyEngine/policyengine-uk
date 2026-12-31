"""Working-age Housing Benefit, SI 2006/213 Sch 3 para 13(9)."""

import pytest

from policyengine_uk import Simulation

LCW = "uc_limited_capability_for_work"
WRA = "uc_limited_capability_for_WRA"
NAMED = "is_housing_benefit_claimant"
ANSWER = "housing_benefit_claimant_has_limited_capability_for_work"


def claims(year, *families, together=False):
    def dated(values):
        return {key: {year: value} for key, value in values.items()}

    people, units, homes = {}, {}, {}
    for i, (adults, answers) in enumerate(families):
        members = []
        for j, facts in enumerate(adults):
            name = f"p{i}_{j}"
            members.append(name)
            people[name] = dated(facts)
        units[f"b{i}"] = {
            "members": members,
            **dated(
                {"would_claim_uc": False, "is_married": len(adults) == 2, **answers}
            ),
        }
        home = homes.setdefault(
            "shared" if together else f"h{i}",
            {
                "members": [],
                **dated(
                    dict(
                        region="LONDON",
                        tenure_type="RENT_FROM_COUNCIL",
                        num_bedrooms=1,
                        rent=7000,
                    )
                ),
            },
        )
        home["members"].extend(members)
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    return lambda name: sim.calculate(name, year)


@pytest.mark.parametrize("year, expected", [(2015, 4381.9300), (2024, 5308.0500)])
@pytest.mark.parametrize("assessment", [LCW, WRA])
@pytest.mark.parametrize("reverse", [False, True])
def test_named_claimant(year, expected, assessment, reverse):
    claimant = {
        "age": 42,
        "housing_benefit_reported": 1,
        "private_pension_income": 10000,
        "pip_m": 21.80 * 52 if year == 2015 else 28.70 * 52,
        NAMED: True,
        assessment: True,
    }
    partner = {"age": 40}
    pair = [partner, claimant] if reverse else [claimant, partner]
    result = claims(year, (pair, {}), (pair, {ANSWER: False}))
    # Reg 71: 7000 - 65% of income above 52 x £114.85 or £142.25.
    # With the premium add £45.95 or £60.60 per week, capped at rent.
    # Sch 3 para 15(1)(a): LCWRA adds 65% x 52 x £22.60 or £29.75
    # to the award unless the family rules out limited capability.
    if assessment == WRA:
        expected = 5145.8100 if year == 2015 else 6313.6000
    assert result("housing_benefit") == pytest.approx(
        [expected, 5935.0400 if year == 2015 else 7000.0000], abs=0.001
    )


def test_who_can_claim():
    first = {"age": 42, "is_disabled_for_benefits": True, "housing_benefit_reported": 1}
    second = {"age": 40}
    assessed = {**first, LCW: True}
    partner = {**second, WRA: True}
    result = claims(
        2024,
        ([{**first, NAMED: True}, partner], {}),
        ([assessed, second], {}),
        ([assessed, partner], {}),
        ([first, second], {}),
        ([{**first, LCW: False, WRA: False, NAMED: False}, second], {}),
        ([first, second, {"age": 21, WRA: True, NAMED: True}], {"is_married": True}),
        ([assessed], {}),
        ([first, second], {ANSWER: True}),
    )
    # Sch 3: 52 x (£142.25 plus £60.60 if available), single 52 x £90.50.
    # Nobody is named in the third couple. The partner's claim gives the
    # higher amount: 52 x (£142.25 + £29.75) (paras 13(9) and 15(1)(a)).
    assert result("housing_benefit_applicable_amount") == pytest.approx(
        [
            10548.2000,
            10548.2000,
            8944.0000,
            10548.2000,
            10548.2000,
            10548.2000,
            4706.0000,
            7397.0000,
        ],
        abs=0.001,
    )
    assert not result(
        "council_tax_reduction_applicant_has_limited_capability_for_work"
    )[6]


@pytest.mark.parametrize("reverse", [False, True])
def test_unnamed_couple_takes_the_higher_claim(reverse):
    first = {"age": 42, "is_disabled_for_benefits": True, "housing_benefit_reported": 1}
    second = {"age": 40, "private_pension_income": 8_900}
    pairs = [
        # Both assessed. The second member's claim: 52 x (£142.25 + £29.75).
        ({**first, "pip_m": 1_492.40, LCW: True}, {**second, WRA: True}),
        # The first member claims without a decision and keeps £60.60.
        (first, {**second, WRA: True}),
        # Only the first member is assessed. The second one's claim keeps it.
        ({**first, WRA: True}, second),
    ]
    result = claims(2024, *((pair[::-1] if reverse else pair, {}) for pair in pairs))
    assert result("housing_benefit_applicable_amount") == pytest.approx(
        [8944.0000, 10548.2000, 10548.2000], abs=0.001
    )
    assert result("housing_benefit") == pytest.approx([7000.0000] * 3, abs=0.001)


def test_two_families_share_one_home():
    pair = [
        {"age": 42, NAMED: True, LCW: True, "is_disabled_for_benefits": True},
        {"age": 40},
    ]
    result = claims(2024, (pair, {ANSWER: False}), (pair, {}), together=True)
    assert result("housing_benefit_special_earnings_disregard_eligible").tolist() == [
        True,
        False,
    ]


@pytest.mark.parametrize("pay", [519.99, 520, 520.01, 1039.99, 1040, 1040.01])
def test_partner_pay(pay):
    claimant = {"age": 42, NAMED: True, LCW: True, "pip_m": 1492.40}
    pair = [claimant, {"age": 40, "employment_income": pay}]
    result = claims(2024, (pair, {}), (pair, {ANSWER: False}))
    # Sch 4 paras 3 and 7: UC alone does not establish ESA group membership.
    # £10 x 52 without the premium, £20 x 52 with it, capped at pay.
    assert result("housing_benefit_special_earnings_disregard") == pytest.approx(
        [min(pay, 520.0000), min(pay, 1040.0000)], abs=0.001
    )


def test_pension_age_keeps_qualifying_receipt():
    claimant = {"age": 75, NAMED: True, WRA: True, "pip_m": 1492.40}
    result = claims(2024, ([claimant], {}))
    assert result("housing_benefit_pension_age_regulations_apply")[0]
    assert result("housing_benefit_special_earnings_disregard_eligible")[0]
