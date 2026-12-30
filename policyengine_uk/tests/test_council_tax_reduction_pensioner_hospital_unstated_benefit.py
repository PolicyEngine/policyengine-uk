"""Couples for whom a fact that can be entered decides the severe disability premium
in pensioner Council Tax Reduction: which benefit a hospital stay stopped, or whom a
carer at home cares for.

Where a stopped benefit isn't stated, the model takes it to be one that the scheme
lists. Entering it gives the exact answer. SI 2012/2885 Sch 2 para 6 named only
Carer's Allowance in 2015-16, and WSI 2013/3029 Sch 2 para 6 names no Scottish
benefit.

The amounts are worked by hand, for 52 weeks. The reduction is the council tax less
20% of income above the applicable amount.
- England, 2015-16: the couple's allowance is 248.30 a week and the single rate
  61.85. With pensions of 13,000 each, tax is 480 each, so income is 25,040: 860.80
  with both rates and 217.56 with one. With 11,400 each, tax is 160 each, so income
  is 22,480: 1,372.80 with both rates, 729.56 with one and 86.32 with none.
- England and Wales, 2026-27: 383.35 and 86.05 a week. With 16,000 each, tax is 686
  each, so income is 30,628, and the bill is 3,000: 2,651.08 with both rates,
  1,756.16 with one and 861.24 with none.
- Wales, 2026-27, where only the partner of 60 can apply: the working-age scheme
  has 159.85 for the couple, 64 for the disability premium, 31.40 for the enhanced
  one and one rate of 86.05, so 341.30 a week: 423.92. In England the council's own
  scheme decides, and the model has none for this home: nil.
"""

import pytest

from policyengine_uk import Simulation

PAID = {"aa_category": "HIGHER"}
YOUNGER_APPLIES = {"ENGLAND": 0, "WALES": 423.92}
CARER = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
STOPPED = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CARER_KIND = "carer_benefit_for_caring_for_this_person"
CARED_FOR = "is_cared_for_by_carer_benefit_recipient"
KIND = "disability_benefit_stopped_by_hospital_stay"
CARER_STOPPED = {**PAID, CARER: True}


def premium_and_reduction(nation, year, pension, council_tax, *couple, residents=()):
    people = {
        f"partner_{i}": {
            name: {year: value}
            for name, value in {"age": 75 - i, "state_pension": pension, **p}.items()
        }
        for i, p in enumerate(couple)
    }
    benunits = {"couple": {"members": list(people)}}
    for i, resident in enumerate(residents):
        name = f"resident_{i}"
        people[name] = {fact: {year: value} for fact, value in resident.items()}
        benunits[name] = {"members": [name], "would_claim_uc": {year: False}}
    home = {
        "members": list(people),
        "country": {year: nation},
        "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
        "tenure_type": {year: "OWNED_OUTRIGHT"},
        "council_tax": {year: council_tax},
        "savings": {year: 0},
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": {"home": home},
        }
    )
    return [
        simulation.calculate("council_tax_reduction" + name, year)[0]
        for name in ("_pensioner_severe_disability_premium", "")
    ]


@pytest.mark.parametrize(
    "kind, one_carer, both_carers",
    [
        ({}, (3_216.20, 217.56), (0, 86.32)),
        ({CARER_KIND: "CARERS_ALLOWANCE"}, (3_216.20, 217.56), (0, 86.32)),
        (
            {CARER_KIND: "UNIVERSAL_CREDIT_CARER_ELEMENT"},
            (6_432.40, 860.80),
            (6_432.40, 1_372.80),
        ),
    ],
)
def test_a_stopped_carer_benefit_in_england_in_2015(kind, one_carer, both_carers):
    """Both partners still receive Attendance Allowance."""
    patient = {**CARER_STOPPED, **kind}
    one = premium_and_reduction("ENGLAND", 2015, 13_000, 2_000, PAID, patient)
    assert one == pytest.approx(one_carer, abs=0.01)
    both = premium_and_reduction("ENGLAND", 2015, 11_400, 2_000, patient, patient)
    assert both == pytest.approx(both_carers, abs=0.01)


@pytest.mark.parametrize(
    "kind, both_carers",
    [
        ({}, (0, 861.24)),
        ({CARER_KIND: "CARERS_ALLOWANCE"}, (0, 861.24)),
        ({CARER_KIND: "CARER_SUPPORT_PAYMENT"}, (8_949.20, 2_651.08)),
    ],
)
def test_two_stopped_carer_benefits_in_wales(kind, both_carers):
    patient = {**CARER_STOPPED, **kind}
    result = premium_and_reduction("WALES", 2026, 16_000, 3_000, patient, patient)
    assert result == pytest.approx(both_carers, abs=0.01)


@pytest.mark.parametrize(
    "kind, expected",
    [
        ({}, (4_474.60, 1_756.16)),
        ({KIND: "PERSONAL_INDEPENDENCE_PAYMENT"}, (4_474.60, 1_756.16)),
        ({KIND: "ADULT_DISABILITY_PAYMENT"}, (0, 861.24)),
    ],
)
def test_a_stopped_disability_benefit_in_wales(kind, expected):
    patient = {STOPPED: True, **kind}
    result = premium_and_reduction("WALES", 2026, 16_000, 3_000, PAID, patient)
    assert result == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("nation", ["ENGLAND", "WALES", "SCOTLAND"])
@pytest.mark.parametrize("applicant", ["older", "younger", "both", "nobody"])
def test_a_working_age_partner_who_applies(nation, applicant):
    """The older partner's Attendance Allowance stopped in hospital, and the partner
    of 60 receives Personal Independence Payment. In England and Wales the pensioner
    scheme covers only an applicant of pension age, so the working-age scheme decides
    where the younger partner alone is named. In Scotland the older partner applies."""
    applies = "is_council_tax_reduction_applicant"
    older = {
        "would_receive_aa_or_dla_care_but_for_hospital_stay": True,
        applies: applicant in ("older", "both"),
    }
    younger = {
        "age": 60,
        "state_pension": 0,
        "private_pension_income": 16_000,
        "pip_dl_category": "ENHANCED",
        applies: applicant in ("younger", "both"),
    }
    premium, reduction = premium_and_reduction(
        nation, 2026, 16_000, 3_000, older, younger
    )
    none = applicant == "younger" and nation != "SCOTLAND"
    assert premium == pytest.approx(0 if none else 4_474.60, abs=0.01)
    if nation != "SCOTLAND":
        expected = YOUNGER_APPLIES[nation] if none else 1_756.16
        assert reduction == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("nation", ["ENGLAND", "WALES"])
@pytest.mark.parametrize("liable", ["older", "younger"])
@pytest.mark.parametrize("named", ["older", "younger", "nobody"])
def test_only_a_partner_liable_for_the_council_tax_can_apply(nation, liable, named):
    """The couple of the test above, with one of them liable. Naming the other one
    as the applicant names nobody."""
    older = {"would_receive_aa_or_dla_care_but_for_hospital_stay": True}
    younger = {
        "age": 60,
        "state_pension": 0,
        "private_pension_income": 16_000,
        "pip_dl_category": "ENHANCED",
    }
    for name, partner in (("older", older), ("younger", younger)):
        partner["council_tax_reduction_liable_person"] = liable == name
        partner["is_council_tax_reduction_applicant"] = named == name
    result = premium_and_reduction(nation, 2026, 16_000, 3_000, older, younger)
    expected = (0, YOUNGER_APPLIES[nation])
    if liable == "older":
        expected = (4_474.60, 1_756.16)
    assert result == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("nation", ["ENGLAND", "WALES"])
@pytest.mark.parametrize("liable", ["older", "younger"])
def test_a_stopped_carer_benefit_never_raises_the_premium(nation, liable):
    """Both partners are paid a disability benefit, and the older one's carer lost
    theirs to the stay. The couple get one rate, whichever of them can apply, in the
    scheme of the one who can."""
    older = {**CARER_STOPPED, "council_tax_reduction_liable_person": liable == "older"}
    younger = {
        "age": 60,
        "state_pension": 0,
        "private_pension_income": 16_000,
        "pip_dl_category": "ENHANCED",
        "council_tax_reduction_liable_person": liable == "younger",
    }
    premium, reduction = premium_and_reduction(
        nation, 2026, 16_000, 3_000, older, younger
    )
    if liable == "older":
        assert premium == pytest.approx(4_474.60, abs=0.01)
        assert reduction == pytest.approx(1_756.16, abs=0.01)
    else:
        assert reduction == pytest.approx(YOUNGER_APPLIES[nation], abs=0.01)


@pytest.mark.parametrize(
    "named, expected",
    [
        # The model takes the resident to care for the partner who isn't the patient,
        # so each partner has a carer.
        ({}, (0, 861.24)),
        # The resident cares for somebody who lives elsewhere.
        ({CARED_FOR: False}, (4_474.60, 1_756.16)),
    ],
)
def test_a_resident_carer_and_a_stopped_carer_benefit(named, expected):
    """England. Both partners receive Attendance Allowance, and the carer's benefit of
    the one entered second stopped."""
    resident = {
        "age": 40,
        "pip_dl_category": "ENHANCED",
        "receives_carers_allowance": True,
        **named,
    }
    partner, patient = {**PAID, **named}, {**CARER_STOPPED, **named}
    result = premium_and_reduction(
        "ENGLAND", 2026, 16_000, 3_000, partner, patient, residents=[resident]
    )
    assert result == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "stated, expected",
    [
        # Either could be the partner's carer, so the couple stay without a premium.
        ({}, (0, 86.32)),
        ({CARER_KIND: "UNIVERSAL_CREDIT_CARER_ELEMENT"}, (3_216.20, 729.56)),
        ({CARER_KIND: "CARERS_ALLOWANCE"}, (0, 86.32)),
    ],
)
def test_two_resident_carers_in_england_in_2015(stated, expected):
    """The patient's Attendance Allowance and their carer's benefit both stopped. The
    other partner is named as cared for, and either resident could be the carer."""
    partner = {**PAID, CARED_FOR: True, **stated}
    patient = {
        "would_receive_aa_or_dla_care_but_for_hospital_stay": True,
        CARER: True,
        CARED_FOR: False,
    }
    disabled = {"age": 40, "dla_sc_category": "HIGHER", CARED_FOR: False}
    residents = [
        {**disabled, "receives_carers_allowance": True},
        {**disabled, "has_uc_award_with_carer_element": True},
    ]
    result = premium_and_reduction(
        "ENGLAND", 2015, 11_400, 2_000, partner, patient, residents=residents
    )
    assert result == pytest.approx(expected, abs=0.01)
