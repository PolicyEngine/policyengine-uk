"""Couples for whom the kind of benefit that a hospital stay stopped decides the
severe disability premium in pensioner Council Tax Reduction.

Where the kind isn't entered, the model takes it to be one that the scheme lists.
Entering it gives the exact answer. SI 2012/2885 Sch 2 para 6 named only Carer's
Allowance in 2015-16, and WSI 2013/3029 Sch 2 para 6 names no Scottish benefit.

The amounts are worked by hand, for 52 weeks. The reduction is the council tax less
20% of income above the applicable amount.
- England, 2015-16: the couple's allowance is 248.30 a week and the single rate
  61.85. With pensions of 13,000 each, tax is 480 each, so income is 25,040: 860.80
  with both rates and 217.56 with one. With 11,400 each, tax is 160 each, so income
  is 22,480: 1,372.80 with both rates and 86.32 with none.
- Wales, 2026-27: 383.35 and 86.05 a week. With 16,000 each, tax is 686 each, so
  income is 30,628, and the bill is 3,000: 2,651.08 with both rates and 861.24 with
  none. With 14,000 each, tax is 286 each, so income is 27,428, and the bill is
  2,000: 1,396.16 with one rate and 501.24 with none.
"""

import pytest

from policyengine_uk import Simulation

PAID = {"aa_category": "HIGHER"}
CARER = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
STOPPED = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CARER_KIND = "carer_benefit_for_caring_for_this_person"
KIND = "disability_benefit_stopped_by_hospital_stay"
CARER_STOPPED = {**PAID, CARER: True}


def premium_and_reduction(nation, year, pension, council_tax, *couple):
    people = {
        f"partner_{i}": {
            name: {year: value}
            for name, value in {"age": 80 - i, "state_pension": pension, **p}.items()
        }
        for i, p in enumerate(couple)
    }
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
            "benunits": {"couple": {"members": list(people)}},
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
        ({}, (4_474.60, 1_396.16)),
        ({KIND: "PERSONAL_INDEPENDENCE_PAYMENT"}, (4_474.60, 1_396.16)),
        ({KIND: "ADULT_DISABILITY_PAYMENT"}, (0, 501.24)),
    ],
)
def test_a_stopped_disability_benefit_in_wales(kind, expected):
    patient = {STOPPED: True, **kind}
    result = premium_and_reduction("WALES", 2026, 14_000, 2_000, PAID, patient)
    assert result == pytest.approx(expected, abs=0.01)
