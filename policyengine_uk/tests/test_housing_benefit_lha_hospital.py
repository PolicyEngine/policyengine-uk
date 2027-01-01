"""Housing Benefit regulation 13D and couple-only hospital receipt."""

import pytest

from policyengine_uk import Simulation

ORDINARY = "would_receive_aa_or_dla_care_but_for_hospital_stay"
MODERN = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
PAID = {"pip_dl_category": "STANDARD"}
APPLIES = "housing_benefit_severe_disability_premium_applies"


def homes(*families, year=2026, country="ENGLAND", rent=9880, premium=None, uc=None):
    people, units, households = {}, {}, {}
    for i, family in enumerate(families):
        members = []
        for j, facts in enumerate(family):
            name = f"person{i}_{j}"
            members.append(name)
            inputs = {"age": 40 - 2 * j, **facts}
            people[name] = {key: {year: value} for key, value in inputs.items()}
        unit = {
            "members": members,
            "housing_benefit_shares_accommodation": {year: True},
        }
        if premium is not None:
            unit["housing_benefit_severe_disability_premium"] = {year: premium}
        if uc is not None:
            unit["would_claim_uc"] = {year: uc}
        units[f"unit{i}"] = unit
        households[f"home{i}"] = {
            "members": members,
            "country": {year: country},
            "region": {year: "SOUTH_EAST" if country == "ENGLAND" else country},
            "brma": {year: "MAIDSTONE"},
            "tenure_type": {year: "RENT_PRIVATELY"},
            "rent": {year: rent},
            "council_tax": {year: 2000},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": households}
    )


def test_maidstone_hospital_couple():
    patient = {ORDINARY: True}
    sim = homes((PAID, patient), (patient, PAID), (patient,), (PAID, PAID))
    assert sim.calculate(APPLIES, 2026).tolist() == [True, True, False, True]
    categories = sim.calculate("housing_benefit_LHA_category", 2026)
    assert categories.tolist() == ["B", "B", "A", "B"]
    # Maidstone B £172.60 and A £102.37, each for 52 weeks.
    for variable in ("housing_benefit_LHA_rate", "LHA_cap"):
        assert sim.calculate(variable, 2026).tolist() == pytest.approx(
            [8975.2000, 8975.2000, 5323.2400, 8975.2000], abs=0.001
        )


@pytest.mark.parametrize("weekly", [102.36, 102.37, 102.38, 172.59, 172.60, 172.61])
def test_cap_at_both_rates(weekly):
    sim = homes((PAID, {}), (PAID, {MODERN: True}), rent=weekly * 52)
    # Reg 13D(5) limits each category to rent where lower.
    assert sim.calculate("LHA_cap", 2026).tolist() == pytest.approx(
        [min(weekly, rate) * 52 for rate in (102.3700, 172.6000)], abs=0.001
    )


def test_receipt_and_cessation():
    # The inputs record the adjudicated suspension, not a count of days.
    # DLA care remains payable on days 27 and 28, then stops on day 29.
    ordinary = [
        {"dla_sc_category": "MIDDLE" if day <= 28 else "NONE", ORDINARY: day > 28}
        for day in (27, 28, 29)
    ]
    sim = homes(
        *((PAID, patient) for patient in ordinary),
        (PAID, {**PAID, MODERN: True}),
        ({ORDINARY: True}, {MODERN: True}),
        (PAID, {ORDINARY: False, MODERN: False}),
        ({ORDINARY: True}, {}),
        (PAID, {"is_blind": True}),
        ({ORDINARY: True}, {"is_blind": True}),
        premium=4474.6000,  # £86.05 × 52 cannot establish receipt.
    )
    assert sim.calculate(APPLIES, 2026).tolist() == [
        True,
        True,
        True,
        True,
        True,
        False,
        False,
        True,
        False,
    ]


@pytest.mark.parametrize("pension", [False, True])
def test_a_carer_for_each_partner_keeps_the_shared_rate(pension):
    # Schedule 3 paragraph 14(2)(b): no carer, or a carer for only one partner.
    # Paragraph 14(5) counts the carer whose benefit the stay stopped.
    # At pension age the stay never brings the one-bedroom rate.
    adult = {"age": 78, "state_pension": 13000} if pension else {}
    paid = {**adult, "aa_category": "HIGHER"} if pension else PAID
    patient = {**adult, ORDINARY: True}
    cared = {"is_cared_for_by_carer_benefit_recipient": True}
    stopped = {
        "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay": True
    }
    sim = homes(
        ({**paid, **cared}, {**patient, **stopped}),
        ({**patient, **stopped}, {**patient, **stopped}),
        ({**paid, **cared}, patient),
        (paid, {**patient, **stopped}),
        ({**patient, **stopped, **cared}, paid),
    )
    expected = [False, False] + [not pension] * 3
    assert sim.calculate(APPLIES, 2026).tolist() == expected
    # Maidstone A £102.37 and B £172.60, each for 52 weeks.
    assert sim.calculate("LHA_cap", 2026).tolist() == pytest.approx(
        [8975.2000 if one_bedroom else 5323.2400 for one_bedroom in expected],
        abs=0.001,
    )


@pytest.mark.parametrize("country", ["ENGLAND", "SCOTLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("pension", [False, True])
def test_award_first_made_in_hospital_was_never_stopped(pension, country):
    # Schedule 3 paragraph 14(5)(c) and (d): "payment ceasing". SI 2013/377
    # regulation 30(2): an award made in hospital isn't paid from the start.
    adult = {"age": 78, "state_pension": 13000} if pension else {}
    paid = {**adult, "aa_category": "HIGHER"} if pension else {**adult, **PAID}
    first = {**adult, "disability_benefit_first_awarded_during_hospital_stay": True}
    sim = homes(
        (paid, {**first, MODERN: True}),
        ({**first, MODERN: True}, paid),
        (paid, {**first, MODERN: True, ORDINARY: True}),
        (paid, {**adult, MODERN: True}),
        year=2025,
        country=country,
    )
    kept = not pension
    assert sim.calculate(APPLIES, 2025).tolist() == [False, False, kept, kept]


@pytest.mark.parametrize("country", ["ENGLAND", "SCOTLAND", "WALES"])
def test_pensioners_keep_the_shared_rate_during_a_hospital_stay(country):
    # SI 2006/214 regulation 13D(2)(a): the shared rate applies where neither
    # partner has the premium "or" the partner is not a care leaver.
    claimant = {"age": 78, "aa_category": "HIGHER", "housing_benefit_reported": 3000}
    sim = homes(
        (claimant, {"age": 76, ORDINARY: True}),
        (claimant, {"age": 76, "aa_category": "HIGHER"}),
        country=country,
    )
    assert sim.calculate(APPLIES, 2026).tolist() == [False, True]
    # Paragraph 6(7) still gives the couple the premium: £86.05 x 52.
    premium = sim.calculate("housing_benefit_severe_disability_premium", 2026)
    assert premium[0] == pytest.approx(4474.6000, abs=0.001)
    # Maidstone A, £102.37 x 52.
    assert sim.calculate("housing_benefit", 2026)[0] == pytest.approx(
        5323.2400, abs=0.001
    )


@pytest.mark.parametrize("older_first", [True, False])
@pytest.mark.parametrize("esa", [5000, 0])
def test_mixed_age_couple_follows_the_regulations_of_its_claim(esa, older_first):
    # SI 2006/214 regulation 5: an award of income-related ESA keeps the claim
    # under the working-age regulations, so the stay counts as at working age.
    older = {"age": 70, "aa_category": "HIGHER", "state_pension_reported": 9000}
    younger = {"age": 50, "esa_income_reported": esa, MODERN: True}
    older, younger = [
        {**person, "is_claimant_or_partner": True} for person in (older, younger)
    ]
    couple = (older, younger) if older_first else (younger, older)
    sim = homes(couple, year=2025, uc=False)
    working_age = esa > 0
    route = sim.calculate("housing_benefit_pension_age_regulations_apply", 2025)
    assert route.tolist() == [not working_age]
    assert sim.calculate(APPLIES, 2025).tolist() == [working_age]
    # Maidstone B £172.60 and A £102.37, each for 52 weeks.
    assert sim.calculate("LHA_cap", 2025)[0] == pytest.approx(
        8975.2000 if working_age else 5323.2400, abs=0.001
    )


def test_resident_cannot_use_couple_deeming():
    resident = {"is_claimant_or_partner": False, "age": 26, ORDINARY: True}
    couple = (
        {**PAID, "is_claimant_or_partner": True},
        {MODERN: True, "is_claimant_or_partner": True},
    )
    sim = homes(
        (*couple, resident),
        (*couple, {**resident, "is_blind": True}),
        (*couple, {**resident, "is_hospital_patient_for_over_52_weeks": True}),
    )
    assert sim.calculate(APPLIES, 2026).tolist() == [False, True, True]


@pytest.mark.parametrize(
    "country,year,pension,ordinary,modern",
    [
        ("ENGLAND", 2015, False, True, True),
        ("NORTHERN_IRELAND", 2016, False, True, False),
        ("NORTHERN_IRELAND", 2017, False, True, True),
        ("WALES", 2018, False, True, True),
        ("SCOTLAND", 2019, False, True, True),
        ("SCOTLAND", 2026, True, False, False),
        ("NORTHERN_IRELAND", 2026, True, False, False),
        ("ENGLAND", 2030, False, True, True),
    ],
)
def test_routes(country, year, pension, ordinary, modern):
    adult = {"age": 78, "state_pension": 13000} if pension else {}
    paid = {**adult, "aa_category": "HIGHER"} if pension else PAID
    sim = homes(
        (paid, {**adult, ORDINARY: True}),
        (paid, {**adult, MODERN: True}),
        country=country,
        year=year,
    )
    route = sim.calculate("housing_benefit_pension_age_regulations_apply", year)
    assert route.tolist() == [pension, pension]
    assert sim.calculate(APPLIES, year).tolist() == [ordinary, modern]
