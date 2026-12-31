"""SI 2006/213 Sch 3 para 15(1)(a) and SR 2006/405 Sch 4 para 15(1)(a)."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_hb_uc_assessment import ANSWER, LCW, NAMED, WRA, claims


def award(year, pension, region="LONDON", rent=7000, credits=False, partner_share=0):
    claimant = dict(
        age=42,
        housing_benefit_reported=5200,
        private_pension_income=pension - partner_share,
        pip_m=1398.80,
        is_housing_benefit_claimant=True,
        uc_limited_capability_for_WRA=True,
    )
    if credits:
        claimant["receives_limited_capability_for_work_credits"] = True
    partner = dict(age=40, private_pension_income=partner_share)
    members = ["claimant", "partner"]
    family = dict(
        is_married=True,
        would_claim_uc=False,
        would_claim_housing_benefit=True,
        would_claim_IS=False,
        would_claim_council_tax_reduction=True,
    )
    home = dict(
        region=region, tenure_type="RENT_FROM_COUNCIL", num_bedrooms=1, rent=rent
    )

    def dated(values):
        return {key: {year: value} for key, value in values.items()}

    sim = Simulation(
        situation={
            "people": {"claimant": dated(claimant), "partner": dated(partner)},
            "benunits": {"family": {"members": members, **dated(family)}},
            "households": {"home": {"members": members, **dated(home)}},
        }
    )
    return tuple(
        sim.calculate(name, year)[0]
        for name in ("housing_benefit_applicable_amount", "housing_benefit")
    )


@pytest.mark.parametrize("region", ["LONDON", "NORTHERN_IRELAND"])
@pytest.mark.parametrize(
    "year, pension, applicable, benefit",
    [
        # 52 x (133.30 + 27.90), then rent less 65% of excess pension.
        (2023, 8500, 8382.4000, 6923.5600),
        (2023, 10000, 8382.4000, 5948.5600),
        # 52 x (150.15 + 31.40).
        (2026, 10000, 9440.6000, 6636.3900),
    ],
)
def test_claimant_without_esa(region, year, pension, applicable, benefit):
    assert award(year, pension, region) == pytest.approx(
        (applicable, benefit), abs=0.001
    )


def test_credits_alone_do_not_establish_support_component():
    assert award(2023, 10000, credits=True) == pytest.approx(
        (8382.4000, 5948.5600), abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_assessed_person(reverse):
    first = {"age": 42, "housing_benefit_reported": 1}
    second = {"age": 40}
    assessed = {**first, WRA: True}
    named = {**assessed, NAMED: True}

    def pair(a, b=second, **answers):
        return ([b, a] if reverse else [a, b], answers)

    result = claims(
        2023,
        pair(named),
        pair({**first, NAMED: True}, {**second, WRA: True}),
        pair(assessed),
        pair(assessed, {**second, WRA: True}),
        pair(named, **{ANSWER: False}),
        pair(named, **{ANSWER: True}),
        pair({**first, NAMED: False, LCW: False, WRA: False}),
        pair({**first, NAMED: True, LCW: True}),
        ([assessed], {}),
    )
    # Without a disability award the base is 52 x 133.30. Single 52 x (84.80 + 19.55).
    # Nobody is named in the third pair, so the assessed member's claim counts.
    assert result("housing_benefit_applicable_amount") == pytest.approx(
        [
            8382.4000,
            6931.6000,
            8382.4000,
            8382.4000,
            6931.6000,
            8382.4000,
            6931.6000,
            6931.6000,
            5426.2000,
        ],
        abs=0.001,
    )


def test_calculated_decision_is_not_evidence():
    adult = {"age": 42, "is_disabled_for_benefits": True, "housing_benefit_reported": 1}
    result = claims(2023, ([adult, {"age": 40}], {ANSWER: True}))
    assert result(WRA)[0]
    assert result("housing_benefit_applicable_amount")[0] == pytest.approx(
        6931.6000, abs=0.001
    )


def test_one_enhanced_premium():
    adult = {"age": 42, "housing_benefit_reported": 1, NAMED: True, WRA: True}
    pip = {**adult, "pip_dl": 101.75 * 52}
    esa = {
        **adult,
        "esa_contrib_reported": 6734,
        "esa_includes_support_component": True,
    }
    result = claims(2023, ([pip, {"age": 40}], {}), ([esa, {"age": 40}], {}))
    # Only the support award adds another 52 x 44.70.
    assert result("housing_benefit_applicable_amount") == pytest.approx(
        [8382.4000, 10706.8000], abs=0.001
    )


@pytest.mark.parametrize(
    "pension, benefit",
    [
        (8382.39, 4575.7400),
        (8382.40, 4575.7400),
        (8382.41, 4575.7335),
        # Regs 75 and 80(8): 4575.74 - 65% x 7000 = 52 x 0.495,
        # just enough to round to the weekly 50p payment minimum.
        (15382.39, 25.7465),
        (15382.40, 25.7400),
        (15382.41, 0.0000),
    ],
)
def test_pension_limits(pension, benefit):
    # Split the pension so both adults stay below the income tax allowance.
    result = award(2023, pension, rent=4575.74, partner_share=7000)
    assert result[1] == pytest.approx(benefit, abs=0.001)
