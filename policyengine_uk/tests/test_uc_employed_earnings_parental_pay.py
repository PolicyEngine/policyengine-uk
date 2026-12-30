"""Universal Credit's administrative earnings threshold counts maternity and
paternity pay (Universal Credit Regulations 2013 regs. 55(4) and 99(6)), whether
the amount is entered or worked out from facts."""

import pytest

from policyengine_uk import Simulation

SMP = "statutory_maternity_pay"
SPP = "statutory_paternity_pay"
EARNINGS = "uc_gross_employed_earnings"
GROUP = "uc_work_related_group"


def simulate(**inputs):
    person = {
        "age": {2026: 34},
        **{key: {2026: value} for key, value in inputs.items()},
    }
    return Simulation(
        situation={
            "people": {"claimant": person},
            "benunits": {
                "family": {"members": ["claimant"], "is_uc_entitled": {2026: True}}
            },
            "households": {"home": {"members": ["claimant"]}},
        }
    )


def facts(pay, **weeks):
    return {
        f"{pay}_average_weekly_earnings": 500,
        f"{pay}_continuous_employment": True,
        f"{pay}_qualifying_year": 2026,
        **{f"{pay}_{key}": value for key, value in weeks.items()},
    }


@pytest.mark.parametrize(
    "pay, weeks, amount",
    [
        # Two weeks at £194.32.
        (SPP, {"paid_weeks": 2}, 388.64),
        # Two weeks at 90% of £500.
        (SMP, {"earnings_related_weeks": 2, "later_weeks": 0}, 900),
    ],
)
def test_pay_worked_out_from_facts_counts_like_pay_entered(pay, weeks, amount):
    """The threshold is 18 x £12.71 x 52 / 12 = £991 a month, or £11,892 a year.
    £11,700 of wages is under it. With either payment the claimant is over it."""
    wages = {"employment_income": 11_700}
    alone = simulate(**wages)
    entered = simulate(**wages, **{pay: amount})
    from_facts = simulate(**wages, **facts(pay, **weeks))
    for simulation in (entered, from_facts):
        assert simulation.calculate(EARNINGS, 2026)[0] == pytest.approx(
            11_700 + amount, abs=0.005
        )
    group = from_facts.calculate(GROUP, 2026)[0]
    assert group == entered.calculate(GROUP, 2026)[0]
    assert group != alone.calculate(GROUP, 2026)[0]
