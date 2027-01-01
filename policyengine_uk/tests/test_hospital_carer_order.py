"""Hospital carer matching under SI 2012/2885 Sch 2 para 6 and equivalents."""

from itertools import product

import pytest

from policyengine_uk import Simulation

from policyengine_uk.tests.test_council_tax_reduction_pensioner_hospital_benefit_lists import (
    CARER_STOPPED,
    NATIONS,
    PREMIUM,
    WEEKLY_SINGLE_RATE,
    listed,
    premiums,
)

KIND = "carer_benefit_for_caring_for_this_person"
PAID = {"attendance_allowance": 5000}
PATIENT = {**PAID, CARER_STOPPED: True}
RESIDENT = {"age": 45, "pip_dl": 5000}


@pytest.mark.parametrize("year", WEEKLY_SINGLE_RATE)
def test_resident_matches_the_other_partner(year):
    cases = []
    expected = []
    awards = {
        "CARERS_ALLOWANCE": "receives_carers_allowance",
        "UNIVERSAL_CREDIT_CARER_ELEMENT": "has_uc_award_with_carer_element",
    }
    if year >= 2024:
        awards["CARER_SUPPORT_PAYMENT"] = "receives_carer_support_payment"
    for nation, benefit, reverse in product(NATIONS, awards, (False, True)):
        couple = [PATIENT, {**PAID, KIND: "NOT_STATED"}]
        resident = {**RESIDENT, awards[benefit]: True}
        cases.append((nation, couple[::-1] if reverse else couple, [resident]))
        expected.append(
            0 if listed(benefit, nation, year) else 52 * WEEKLY_SINGLE_RATE[year]
        )
    assert premiums(cases, year) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("couple_first", [True, False])
@pytest.mark.parametrize("age, rates", [(77, 0), (78, 1), (79, 1)])
def test_somebody_as_old_as_the_couple_is_the_residents_first(age, rates, couple_first):
    # Entry order breaks an exact age tie. If the couple comes first, the
    # resident cares for the partner and the stopped award covers the patient.
    # Both have carers, so no premium (SI 2006/214 Sch 3 para 6(2)(b), (7)
    # and SI 2012/2885 Sch 2 para 6(2)(b), (7)).
    if age == 78 and couple_first:
        rates = 0
    paid = {"attendance_allowance": 2860, "state_pension": 14200}
    couple = {
        "patient": {**paid, "age": 78, CARER_STOPPED: True},
        "partner": {**paid, "age": 78},
    }
    other = {"other": {"age": age, "attendance_allowance": 2860}}
    carer = {"resident": {"age": 45, "pip_dl": 2860, "carers_allowance": 4495.40}}
    groups = [("couple", couple), ("single", other)]
    if not couple_first:
        groups.reverse()
    groups.append(("carer", carer))
    people = {name: facts for _, unit in groups for name, facts in unit.items()}
    home = {
        "country": "ENGLAND",
        "region": "LONDON",
        "rent": 10400,
        "tenure_type": "RENT_FROM_COUNCIL",
        "council_tax": 1800,
    }
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {name: {"members": list(unit)} for name, unit in groups},
            "households": {
                "home": {
                    "members": list(people),
                    **{key: {2026: value} for key, value in home.items()},
                }
            },
        }
    )
    place = [name for name, _ in groups].index("couple")
    for name in ("housing_benefit_severe_disability_premium", PREMIUM):
        premium = simulation.calculate(name, 2026)[place]
        assert premium == pytest.approx(rates * 86.05 * 52, abs=0.01), name


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("year, premium", [(2015, 61.85), (2016, 0)])
def test_housing_benefit_counts_the_carer_element_after_april_2015(
    year, premium, reverse
):
    # SI 2006/214 Sch 3 paras 6(2)(b), 6(7)(b) and 12(1)(b)(i). The carer element
    # came into the list with SI 2015/1754 reg 18.
    couple = {
        "patient": {"age": 80, CARER_STOPPED: True},
        "partner": {"age": 78},
    }
    for person in couple.values():
        person.update(state_pension=14200, attendance_allowance=2860)
    if reverse:
        couple = dict(reversed(couple.items()))
    resident = {"age": 45, "pip_dl": 2860, "has_uc_award_with_carer_element": True}
    people = {**couple, "resident": {**resident, "carers_allowance": 0}}
    home = {
        "country": "ENGLAND",
        "region": "LONDON",
        "rent": 10400,
        "tenure_type": "RENT_FROM_COUNCIL",
    }
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {
                "couple": {"members": list(couple)},
                "other": {"members": ["resident"]},
            },
            "households": {
                "home": {
                    "members": list(people),
                    **{key: {year: value} for key, value in home.items()},
                }
            },
        }
    )
    rate = simulation.calculate("housing_benefit_severe_disability_premium", year)
    assert rate[0] == pytest.approx(premium * 52, abs=0.01)
    if year == 2015:
        # Both were born before 6 April 1938, so each pays 20% of
        # 14,200 - 10,660 (ITA 2007 s. 37), which leaves 26,984. 65% of
        # 26,984 - (248.30 + 61.85) x 52 comes off the rent (reg 51).
        award = simulation.calculate("housing_benefit", year)[0]
        assert award == pytest.approx(3343.47, abs=0.01)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("year, premium", [(2016, 61.85), (2017, 62.45), (2018, 0)])
def test_northern_ireland_counts_the_carer_element_after_april_2017(
    year, premium, reverse
):
    # SR 2006/405 Sch 4 para 14: Carer's Allowance alone until 2017.
    paid = {
        "is_disabled_for_benefits": True,
        "dla_sc_category": "MIDDLE",
        "employment_income": 12000,
    }
    couple = {
        "patient": {**paid, "age": 50, CARER_STOPPED: True},
        "partner": {**paid, "age": 48},
    }
    couple["patient"]["housing_benefit_reported"] = 3000
    if reverse:
        couple = dict(reversed(couple.items()))
    resident = {
        "age": 45,
        "dla_sc_category": "MIDDLE",
        "has_uc_award_with_carer_element": True,
        "carers_allowance": 0,
    }
    people = {**couple, "resident": resident}
    home = {
        "country": "NORTHERN_IRELAND",
        "region": "NORTHERN_IRELAND",
        "rent": 10400,
        "tenure_type": "RENT_FROM_COUNCIL",
    }
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {
                "couple": {"members": list(couple), "would_claim_uc": {year: False}},
                "other": {"members": ["resident"]},
            },
            "households": {
                "home": {
                    "members": list(people),
                    **{key: {year: value} for key, value in home.items()},
                }
            },
        }
    )
    rate = simulation.calculate("housing_benefit_severe_disability_premium", year)
    assert rate[0] == pytest.approx(premium * 52, abs=0.01)
    if year == 2016:
        # Income of 21,614.40 is over (114.85 + 45.95 + 61.85) x 52 = 11,577.80,
        # and 65% of the rest comes off the rent (reg 69).
        award = simulation.calculate("housing_benefit", year)[0]
        assert award == pytest.approx(3876.21, abs=0.01)


@pytest.mark.parametrize("stopped, award", list(product((False, True), (0, 0.01))))
def test_only_a_positive_award_counts(stopped, award):
    patient = {**PAID, CARER_STOPPED: stopped}
    resident = {**RESIDENT, "carers_allowance": award}
    rates = 2 - int(stopped) - int(award > 0)
    assert premiums([("ENGLAND", [patient, PAID], [resident])], 2026) == pytest.approx(
        [rates * 86.05 * 52], abs=0.01
    )


@pytest.mark.parametrize("reverse", [True, False])
def test_person_names_and_unit_order_do_not_choose_the_patient(reverse):
    # Income 30628, so 3000 - (30628 - 383.35 * 52) * 20% = 861.24.
    couple = [
        {**p, "age": age, "state_pension": 16000}
        for p, age in ((PATIENT, 80), (PAID, 78))
    ]
    resident = {**RESIDENT, "carers_allowance": 4495.40}
    if reverse:
        couple.reverse()
    names = ["zed", "amy", "bob"] if reverse else ["a", "b", "c"]
    people = {
        name: {key: {2026: value} for key, value in facts.items()}
        for name, facts in zip(names, [*couple, resident], strict=True)
    }
    units = {"couple": {"members": names[:2]}, "resident": {"members": names[2:]}}
    if reverse:
        units = dict(reversed(units.items()))
    home = {
        "members": names,
        "country": {2026: "ENGLAND"},
        "region": {2026: "SOUTH_EAST"},
        "council_tax": {2026: 3000},
    }
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": {"home": home}}
    )
    assert sim.calculate(PREMIUM, 2026)[list(units).index("couple")] == pytest.approx(
        0, abs=0.01
    )
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        861.24, abs=0.01
    )


def test_a_resident_on_a_listed_benefit_is_the_partners_carer():
    partner = {**PAID, KIND: "CARERS_ALLOWANCE"}
    element = {**RESIDENT, "has_uc_award_with_carer_element": True}
    cases = [
        ("ENGLAND", [partner, PATIENT], [element]),
        (
            "ENGLAND",
            [{**partner, "receives_carers_allowance": True}, PATIENT],
            [element],
        ),
        (
            "ENGLAND",
            [partner, PATIENT],
            [element, {**RESIDENT, "receives_carers_allowance": True}],
        ),
    ]
    assert premiums(cases, 2026) == pytest.approx([0, 0, 0], abs=0.01)


@pytest.mark.parametrize("reverse", [True, False])
def test_a_stated_scottish_payment_before_the_model_pays_it(reverse):
    # SSI 2012/319 Sch 1 para 7(2)(b) and (7)(b), as in force on 1 April 2024.
    couple = [PATIENT, {**PAID, KIND: "CARER_SUPPORT_PAYMENT"}]
    resident = {**RESIDENT, "care_hours": 35}
    case = ("SCOTLAND", couple[::-1] if reverse else couple, [resident])
    assert premiums([case], 2024) == pytest.approx([0], abs=0.01)


@pytest.mark.parametrize("reverse", [True, False])
def test_two_resident_partners_care_for_each_other(reverse):
    # Two awards are for two different people (SSCBA 1992 s.70(7ZA)).
    couple = [PATIENT, PAID][:: -1 if reverse else 1]
    residents = [{**RESIDENT, "has_uc_award_with_carer_element": True}] * 2
    names = ["first", "second", "third", "fourth"]
    people = {
        name: {key: {2026: value} for key, value in facts.items()}
        for name, facts in zip(names, [{"age": 80}, {"age": 78}, {}, {}], strict=True)
    }
    for name, facts in zip(names, [*couple, *residents], strict=True):
        people[name] |= {key: {2026: value} for key, value in facts.items()}
    units = {"pensioners": {"members": names[:2]}, "couple": {"members": names[2:]}}
    home = {
        "members": names,
        "country": {2026: "ENGLAND"},
        "council_tax": {2026: 3000},
    }
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": {"home": home}}
    )
    assert sim.calculate(PREMIUM, 2026)[0] == pytest.approx(86.05 * 52, abs=0.01)


def housing_benefit(country, couple, others, year=2026):
    """The couple's Housing Benefit and premium, renting for £10,400."""
    people = {
        f"p{i}": {key: {year: value} for key, value in facts.items()}
        for i, facts in enumerate([*couple, *others])
    }
    names = list(people)
    units = {"couple": {"members": names[:2]}}
    units |= {name: {"members": [name]} for name in names[2:]}
    home = {
        "members": names,
        "country": {year: country},
        "rent": {year: 10_400},
        "tenure_type": {year: "RENT_FROM_COUNCIL"},
    }
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": {"home": home}}
    )
    return [
        sim.calculate(name, year)[0]
        for name in ("housing_benefit", "housing_benefit_severe_disability_premium")
    ]


CARER = {**RESIDENT, "carers_allowance": 4495.40}


@pytest.mark.parametrize("reverse", [True, False])
def test_two_resident_carers_in_northern_ireland(reverse):
    couple = [
        {**facts, "age": age, "state_pension": 14_200}
        for facts, age in ((PATIENT, 80), (PAID, 78))
    ]
    # £10,400 - 65% x (£27,748 - £383.35 x 52), without a premium.
    award, premium = housing_benefit(
        "NORTHERN_IRELAND", couple[:: -1 if reverse else 1], [CARER, CARER]
    )
    assert [award, premium] == pytest.approx([5_321.03, 0], abs=0.01)


def test_another_familys_patient_changes_nothing_for_a_couple():
    # Someone else at home has the hospital entry. The couple gets main's result.
    couple = [{**PAID, "age": age, "state_pension": 16_000} for age in (80, 78)]
    resident = {**PATIENT, "age": 85}
    _, premium = housing_benefit("ENGLAND", couple, [resident, CARER])
    assert premium == pytest.approx(2 * 86.05 * 52, abs=0.01)


@pytest.mark.parametrize("reverse", [True, False])
def test_a_working_age_couple(reverse):
    # SI 2006/213 Sch 3 para 14(2)(b) and (5)(b): both have a carer.
    couple = [
        {"age": 50, "pip_dl": 5000, CARER_STOPPED: True},
        {"age": 48, "pip_dl": 5000},
    ]
    carer = {**RESIDENT, "carers_allowance_reported": 4_258.80}
    _, premium = housing_benefit(
        "ENGLAND", couple[:: -1 if reverse else 1], [carer], 2024
    )
    assert premium == pytest.approx(0, abs=0.01)


def test_only_an_unambiguous_listed_match_removes_the_premium_in_wales():
    support = {**RESIDENT, "receives_carer_support_payment": True}
    allowance = {**RESIDENT, "receives_carers_allowance": True}
    cases = [
        ("WALES", [PATIENT, {**PAID, KIND: kind}], residents)
        for residents in ([support, allowance], [allowance, support])
        for kind in ("NOT_STATED", "CARERS_ALLOWANCE", "CARER_SUPPORT_PAYMENT")
    ]
    # Both residents could care for the partner. Wales lists only the allowance.
    # Where nothing is stated, the shared premium's answer stands: none.
    assert premiums(cases, 2026) == pytest.approx([0, 0, 86.05 * 52] * 2, abs=0.01)


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("nation", ["ENGLAND", "NORTHERN_IRELAND"])
def test_income_support_keeps_the_partner_as_a_carer_herself(nation, reverse):
    # IS Regs 1987 Sch 2 para 13(3A)(b) counts the stopped carer too: one rate.
    # The partner cares for somebody outside the home.
    patient = {"age": 50, "pip_dl": 5000, CARER_STOPPED: True}
    partner = {"age": 48, "pip_dl": 5000, "carers_allowance_reported": 4258.80}
    couple = {"patient": patient, "partner": partner}
    people = {
        name: {key: {2024: value} for key, value in couple[name].items()}
        for name in sorted(couple, reverse=reverse)
    }
    names = list(people)
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"couple": {"members": names}},
            "households": {"home": {"members": names, "country": {2024: nation}}},
        }
    )
    assert sim.calculate("severe_disability_premium", 2024)[0] == pytest.approx(
        81.50 * 52, abs=0.01
    )
