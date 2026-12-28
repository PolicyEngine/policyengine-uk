"""Carers whose benefit a pensioner Council Tax Reduction scheme doesn't list, in
the hospital rules for couples.

is_cared_for_by_carer_benefit_recipient says who has a paid carer. A benefit that
the scheme doesn't list can take that carer out of the count, and never gives a
carer to anyone. SI 2012/2885 Sch 2 para 6, WSI 2013/3029 Sch 2 para 6 and SSI
2012/319 Sch 1 para 7.
"""

import pytest

from policyengine_uk import Simulation

CARER_STOPPED = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
CARED_FOR = "is_cared_for_by_carer_benefit_recipient"
STATED = "carer_benefit_for_caring_for_this_person"
AA_STOPPED = "would_receive_aa_or_dla_care_but_for_hospital_stay"
ADULT_BENEFIT_STOPPED = (
    "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
)
ALLOWANCE = {"receives_carers_allowance": True}
ELEMENT = {"has_uc_award_with_carer_element": True}
SUPPORT = {"receives_carer_support_payment": True}
DISABLED = {"aa_category": "HIGHER"}
# Attendance Allowance starts at pension age, so younger residents have this.
DISABLED_RESIDENT = {"pip_dl_category": "ENHANCED"}


def premium_and_reduction(nation, year, pension, *families):
    """The first family's severe disability premium and the home's Council Tax
    Reduction. The bill is 2,000, and each member of the first family has a State
    Pension of ``pension``."""
    people, benunits = {}, {}
    for number, family in enumerate(families):
        names = [f"person_{number}_{i}" for i in range(len(family))]
        for name, facts in zip(names, family):
            facts = {"has_uc_award_with_carer_element": False, **facts}
            if number == 0:
                facts["state_pension"] = pension
            people[name] = {key: {year: value} for key, value in facts.items()}
        benunits[f"family_{number}"] = {
            "members": names,
            "would_claim_uc": {year: False},
        }
    home = {
        "members": list(people),
        "country": {year: nation},
        "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
        "tenure_type": {year: "OWNED_OUTRIGHT"},
        "council_tax": {year: 2_000},
        "savings": {year: 0},
    }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": {"home": home}}
    )
    return [
        sim.calculate("council_tax_reduction" + suffix, year)[0]
        for suffix in ("_pensioner_severe_disability_premium", "")
    ]


@pytest.mark.parametrize(
    "nation, year, pension, premium, reduction",
    [
        # The man of 73 reached pension age after April 2016, so the couple get no
        # Savings Credit.
        ("ENGLAND", 2024, 14_000, 81.50 * 52, 1_022.80),
        ("WALES", 2026, 18_000, 86.05 * 52, 116.16),
    ],
)
def test_an_unlisted_payment_gives_the_couple_no_other_carer(
    nation, year, pension, premium, reduction
):
    """Two residents care for the same person, one on Carer Support Payment and one on
    the carer element. The scheme doesn't list the payment, which doesn't make the
    element a carer for the pensioner. The patient's stopped carer leaves one rate."""
    couple = [
        {**DISABLED, "age": 75, CARER_STOPPED: True},
        {**DISABLED, "age": 73},
    ]
    residents = [
        {"age": 45, "is_blind": True, **SUPPORT},
        {**DISABLED_RESIDENT, "age": 43, **ELEMENT},
    ]
    result = premium_and_reduction(nation, year, pension, couple, residents)
    assert result == pytest.approx([premium, reduction], abs=0.01)


def test_partners_who_care_for_the_same_person_do_not_care_for_each_other():
    """England, 2024-25: the couple live alone, and the patient is blind."""
    couple = [
        {"age": 75, "is_blind": True, AA_STOPPED: True, CARER_STOPPED: True, **ELEMENT},
        {**DISABLED, "age": 73, **SUPPORT},
    ]
    result = premium_and_reduction("ENGLAND", 2024, 14_000, couple)
    assert result == pytest.approx([81.50 * 52, 1_497.04], abs=0.01)


@pytest.mark.parametrize("stopped", [False, True])
def test_a_stopped_benefit_changes_nothing_for_a_couple_who_do_not_need_it(stopped):
    """Scotland lists Child Disability Payment for the applicant's partner (para
    7(2)(b)(ii)), so the couple keep both rates, whatever else stopped."""
    couple = [
        {**DISABLED, "age": 75},
        {
            "age": 60,
            "has_middle_or_higher_cdp_care_award": True,
            ADULT_BENEFIT_STOPPED: stopped,
        },
    ]
    premium, _ = premium_and_reduction("SCOTLAND", 2026, 14_000, couple)
    assert premium == pytest.approx(172.10 * 52, abs=0.01)


@pytest.mark.parametrize(
    "nation, year, carers, weekly",
    [
        # Each could be the partner's, and Wales lists only one of them.
        ("WALES", 2026, (SUPPORT, ALLOWANCE), 86.05),
        ("WALES", 2026, (ALLOWANCE, SUPPORT), 86.05),
        ("WALES", 2026, (ALLOWANCE, ELEMENT), 0),
        ("SCOTLAND", 2026, (ALLOWANCE, SUPPORT), 0),
        # The carer element isn't listed in the first year of each pair.
        ("ENGLAND", 2015, (ALLOWANCE, ELEMENT), 61.85),
        ("ENGLAND", 2016, (ALLOWANCE, ELEMENT), 0),
        ("SCOTLAND", 2015, (ALLOWANCE, ELEMENT), 61.85),
        ("SCOTLAND", 2016, (ALLOWANCE, ELEMENT), 0),
        ("WALES", 2016, (ALLOWANCE, ELEMENT), 61.85),
        ("WALES", 2017, (ALLOWANCE, ELEMENT), 0),
    ],
)
@pytest.mark.parametrize("together", [False, True])
def test_a_named_partner_whose_carer_could_be_on_an_unlisted_benefit(
    nation, year, carers, weekly, together
):
    """The partner is named as cared for and two residents are carers. The couple lose
    the premium only if the partner's carer must be on a listed benefit."""
    couple = [
        {**DISABLED, "age": 80, CARER_STOPPED: True, CARED_FOR: False},
        {**DISABLED, "age": 78, CARED_FOR: True},
    ]
    residents = [
        {**DISABLED_RESIDENT, "age": 40, CARED_FOR: False, **c} for c in carers
    ]
    residents[1][CARED_FOR] = True
    families = [residents] if together else [[r] for r in residents]
    premium, _ = premium_and_reduction(nation, year, 14_000, couple, *families)
    assert premium == pytest.approx(weekly * 52, abs=0.01)


@pytest.mark.parametrize(
    "patient, resident, weekly",
    [(ALLOWANCE, SUPPORT, 0), (SUPPORT, ALLOWANCE, 86.05)],
)
def test_the_model_takes_a_carer_in_the_family_before_a_resident(
    patient, resident, weekly
):
    """Nobody is named. The model takes the patient to care for the partner, so the
    patient's own benefit decides in Wales, and not the resident's."""
    couple = [
        {**DISABLED, "age": 80, CARER_STOPPED: True, **patient},
        {**DISABLED, "age": 78},
    ]
    premium, _ = premium_and_reduction(
        "WALES", 2026, 14_000, couple, [{**DISABLED_RESIDENT, "age": 40, **resident}]
    )
    assert premium == pytest.approx(weekly * 52, abs=0.01)


@pytest.mark.parametrize(
    "stated, weekly", [("CARERS_ALLOWANCE", 0), ("CARER_SUPPORT_PAYMENT", 86.05)]
)
def test_a_stated_benefit_decides(stated, weekly):
    """Wales. A resident is on each benefit, and the caller says which is the
    partner's."""
    couple = [
        {**DISABLED, "age": 80, CARER_STOPPED: True, CARED_FOR: False},
        {**DISABLED, "age": 78, CARED_FOR: True, STATED: stated},
    ]
    residents = [
        [{**DISABLED_RESIDENT, "age": 40, CARED_FOR: False, **carer}]
        for carer in (ALLOWANCE, SUPPORT)
    ]
    premium, _ = premium_and_reduction("WALES", 2026, 14_000, couple, *residents)
    assert premium == pytest.approx(weekly * 52, abs=0.01)


@pytest.mark.parametrize("carer, weekly", [(ALLOWANCE, 0), (SUPPORT, 86.05)])
def test_a_stated_benefit_that_no_carer_at_home_gets_does_not_count(carer, weekly):
    """Wales. Nobody is named, so the partner's carer is the resident. The partner's
    carer is stated to be on Carer's Allowance."""
    couple = [
        {**DISABLED, "age": 78, STATED: "CARERS_ALLOWANCE"},
        {**DISABLED, "age": 80, CARER_STOPPED: True},
    ]
    premium, _ = premium_and_reduction(
        "WALES", 2026, 14_000, couple, [{**DISABLED_RESIDENT, "age": 40, **carer}]
    )
    assert premium == pytest.approx(weekly * 52, abs=0.01)
