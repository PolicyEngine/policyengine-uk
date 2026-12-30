"""UC Regulations 36 and 71, SI 2021/313 reg. 2 and SI 2013/380 Sch. 6."""

import pytest

from policyengine_uk import Simulation

INCREASE = "gov.dwp.universal_credit.standard_allowance.temporary_increase"


def simulate(grants, reform=None, allowance=None, couple=False, advances=None):
    people, units, homes = {}, {}, {}
    for i, grant in enumerate(grants):
        student = f"student{i}"
        people[student] = {
            "age": {2021: 35},
            "student_grant_counted_for_benefits": {2021: grant},
            "student_loan_counted_for_benefits": {2021: 0},
            "uc_student_income_assessment_periods": {2021: 12},
        }
        members = [student]
        if couple:
            partner = f"partner{i}"
            people[partner] = {"age": {2021: 36}}
            members.append(partner)
            if i == 1:
                members.reverse()
        unit = {
            "members": members,
            "uc_deduction_rate": {2021: 0.05},
            "uc_benefit_cap_grace_period_months": {2021: 0},
        }
        if allowance is not None:
            unit["uc_standard_allowance"] = {2021: allowance}
        if advances is not None:
            del unit["uc_deduction_rate"]
            unit["uc_has_deduction"] = {2021: True}
            unit["uc_latent_deduction_rate"] = {2021: 0}
            unit["uc_deduction_combination"] = {2021: "ADVANCE_ONLY"}
            unit["uc_advance_repayment_amount"] = {2021: advances[i]}
        units[str(i)] = unit
        homes[str(i)] = {"members": members}
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes},
        reform=reform,
    )


def test_only_uplifted_periods_pay_debts():
    # £5,220 / 12 - £110 = £325. Only £324.84 + £86.67 covers it.
    sim = simulate([5220, 0])
    # 5% of £411.51 rounds to £20.58. Without student income keep 5% annually.
    assert sim.calculate("uc_deductions", 2021) == pytest.approx(
        [6 * 20.58, 4418.10 * 0.05], abs=0.01
    )
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(
        6 * (86.51 - 20.58), abs=0.01
    )


@pytest.mark.parametrize(
    "field,value,expected",
    [("months", 0, 0), ("months", 5, 5 * 20.58), ("amount", 50, 6 * 18.74)],
)
def test_reformed_increase(field, value, expected):
    # With £50 extra, 5% of £374.84 rounds to £18.74.
    sim = simulate([5220], reform={f"{INCREASE}.{field}": {"2021": value}})
    assert sim.calculate("uc_deductions", 2021)[0] == pytest.approx(expected, abs=0.01)


def test_entered_allowance_includes_six_increased_periods():
    # SI 2021/313 reg. 2: only £350 + £86.67 / 2 covers £325.
    # Schedule 6 rounds 5% of £393.335 to £19.67 in each of six periods.
    sim = simulate([5220], allowance=4200)
    assert sim.calculate("uc_deductions", 2021)[0] == pytest.approx(118.0200, abs=0.01)


def test_penny_protection_and_full_deduction_boundary():
    awards = [0, 0.01, 0.02, 20.58, 20.59, 20.60]
    sim = simulate([12 * (411.51 + 110 - award) for award in awards])
    assert sim.calculate("uc_deductions", 2021) == pytest.approx(
        [6 * d for d in [0, 0, 0.01, 20.57, 20.58, 20.58]], abs=0.01
    )


def test_couple_in_either_order_beside_another_household():
    # £515 counted. Only £596.58 covers it, with £29.83 due.
    sim = simulate([7500, 7500, 0], couple=True)
    assert sim.calculate("uc_deductions", 2021) == pytest.approx(
        [6 * 29.83, 6 * 29.83, (509.91 * 12 + 86.67 * 6) * 0.05], abs=0.01
    )


def test_entered_allowance_with_wages():
    # £4,416.48 / 12 ± £86.67 / 2 rounds to £411.38 and £324.71.
    # At the model's annual 63% taper, subtract £315, £346.50, £378
    # or £409.50 and floor each of the twelve awards separately.
    sim = simulate([0] * 4, allowance=4416.48)
    sim.set_input("employment_income", 2021, [6000, 6600, 7200, 7800])
    sim.set_input("uc_deduction_rate", 2021, [0] * 4)
    assert sim.calculate("universal_credit", 2021) == pytest.approx(
        [636.5400, 389.2800, 200.2800, 11.2800], abs=0.001
    )


def test_entered_allowance_with_grants():
    # £325 or £380 counted. Six awards of £86.38 or £31.38.
    # 5% of £411.375 rounds to £20.57. At 25% leave one penny.
    sim = simulate([5220] * 3 + [5880] * 3, allowance=4416.48)
    sim.set_input("uc_deduction_rate", 2021, [0, 0.05, 0.25] * 2)
    assert sim.calculate("universal_credit", 2021) == pytest.approx(
        [518.2800, 394.8600, 0.0600, 188.2800, 64.8600, 0.0600], abs=0.001
    )


def test_fixed_advance_with_grant():
    # Six awards of £411.51 - £325, each repaying £900 / 12.
    sim = simulate([5220], advances=[900])
    assert sim.calculate("uc_deductions", 2021)[0] == pytest.approx(450.0000, abs=0.001)
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(
        69.0600, abs=0.001
    )


def test_advance_cap_in_each_period():
    # £1 of student income. The 25% caps round to £81.21 and £102.88.
    monthly = [81.20, 81.21, 81.22, 102.87, 102.88, 102.89]
    sim = simulate([1332] * 6, advances=[12 * amount for amount in monthly])
    assert sim.calculate("uc_deductions", 2021) == pytest.approx(
        [974.4000, 974.5200, 974.5800, 1104.4800, 1104.5400, 1104.5400],
        abs=0.001,
    )


def test_cash_and_percentage_share_the_cap_unless_final_rate_entered():
    sim = simulate([1332], advances=[900])
    sim.set_input("uc_deduction_combination", 2021, ["GOVERNMENT_ONLY"])
    sim.set_input("uc_latent_deduction_rate", 2021, [0.05])
    # £75 + £20.58 in six periods, capped at £81.21 in the other six.
    assert sim.calculate("uc_deductions", 2021)[0] == pytest.approx(
        1060.7400, abs=0.001
    )
    entered = simulate([1332])
    entered.set_input("uc_advance_repayment_amount", 2021, [900])
    # The entered 5% replaces both demands: 6 × (£20.58 + £16.24).
    assert entered.calculate("uc_deductions", 2021)[0] == pytest.approx(
        220.9200, abs=0.001
    )
