"""Couple severe disability rates when a patient's carer loses an award."""

import pytest

from policyengine_uk import Simulation

STOPPED = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
BENEFIT = "carer_benefit_for_caring_for_this_person"
CTR = "council_tax_reduction_severe_disability_premium"


def couple(country, patient, partner, year=2026, reverse=False, **facts):
    people = {"patient": patient, "partner": partner}
    if reverse:
        people = dict(reversed(people.items()))

    def dated(values):
        return {k: {year: v} for k, v in values.items()}

    return {
        "people": {name: dated(values) for name, values in people.items()},
        "benunits": {"pair": {"members": list(people), **dated(facts)}},
        "households": {
            "home": {
                "members": list(people),
                "country": {year: country},
                "region": {year: "NORTH_WEST" if country == "ENGLAND" else country},
            }
        },
    }


@pytest.mark.parametrize("reverse", [False, True])
def test_ni_pensioner_two_carers(reverse):
    # SR 2006/406 Sch 4 paras 6(7)(b), 9 and the premium table.
    # Hold assessed income fixed to isolate the rent rebate (reg 49(b)).
    pensioner = {"state_pension": 14_200, "aa_category": "HIGHER"}
    situation = couple(
        "NORTHERN_IRELAND",
        {**pensioner, "age": 80, STOPPED: True, "receives_carers_allowance": True},
        {**pensioner, "age": 78},
        reverse=reverse,
        housing_benefit_applicable_income=30_251.80,
    )
    situation["households"]["home"].update(
        tenure_type={2026: "RENT_FROM_COUNCIL"}, rent={2026: 10_400}
    )
    simulation = Simulation(situation=situation)
    # £10,400 - 65% × (£30,251.80 - 52 × (£383.35 + £48.15)).
    assert simulation.calculate("housing_benefit", 2026)[0] == pytest.approx(
        5_321.03, abs=0.01
    )


def test_income_support_one_stopped_carer():
    # SI 1987/1967 Sch 2 paras 1, 13(3A)(b) and 15.
    adult = {"age": 40, "pip_dl_category": "STANDARD"}
    patient = {**adult, STOPPED: True, "is_disabled_for_benefits": True}
    simulation = Simulation(situation=couple("ENGLAND", patient, adult))
    assert simulation.calculate("income_support_applicable_amount", 2026)[
        0
    ] == pytest.approx((150.15 + 64 + 86.05) * 52, abs=0.01)


def test_esa_mixed_age_one_stopped_carer():
    # SI 2008/794 Sch 4 paras 6(5)(b) and 11(2), 2025-26.
    situation = couple(
        "ENGLAND",
        {"age": 68, "aa_category": "LOWER", STOPPED: True},
        {"age": 60, "pip_dl_category": "STANDARD"},
        year=2025,
    )
    simulation = Simulation(situation=situation)
    assert simulation.calculate("esa_income_mixed_age_limit", 2025)[0] == pytest.approx(
        (346.60 + 82.90) * 52, abs=0.01
    )


@pytest.mark.parametrize(
    "country, benefit, rates",
    [
        ("SCOTLAND", "CARER_SUPPORT_PAYMENT", 1),
        ("WALES", "CARER_SUPPORT_PAYMENT", 2),
        ("WALES", "UNIVERSAL_CREDIT_CARER_ELEMENT", 1),
        ("ENGLAND", "CARERS_ALLOWANCE", 2),
    ],
)
def test_working_age_ctr(country, benefit, rates):
    # SSI 2021/249 Sch 1 para 13(5)(b), WSI 2013/3029 Sch 7 para 11(5)(b).
    adult = {"age": 40, "pip_dl_category": "STANDARD"}
    situation = couple(
        country,
        {**adult, STOPPED: True, BENEFIT: benefit},
        {**adult, STOPPED: False, BENEFIT: "NOT_STATED"},
    )
    assert Simulation(situation=situation).calculate(CTR, 2026)[0] == pytest.approx(
        rates * 86.05 * 52, abs=0.01
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cash", [-0.01, 0, 0.01, 0.02])
def test_welsh_resident_carer_and_neighbour(reverse, cash):
    # The resident is blind, so does not bar the premium as a non-dependant.
    # A positive payment counts once, even if the patient comes first.
    adult = {"age": 40, "pip_dl_category": "STANDARD"}
    situation = couple("WALES", {**adult, STOPPED: True}, adult, reverse=reverse)
    situation["people"]["resident"] = {
        "age": {2026: 48},
        "is_blind": {2026: True},
        "carers_allowance": {2026: cash},
    }
    situation["households"]["home"]["members"].append("resident")
    situation["benunits"]["other"] = {"members": ["resident"]}
    neighbours = ["first", "second"]
    for name in neighbours:
        situation["people"][name] = {
            "age": {2026: 41},
            "pip_dl_category": {2026: "STANDARD"},
            STOPPED: {2026: False},
            BENEFIT: {2026: "NOT_STATED"},
        }
    situation["households"]["next"] = {
        "members": neighbours,
        "country": {2026: "WALES"},
    }
    situation["benunits"]["next_pair"] = {"members": neighbours}
    values = Simulation(situation=situation).calculate(CTR, 2026)
    assert values[[0, 2]] == pytest.approx(
        [0 if cash > 0 else 86.05 * 52, 172.10 * 52], abs=0.01
    )


@pytest.mark.parametrize("second_patient", [False, True])
def test_income_support_supplied_carer_link(second_patient):
    # A supplied link to the patient is not a second cared-for person.
    adult = {"age": 40, "pip_dl_category": "STANDARD", "is_disabled_for_benefits": True}
    patient = {**adult, STOPPED: True, "is_cared_for_by_carer_benefit_recipient": True}
    partner = {**adult, STOPPED: second_patient}
    situation = couple("ENGLAND", patient, partner)
    amount = Simulation(situation=situation).calculate(
        "income_support_applicable_amount", 2026
    )
    severe = 0 if second_patient else 86.05
    assert amount[0] == pytest.approx((150.15 + 64 + severe) * 52, abs=0.01)
