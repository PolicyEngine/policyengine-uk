"""Annual awards for synthetic pensioners claiming after deferral."""

import pytest

from policyengine_uk import Simulation


def pensioner(weekly, weeks=None, age=68):
    person = {"age": {2026: age}, "state_pension_reported": {2026: weekly * 52}}
    if weeks is not None:
        person["state_pension_weeks_deferred"] = {2026: weeks}
    return Simulation(
        situation={
            "people": {"p": person},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )


def test_new_state_pension_put_off_for_52_weeks():
    # £241.30 × 52 / 900 = £13.94266… a week.
    sim = pensioner(241.30, 52)
    assert sim.calculate("state_pension_deferral_increase", 2026)[0] == pytest.approx(
        13.94 * 52
    )
    assert sim.calculate("state_pension", 2026)[0] == pytest.approx(255.24 * 52)


@pytest.mark.parametrize(
    "age,weekly,weeks,extra",
    [
        (68, 200, -1, 0),
        (68, 200, 0, 0),
        (68, 200, 8, 0),
        (68, 200, 9, 2),
        (68, 250, 9, 2.50),  # Includes protected payment.
        (78, 150, 4, 0),
        (78, 150, 5, 1.50),
        (78, 150, 52, 15.60),  # 52 six-day periods, Sundays excluded.
        (78, 181, 5, 0),  # 5 × 36p falls short of £1.81.
        (78, 181, 6, 2.16),
        (78, 182.50, 5, 1.85),  # 36.5p rounds up per increment.
        (82, 200.25, 5, 2),  # Include additional pension, exclude age addition.
        (68, 255.24, None, 0),  # Report already includes the increase.
    ],
)
def test_deferral_award(age, weekly, weeks, extra):
    sim = pensioner(weekly, weeks, age)
    assert sim.calculate("state_pension_deferral_increase", 2026)[0] == pytest.approx(
        extra * 52
    )
    assert sim.calculate("state_pension", 2026)[0] == pytest.approx(
        (weekly + extra) * 52
    )


def test_pension_credit_counts_the_increase_once():
    # £150 + 1% is below both the tax allowance and £238 guarantee.
    sim = pensioner(150, 9)
    assert sim.calculate("pension_credit_income", 2026)[0] == pytest.approx(151.50 * 52)
    assert sim.calculate("pension_credit_entitlement", 2026)[0] == pytest.approx(
        (238 - 151.50) * 52
    )


def test_weeks_carry_forward_without_later_inputs():
    sim = pensioner(241.30, 52)
    for year in (2027, 2028):
        assert sim.calculate("state_pension_weeks_deferred", year)[0] == 52
        assert sim.calculate("state_pension", year)[0] == pytest.approx(
            12_547.60 + 13.94 * 52, abs=0.005
        )


@pytest.mark.parametrize("reset", [False, True])
def test_later_report_including_deferral_needs_explicit_zero(reset):
    sim = pensioner(241.30, 52)
    sim.set_input("state_pension_reported", 2027, [13_670.65])
    if reset:
        sim.set_input("state_pension_weeks_deferred", 2027, [0])

    # Without a reset, £262.90 × 52 / 900 rounds to another £15.19 a week.
    extra = 0 if reset else 15.19 * 52
    assert sim.calculate("state_pension_deferral_increase", 2027)[0] == pytest.approx(
        extra, abs=0.005
    )
    assert sim.calculate("state_pension", 2027)[0] == pytest.approx(
        13_670.65 + extra, abs=0.005
    )
