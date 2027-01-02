import pytest

from policyengine_uk import Simulation


def families(*children, year=2024, reverse=False):
    people, units, homes = {}, {}, {}
    for i, child in enumerate(children):
        parent_id, child_id = f"parent{i}", f"child{i}"
        members = [parent_id, child_id]
        people[parent_id] = dict(
            age=40,
            weekly_hours=16,
            employment_income=7500,
            child_tax_credit_reported=1,
            working_tax_credit_reported=1,
            is_claimant_or_partner=True,
        )
        people[child_id] = {
            "age": 17,
            "date_of_birth": (year - 17) * 10000 + 901,
            "current_education": "UPPER_SECONDARY",
            "is_claimant_or_partner": False,
            "is_disabled_for_benefits": True,
            "childcare_expenses": 9100,
            **child,
        }
        if reverse:
            members.reverse()
        units[f"unit{i}"] = dict(members=members, would_claim_uc={year: False})
        homes[f"home{i}"] = dict(members=members, region={year: "SCOTLAND"})
    return Simulation(
        situation=dict(
            people={
                name: {k: {year: v} for k, v in people[name].items()}
                for name in (reversed(people) if reverse else people)
            },
            benunits=units,
            households=homes,
        )
    )


def test_adp_does_not_extend_childcare():
    sim = families(dict(adult_disability_payment=1000))
    # Reg 14(4): no childcare. Daily WTC and CTC rates rounded up:
    # (6.68 + 6.85 + 1.50 + 9.47 + 11.43) * 365.
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(13114.4500, abs=0.01)


@pytest.mark.parametrize("reverse", [False, True])
def test_evidence_is_per_child(reverse):
    sim = families(
        dict(adult_disability_payment=1000),
        {},
        dict(pip_dl_points=0, pip_m_points=0),
        dict(adult_disability_payment=1000, is_blind=True),
        reverse=reverse,
    )
    # £175 x 52 x 70% x 155 / 365, rounded up to the penny.
    assert sim.calculate("WTC_childcare_element", 2024) == pytest.approx(
        [0, 2705.0700, 0, 2705.0700], abs=0.01
    )


@pytest.mark.parametrize(
    "evidence, eligible",
    [
        (
            dict(
                dla=0,
                pip=0,
                child_disability_payment=0,
                adult_disability_payment=0,
                armed_forces_independence_payment=0,
                pip_dl_points=-1,
                pip_m_points=-1,
                is_blind=False,
            ),
            True,
        ),
        (dict(adult_disability_payment=-0.01), True),
        (dict(adult_disability_payment=0.01), False),
        (dict(adult_disability_payment=1000, dla=0.01), True),
        (dict(adult_disability_payment=1000, pip=0.01), True),
        (
            dict(adult_disability_payment=1000, armed_forces_independence_payment=1),
            True,
        ),
        (dict(adult_disability_payment=1000, child_disability_payment=1), True),
        (dict(adult_disability_payment=1000, is_disabled_for_benefits=False), False),
        # Assessed without an award, and under 16 for only part of the year.
        (
            dict(pip_dl_points=0, pip_m_points=0, age=16, date_of_birth=20080901),
            True,
        ),
    ],
)
def test_regulation_14(evidence, eligible):
    sim = families(evidence)
    children = sim.calculate("is_child_for_working_tax_credit_childcare_element", 2024)
    assert bool(children[1]) == eligible


@pytest.mark.parametrize("reverse", [False, True])
def test_sixteenth_birthday_on_1_september(reverse):
    turns_16 = dict(age=16, date_of_birth=20080901)
    sim = families(
        turns_16, dict(**turns_16, pip_dl_points=0, pip_m_points=0), reverse=reverse
    )
    # With the flag alone the whole year counts, £175 x 52 x 70%. Assessed
    # without an award, childcare counts to Saturday 7 September 2024, 155 days.
    assert sim.calculate("WTC_childcare_element", 2024) == pytest.approx(
        [6370.0000, 2705.0700], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_pip_stopped_by_a_hospital_stay(reverse):
    pip = dict(pip_dl_points=8, pip_m_points=0, pip=0)
    hospital = {
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay": True
    }
    kind = "disability_benefit_stopped_by_hospital_stay"
    sim = families(
        {**pip, **hospital, kind: "PERSONAL_INDEPENDENCE_PAYMENT"},
        {**pip, **hospital},
        {**pip, **hospital, kind: "ADULT_DISABILITY_PAYMENT"},
        {**pip, kind: "PERSONAL_INDEPENDENCE_PAYMENT"},
        {**pip, "would_receive_aa_or_dla_care_but_for_hospital_stay": True},
        year=2015,
        reverse=reverse,
    )
    # Reg 14(4)(a) and (d). Childcare counts to Saturday 5 September 2015:
    # £175 x 52 x 70% x 153 / 366, rounded up to the penny.
    assert sim.calculate("WTC_childcare_element", 2015) == pytest.approx(
        [2662.8700, 2662.8700, 0, 0, 2662.8700], abs=0.001
    )


# The parameter counts the payment from 6 April 2020, when the regulation named
# it. The payment itself began in 2021.
@pytest.mark.parametrize("year", [2019, 2020])
def test_scottish_child_award(year):
    sim = families(dict(child_disability_payment=1000), year=year)
    assert bool(
        sim.calculate("is_child_for_working_tax_credit_childcare_element", year)[1]
    ) == (year >= 2020)
