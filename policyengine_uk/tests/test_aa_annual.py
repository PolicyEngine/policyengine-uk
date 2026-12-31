"""Annual receipt is a majority-of-weeks proxy, not the weekly entitlement."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.tests.test_attendance_allowance_conditions import higher, simulate


def test_london_pensioners_after_four_weeks_of_mobility_pip():
    # SI 2002/1792 reg 6 and Sch I. SI 2006/214 regs 55, 59 and Sch 3.
    # Compare short, exactly half and majority awards in one population.
    def facts(**values):
        return {key: {2026: value} for key, value in values.items()}

    people, units, homes = {}, {}, {}
    for weeks in (1, 26, 27, 48):
        for case in "ABCD":
            key = f"{case}{weeks}"
            people[key] = facts(
                age=70,
                aa_category="HIGHER",
                pip_m=121.20,
                attendance_allowance_weeks=weeks,
            )
            units[key] = {"members": [key]}
            homes[key] = dict(facts(region="LONDON"), members=[key])
            if case in "BD":
                people[key].update(
                    facts(private_pension_income=18392.50 if case == "B" else 10400)
                )
                homes[key].update(
                    facts(
                        tenure_type="RENT_FROM_COUNCIL",
                        rent=5200 if case == "B" else 7800,
                        council_tax=1825 if case == "B" else 0,
                    )
                )
            if case == "C":
                people[key + "p"] = facts(age=70, aa_category="HIGHER")
                units[key]["members"].append(key + "p")
                homes[key]["members"].append(key + "p")
            if case == "D":
                people[key + "s"] = facts(
                    age=30, employment_income=24000, hours_worked=1820
                )
                units[key + "s"] = {"members": [key + "s"]}
                homes[key]["members"].append(key + "s")

    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    pc = sim.calculate("pension_credit", 2026, map_to="household")
    hb = sim.calculate("housing_benefit", 2026, map_to="household")
    ctr = sim.calculate("council_tax_reduction", 2026)
    for i, weeks in enumerate((1, 26, 27, 48)):
        a, b, c, d = range(4 * i, 4 * i + 4)
        premium = 4474.6000 if weeks > 26 else 0  # 52 × £86.05
        assert pc[a] == pytest.approx(52 * 238 + premium, abs=0.001)
        # Monthly equivalent of 52 × (£363.25 + twice the weekly addition).
        assert float(pc[c]) / 12 == pytest.approx((18889 + 2 * premium) / 12, abs=0.001)
        # £4,852 excess after the pensioner disregard, tapered at 65% and 20%.
        assert hb[b] == pytest.approx(5200 - (4852 - premium) * 0.65, abs=0.001)
        assert ctr[b] == pytest.approx(1825 - (4852 - premium) * 0.20, abs=0.001)
        # £24,000 / 52 falls in the £365 to under £485 deduction band.
        assert hb[d] == pytest.approx(7800 if premium else 2329.6000, abs=0.001)


@pytest.mark.parametrize("year", [2022, 2023])
def test_disability_additional_payment(year):
    # Social Security (Additional Payments) Acts, s.5. £150 once per person.
    people = [higher(70, attendance_allowance_weeks=w) for w in (1, 26, 27, 52)]
    people.extend([higher(70), higher(70, attendance_allowance_weeks=1, pip_m=100)])
    sim = simulate(people, year)
    assert list(sim.calculate("cost_of_living_disability_payment", year)) == [
        0,
        0,
        150,
        150,
        150,
        150,
    ]


def test_switching_off_the_award_also_switches_off_annual_receipt():
    class RemoveAA(Reform):
        def apply(self):
            self.neutralize_variable("attendance_allowance")

    sim = simulate(
        [higher(70), higher(70, attendance_allowance_weeks=48)], 2023, reform=RemoveAA
    )
    assert not sim.calculate("attendance_allowance_for_annual_tests", 2023).any()
    assert not sim.calculate("cost_of_living_disability_payment", 2023).any()


def test_scottish_transfer_and_midyear_birthday():
    # SSI 2024/166 reg 26. Include both 26-week awards on transfer.
    people = [
        higher(70, private_pension_income=40000, attendance_allowance_weeks=w)
        for w in (26, 52)
    ]
    people.append(higher(65, date_of_birth=19591007, attendance_allowance_weeks=1))
    sim = simulate(people, 2025, regions=["SCOTLAND"] * 3)
    assert list(sim.calculate("attendance_allowance", 2025)) == pytest.approx(
        [2870.4000, 5740.8000, 0], abs=0.001
    )
    text = sim.tax_benefit_system.get_variable(
        "attendance_allowance_weeks"
    ).documentation
    assert "In Scotland, count weeks of Pension Age Disability Payment too." in text


def test_one_rate_and_no_cross_check_of_entered_weeks():
    # SSCBA s.65(3). A second rate cannot be distinguished from no other award.
    people = [
        dict(
            age=70,
            private_pension_income=40000,
            aa_category="LOWER",
            attendance_allowance_weeks=1,
        ),
        higher(70, private_pension_income=40000, attendance_allowance_weeks=51),
        higher(70, pip_dl_category="ENHANCED", attendance_allowance_weeks=52),
        higher(70, pip_m_category="STANDARD", attendance_allowance_weeks=48),
    ]
    sim = simulate(people, 2026, regions=["LONDON"] * 3 + ["NORTHERN_IRELAND"])
    assert list(sim.calculate("attendance_allowance", 2026)) == pytest.approx(
        [76.7000, 5844.6000, 5959.2000, 5500.8000], abs=0.001
    )
    text = sim.tax_benefit_system.get_variable("attendance_allowance").documentation
    assert "does not check it against other awards" in text
    assert "second rate" in text


def test_annual_receipt_keeps_other_qualifying_awards():
    people = [higher(70, attendance_allowance_weeks=w) for w in (1, 26, 27, 52)] + [
        higher(70),
        higher(70, pip_dl=306.80, attendance_allowance_weeks=1),
    ]
    sim = simulate(people, 2026)
    for name in (
        "receives_higher_rate_attendance_allowance",
        "uc_receives_attendance_allowance",
        "is_severely_disabled_for_benefits",
    ):
        assert list(sim.calculate(name, 2026)) == [
            False,
            False,
            True,
            True,
            True,
            False,
        ]
    for name in (
        "receives_severe_disability_premium_qualifying_benefit",
        "receives_severe_disability_addition_qualifying_benefit",
        "is_severely_disabled_for_carers_allowance",
    ):
        assert list(sim.calculate(name, 2026)) == [False, False, True, True, True, True]
