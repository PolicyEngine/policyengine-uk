"""Hospital matches under SI 2006/214 Sch 3, SI 2006/213 Sch 3 and SI 2015/1754."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_hospital_carer_order import CARER_STOPPED, KIND, PREMIUM
from policyengine_uk.tests.test_household_carer_match import HB


def homes(year, reverse, *, single=False, working=False, nation="ENGLAND", two=False):
    people, units, households = {}, {}, {}
    allowance = "CARERS_ALLOWANCE"
    element = "UNIVERSAL_CREDIT_CARER_ELEMENT"
    for prefix, age in (("older", 84), ("younger", 74)):
        paid = {"attendance_allowance": 2860, "state_pension": 16000}
        eldest = 80
        if working:
            paid = {"pip_dl": 2860, "employment_income": 12000}
            if nation == "NORTHERN_IRELAND":
                paid = {"dla_sc_category": "MIDDLE", "employment_income": 12000}
            eldest = 50
        head = {**paid, "age": eldest, CARER_STOPPED: True, "is_household_head": True}
        if working:
            head["housing_benefit_reported"] = 3000
        partner = {**paid, "age": eldest - 2, KIND: allowance if single else element}
        carer = {"age": 45, "pip_dl": 2860, "receives_carers_allowance": True}
        if single:
            other = [{**paid, "age": age, CARER_STOPPED: True, KIND: allowance}]
            families = [[head, partner], other, [carer]]
            if two:
                families.extend(
                    [[{**paid, "age": 82, KIND: allowance}], [{**carer, "age": 44}]]
                )
        else:
            other = [
                {**paid, "age": eldest - 0.25 / 365, KIND: allowance},
                {**paid, "age": eldest - 2, KIND: "NOT_STATED", CARER_STOPPED: False},
            ]
            uc = {"age": 44, "pip_dl": 2860, "has_uc_award_with_carer_element": True}
            if nation == "NORTHERN_IRELAND":
                for resident in (carer, uc):
                    del resident["pip_dl"]
                    resident["dla_sc_category"] = "MIDDLE"
            families = [[head, partner], other, [uc], [carer]]
        members = {}
        for i, family in enumerate(families):
            ids = []
            for j, facts in enumerate(family):
                key = f"{prefix}{i}{j}"
                ids.append(key)
                members[key] = {name: {year: value} for name, value in facts.items()}
            units[f"{prefix}{i}"] = {"members": ids, "would_claim_uc": {year: False}}
        if reverse:
            members = dict(reversed(members.items()))
        people.update(members)
        households[prefix] = {
            "members": list(members),
            "country": {year: nation},
            "region": {year: "LONDON" if nation == "ENGLAND" else nation},
            "rent": {year: 10400},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "council_tax": {year: 0 if nation == "NORTHERN_IRELAND" else 3000},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": households}
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_stopped_single_cannot_take_current_carer(reverse):
    sim = homes(2026, reverse, single=True)
    # Both partners have counted care, (2 - 2) x £86.05 x 52.
    for name in (HB, PREMIUM):
        assert sim.calculate(name, 2026)[::3] == pytest.approx([0.0000] * 2, abs=0.001)
    # £10,400 less 65% of (£30,628 - £383.35 x 52).
    assert sim.calculate("housing_benefit", 2026)[::3] == pytest.approx(
        [3449.0300] * 2, abs=0.001
    )
    assert sim.calculate("council_tax_reduction", 2026) == pytest.approx(
        [861.2400] * 2, abs=0.001
    )


def disabled_child(year, reverse, child_kind, two):
    """A stopped patient, a partner and a child, both with a stated carer."""
    paid = {"attendance_allowance": 2860, "state_pension": 16000}
    people = {
        "patient": {**paid, "age": 80, CARER_STOPPED: True, "is_household_head": True},
        "child": {"age": 13, "dla_sc_category": "MIDDLE", KIND: child_kind},
        "partner": {**paid, "age": 78, KIND: "CARERS_ALLOWANCE"},
        "resident": {"age": 45, "pip_dl": 2860, "receives_carers_allowance": True},
    }
    second = ["resident"]
    if two:
        second.append("other")
        people["other"] = {"age": 44, "has_uc_award_with_carer_element": True}
        for name in second:
            people[name]["is_blind"] = True
            people[name].pop("pip_dl", None)
    people = {
        k: {n: {year: v} for n, v in facts.items()} for k, facts in people.items()
    }
    if reverse:
        people = dict(reversed(people.items()))
    first = [name for name in people if name not in second]
    declines = {"would_claim_uc": {year: False}}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "first": {"members": first, **declines},
                "second": {"members": second, **declines},
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {year: "ENGLAND"},
                    "region": {year: "LONDON"},
                    "rent": {year: 10400},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "council_tax": {year: 3000},
                }
            },
        }
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "child_kind, two",
    [("CARERS_ALLOWANCE", False), ("UNIVERSAL_CREDIT_CARER_ELEMENT", True)],
)
def test_stated_partner_comes_before_a_stated_child(child_kind, two, reverse):
    sim = disabled_child(2026, reverse, child_kind, two)
    # The patient's carer still counts and the partner's is paid, so
    # (2 - 2) x £86.05 x 52, whoever is entered first.
    for name in (HB, PREMIUM):
        assert sim.calculate(name, 2026)[0] == pytest.approx(0.0000, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_two_allowances_go_to_current_recipients(reverse):
    sim = homes(2026, reverse, single=True, two=True)
    # The 82-year-old and the partner take the two awards. Both partners
    # still have counted care, so neither has a premium.
    for name in (HB, PREMIUM):
        assert sim.calculate(name, 2026)[::5] == pytest.approx([0.0000] * 2, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("working", [False, True])
@pytest.mark.parametrize("nation", ["ENGLAND", "SCOTLAND", "WALES"])
@pytest.mark.parametrize("year", [2015, 2016])
def test_only_listed_award_takes_a_place(year, nation, working, reverse):
    sim = homes(year, reverse, working=working, nation=nation)
    # One stopped award in A, one current allowance in B. From 2016 the
    # UC element also counts in A. One rate is £61.85 x 52 in both years.
    expected = [3216.2000 if year == 2015 else 0.0000, 3216.2000]
    assert sim.calculate(HB, year)[[0, 1, 4, 5]] == pytest.approx(
        expected * 2, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("year", [2017, 2018])
def test_ni_working_age_element_start(year, reverse):
    sim = homes(year, reverse, working=True, nation="NORTHERN_IRELAND")
    # SR 2006/405 Sch 4 para 14. £62.45 x 52, then £64.30 x 52.
    expected = [3247.4000, 3247.4000] if year == 2017 else [0.0000, 3343.6000]
    assert sim.calculate(HB, year)[[0, 1, 4, 5]] == pytest.approx(
        expected * 2, abs=0.001
    )
