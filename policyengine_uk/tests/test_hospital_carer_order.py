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


@pytest.mark.parametrize("days, award", list(product((27, 28, 29), (0, 0.01))))
def test_only_a_stay_exceeding_28_days_and_a_positive_award_count(days, award):
    # The caller supplies the adjudicated hospital fact, not a duration.
    patient = {**PAID, CARER_STOPPED: days > 28}
    resident = {**RESIDENT, "carers_allowance": award}
    rates = 2 - int(days > 28) - int(award > 0)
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


def test_stated_kind_excludes_an_incompatible_carer_and_self_care():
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
    assert premiums(cases, 2026) == pytest.approx([86.05 * 52, 86.05 * 52, 0], abs=0.01)


def test_only_an_unambiguous_listed_match_removes_the_premium_in_wales():
    support = {**RESIDENT, "receives_carer_support_payment": True}
    allowance = {**RESIDENT, "receives_carers_allowance": True}
    cases = [
        ("WALES", [PATIENT, {**PAID, KIND: kind}], residents)
        for residents in ([support, allowance], [allowance, support])
        for kind in ("NOT_STATED", "CARERS_ALLOWANCE", "CARER_SUPPORT_PAYMENT")
    ]
    # Both residents could care for the partner. Wales lists only the allowance.
    assert premiums(cases, 2026) == pytest.approx(
        [86.05 * 52, 0, 86.05 * 52] * 2, abs=0.01
    )
