"""SI 1979/597 regs 4 and 12, SSI 2023/302 regs 14A and 16."""

import pytest

from policyengine_uk import Simulation


def carer(year, region, weeks=26, earnings=0, **extras):
    facts = dict(
        age=41,
        care_hours=40,
        cares_for_severely_disabled_person=True,
        would_claim_carers_allowance=True,
        jsa_contrib_use_assessed_award=True,
        jsa_contrib_assessed_conditions_met=True,
        would_claim_jsa_contrib=True,
        jsa_contrib_assessed_payable_weeks=weeks,
        jsa_contrib_assessed_weekly_net_earnings=earnings,
    )
    facts.update(extras)
    return Simulation(
        situation={
            "people": {"p": {k: {year: v} for k, v in facts.items()}},
            "benunits": {"b": {"members": ["p"], "would_claim_uc": {year: False}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "region": {year: region},
                    "tenure_type": {year: "OWNED_OUTRIGHT"},
                }
            },
        }
    )


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize("year,rate,jsa", [(2025, 83.30, 92.05), (2026, 86.45, 95.55)])
def test_assessed_weeks(region, year, rate, jsa):
    sim = carer(year, region)
    name = "carer_support_payment" if region == "SCOTLAND" else "carers_allowance"
    assert sim.calculate("jsa_contrib", year)[0] == pytest.approx(26 * jsa, abs=0.001)
    assert sim.calculate(name, year)[0] == pytest.approx(26 * rate, abs=0.001)


@pytest.mark.parametrize("weeks", [0, 1, 25, 26, 27])
@pytest.mark.parametrize("weekly", [86.44, 86.45, 86.46])
def test_supplement(weeks, weekly):
    sim = carer(2026, "SCOTLAND", weeks, round(5 + 95.55 - weekly, 2))
    overlap = min(weeks, 26)
    due = 52 * 86.45 - overlap * min(86.45, weekly)
    payable = 52 if weekly < 86.45 else 52 - overlap
    assert sim.calculate("carer_support_payment", 2026)[0] == pytest.approx(
        due, abs=0.001
    )
    assert sim.calculate("scottish_carer_supplement", 2026)[0] == pytest.approx(
        payable * 11.70, abs=0.001
    )


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_projected_rates(region):
    sim = carer(2027, region)
    gov = sim.tax_benefit_system.parameters("2027").gov
    if region == "SCOTLAND":
        csp = gov.social_security_scotland.carer_support_payment
        rate = csp.rate
        name = "carer_support_payment"
        assert sim.calculate("scottish_carer_supplement", 2027)[0] == pytest.approx(
            26 * csp.supplement, abs=0.001
        )
    else:
        rate = gov.dwp.carers_allowance.rate
        name = "carers_allowance"
    assert sim.calculate(name, 2027)[0] == pytest.approx(26 * rate, abs=0.001)


@pytest.mark.parametrize(
    "extras,due",
    [
        # Undated income retains £4,495.40 - £2,484.30 - £520.
        ({"state_pension": 520}, 1491.1000),
        ({"jsa_contrib_assessed_conditions_met": False}, 4495.4000),
        ({"jsa_contrib": 2484.30}, 2011.1000),
        (
            {
                "jsa_contrib_use_assessed_award": False,
                "jsa_contrib_assessed_conditions_met": False,
                "jsa_contrib_assessed_payable_weeks": 0,
                "jsa_contrib_reported": 2484.30,
            },
            2011.1000,
        ),
    ],
)
def test_other_income(extras, due):
    sim = carer(2026, "WALES", **extras)
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(due, abs=0.001)


def test_esa_after_jsa():
    # Jobseekers Act s1 and Welfare Reform Act 2007 s1. Two separate
    # spells of 26 weeks at £95.55 exhaust all 52 weeks at £86.45.
    sim = carer(2026, "LONDON", age=35, esa_contrib_reported=2484.30)
    assert sim.calculate("carers_allowance", 2026)[0] == 0.0000


@pytest.mark.parametrize("weeks", [26, 27, 39])
def test_partial_pension_space(weeks):
    # 26 payable weeks leave room for at most 26 pension weeks.
    # Otherwise retain £3,371.55 less 13 x £95.55.
    sim = carer(
        2026,
        "LONDON",
        weeks=13,
        carers_allowance_pre_overlap=3371.55,
        war_widows_pension=150 * weeks,
        war_widows_pension_weeks=weeks,
    )
    expected = 2247.7000 if weeks == 26 else 2129.4000
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "extras, payment, supplement",
    [
        # Undated maternity. £4,495.40 - £2,484.30 - £1,170.
        (dict(maternity_allowance=1170), 841.1000, 608.4000),
        # No room for 27 + 26 weeks (JSA Regulations 1996 reg 15).
        (
            dict(maternity_allowance=1215, maternity_allowance_weeks=27),
            796.1000,
            608.4000,
        ),
        # £3,371.55 - £2,484.30 when the partial pension is left out.
        (
            dict(
                carer_support_payment_pre_overlap=3371.55,
                war_widows_pension=1950,
                war_widows_pension_weeks=13,
                carer_support_payment_weeks=0,
            ),
            887.2500,
            0.0000,
        ),
        # JSA and maternity alone exceed the gross award.
        (
            dict(
                war_widows_pension=1950,
                war_widows_pension_weeks=13,
                maternity_allowance=13 * 194.32,
                maternity_allowance_weeks=13,
                carer_support_payment_weeks=0,
            ),
            0.0000,
            0.0000,
        ),
        # JSA cannot cover maternity. Annual balance £1,426.10 less
        # 13/52 x £1,426.10, plus 26 x £11.70 (SSI 2023/302 reg 14A).
        (
            dict(
                war_widows_pension=585,
                war_widows_pension_weeks=13,
                maternity_allowance=585,
                maternity_allowance_weeks=13,
                carer_support_payment_weeks=26,
            ),
            1069.5750,
            304.2000,
        ),
    ],
)
def test_unplaceable_weeks(extras, payment, supplement):
    sim = carer(2026, "SCOTLAND", **extras)
    assert sim.calculate("carer_support_payment", 2026)[0] == pytest.approx(
        payment, abs=0.001
    )
    assert sim.calculate("scottish_carer_supplement", 2026)[0] == pytest.approx(
        supplement, abs=0.001
    )


def test_transfer_qualifying_dates():
    # Both dates precede the transfer. 52 x £76.75 + 2 x £270.50.
    sim = carer(2023, "SCOTLAND", weeks=0, carer_support_payment=76.75)
    assert sim.calculate("carers_allowance_supplement", 2023)[0] == pytest.approx(
        541.0000, abs=0.001
    )


@pytest.mark.parametrize(
    "weeks, extras, payment",
    [
        # 2018 Act s81. One gap of fewer than 26 weeks leaves both dates in
        # most positions, 2 x £293.50. SSI 2023/302 reg 16 for the payment.
        (5, {}, 47 * 83.30),
        (13, {}, 39 * 83.30),
        # 39 weeks at £83.30 - £60, then 13 weeks of JSA.
        (
            13,
            {"maternity_allowance": 2340, "maternity_allowance_weeks": 39},
            39 * 23.30,
        ),
        # A war widow's pension of £43.42 all year and a week of JSA.
        (1, {"war_widows_pension": 52 * 43.42}, 51 * 39.88),
    ],
)
def test_jsa_for_a_few_weeks_leaves_both_dates(weeks, extras, payment):
    sim = carer(2025, "SCOTLAND", weeks, age=35, **extras)
    assert sim.calculate("carer_support_payment", 2025)[0] == pytest.approx(
        payment, abs=0.001
    )
    assert sim.calculate("carers_allowance_supplement", 2025)[0] == pytest.approx(
        587.0000, abs=0.001
    )


@pytest.mark.parametrize("pension", [0, 0.52, 520])
def test_a_pension_all_year_does_not_move_the_jsa_weeks(pension):
    # SI 1979/597 reg 4: more to deduct never raises the allowance.
    sim = carer(
        2026,
        "WALES",
        age=35,
        carers_allowance_pre_overlap=26 * 86.45,
        war_widows_pension=pension,
    )
    assert sim.calculate("carers_allowance", 2026)[0] == 0


def test_a_pension_for_part_of_the_year_keeps_the_annual_comparison():
    # Nothing shows whether the pension and JSA weeks coincide.
    sim = carer(
        2026, "WALES", age=35, war_widows_pension=3900, war_widows_pension_weeks=26
    )
    # Half a year at £4,495.40 - £2,484.30, and in the other half less the
    # pension's £7,800 a year.
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(
        1005.5500, abs=0.001
    )


def test_jsa_leaves_one_qualifying_date():
    # 2018 Act s81. 26 x £83.30 leaves one payment of £293.50.
    sim = carer(2025, "SCOTLAND")
    assert sim.calculate("carers_allowance_supplement", 2025)[0] == pytest.approx(
        293.5000, abs=0.001
    )
