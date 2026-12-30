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
        ({"state_pension": 520}, 26 * (86.45 - 10)),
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
