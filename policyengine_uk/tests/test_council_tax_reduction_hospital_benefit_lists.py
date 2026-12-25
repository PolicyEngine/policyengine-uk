"""Which benefit counts when a hospital stay stops it, in the six working-age
Council Tax Reduction schemes that keep the disability and severe disability
premiums.

The rules are written out below from each scheme's text, without the model's
helpers, for couples under pension age with no Universal Credit and no benefit
still in payment.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUPLES_PER_SCHEME = 100
AA_OR_DLA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
OTHER = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
SCHEMES = {
    "SCOTLAND": ("SCOTLAND", "SCOTLAND", "GLASGOW_CITY"),
    "WALES": ("WALES", "WALES", "CARDIFF"),
    "MERTON": ("ENGLAND", "LONDON", "MERTON"),
    "KINGSTON": ("ENGLAND", "LONDON", "KINGSTON_UPON_THAMES"),
    "NEWHAM": ("ENGLAND", "LONDON", "NEWHAM"),
    "WESTMINSTER": ("ENGLAND", "LONDON", "WESTMINSTER"),
}
PIP = "PERSONAL_INDEPENDENCE_PAYMENT"
SCOTTISH_PAYMENTS = [
    "ADULT_DISABILITY_PAYMENT",
    "PENSION_AGE_DISABILITY_PAYMENT",
    "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE",
]
CARER_ELEMENT = "UNIVERSAL_CREDIT_CARER_ELEMENT"
SUPPORT_PAYMENT = "CARER_SUPPORT_PAYMENT"


def draw_couples(year):
    rng = np.random.default_rng([3264, year])
    # Scotland's payments, and Carer Support Payment, began later.
    benefits = ["NOT_STATED", PIP] + (SCOTTISH_PAYMENTS if year >= 2022 else [])
    carer_benefits = ["NOT_STATED", "CARERS_ALLOWANCE", CARER_ELEMENT] + (
        [SUPPORT_PAYMENT] if year >= 2024 else []
    )
    return [
        dict(
            scheme=scheme,
            ages=rng.integers(40, 56, 2),
            stopped=rng.choice([None, AA_OR_DLA, OTHER, OTHER], 2),
            stated=rng.choice(benefits, 2),
            first_awarded=rng.random(2) < 0.3,
            esa=rng.random(2) < 0.3,
            # "paid", "stopped" or nobody is paid to care for them.
            carer=rng.choice([None, "paid", "stopped"], 2),
            carer_benefit=rng.choice(carer_benefits, 2),
            named=rng.choice([None, 0, 1]),
        )
        for scheme in SCHEMES
        for _ in range(COUPLES_PER_SCHEME)
    ]


def simulate(couples, year):
    people, benunits, households = {}, {}, {}
    for i, couple in enumerate(couples):
        members = [f"p{i}_{k}" for k in range(2)]
        for k, member in enumerate(members):
            carer = couple["carer"][k]
            person = dict(
                age=int(couple["ages"][k]),
                has_own_esa_award=bool(couple["esa"][k]),
                is_council_tax_reduction_applicant=couple["named"] == k,
                disability_benefit_stopped_by_hospital_stay=str(couple["stated"][k]),
                disability_benefit_first_awarded_during_hospital_stay=bool(
                    couple["first_awarded"][k]
                ),
                carer_benefit_for_caring_for_this_person=str(
                    couple["carer_benefit"][k]
                ),
                is_cared_for_by_carer_benefit_recipient=carer == "paid",
                would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay=(
                    carer == "stopped"
                ),
            )
            if couple["stopped"][k] is not None:
                person[couple["stopped"][k]] = True
            people[member] = {name: {year: value} for name, value in person.items()}
        benunits[f"b{i}"] = dict(members=members, would_claim_uc={year: False})
        country, region, area = SCHEMES[couple["scheme"]]
        households[f"h{i}"] = dict(
            members=members,
            country={year: country},
            region={year: region},
            local_authority={year: area},
        )
    return Simulation(
        situation=dict(people=people, benunits=benunits, households=households)
    )


def disability_premium_due(couple, applicant, year):
    """Para 12(1)(a) and (8) in Scotland (10 before April 2022), 10(1)(a) and (8)
    in Wales and London, for one applicant."""
    scheme = couple["scheme"]
    if couple["esa"][applicant]:
        return False
    for patient in range(2):
        stopped, stated = couple["stopped"][patient], couple["stated"][patient]
        paid_before = not couple["first_awarded"][patient]
        own_stay = patient == applicant
        if stopped == AA_OR_DLA:
            due = paid_before
        elif stopped == OTHER and scheme == "SCOTLAND":
            # "Would be in receipt of" one of Scotland's own payments, listed since
            # 20 June 2022. The model reads 30 April.
            if year >= 2023:
                due = paid_before or stated != PIP
            else:
                due = paid_before and stated not in SCOTTISH_PAYMENTS
        elif stopped == OTHER and stated in SCOTTISH_PAYMENTS:
            due = scheme == "MERTON" and paid_before
        elif stopped == OTHER:
            # "As a consequence of the applicant becoming a patient."
            due = paid_before and own_stay
        else:
            due = False
        if due:
            return True
    return False


def severe_disability_premium_due(couple):
    """Para 13(2)(b) and (5) in Scotland, 11(2)(b) and (5) in the others."""
    scheme = couple["scheme"]
    carers = 0
    for k in range(2):
        stopped, stated = couple["stopped"][k], couple["stated"][k]
        if stopped is None:
            return False
        if stopped == OTHER and stated in SCOTTISH_PAYMENTS and scheme != "SCOTLAND":
            return False
        carer, benefit = couple["carer"][k], couple["carer_benefit"][k]
        if carer is None:
            continue
        if benefit == SUPPORT_PAYMENT:
            carers += scheme == "SCOTLAND"
        elif benefit == CARER_ELEMENT:
            carers += scheme in ("SCOTLAND", "WALES") or (
                scheme in ("MERTON", "KINGSTON") and carer == "paid"
            )
        else:
            carers += 1
    return carers < 2


@pytest.mark.parametrize("year", [2019, 2022, 2026])
def test_each_scheme_counts_the_benefits_that_it_lists(year):
    couples = draw_couples(year)
    simulation = simulate(couples, year)
    assert simulation.calculate("is_couple", year).all()

    def result(variable):
        return np.asarray(simulation.calculate(variable, year))

    devolved = np.array([c["scheme"] in ("SCOTLAND", "WALES") for c in couples])
    severe = result("council_tax_reduction_severe_disability_premium")
    premiums = np.where(
        devolved,
        result("council_tax_reduction_working_age_adult_premiums"),
        result("council_tax_reduction_premiums"),
    )
    expected_severe = np.array([severe_disability_premium_due(c) for c in couples])
    np.testing.assert_array_equal(severe > 0, expected_severe)
    # Nobody has another premium, so the rest is the disability premium.
    expected = np.array(
        [
            any(
                disability_premium_due(c, k, year)
                for k in range(2)
                if c["named"] in (None, k)
            )
            for c in couples
        ]
    )
    np.testing.assert_array_equal(premiums - severe > 1, expected)

    # The draw reaches both answers in every scheme.
    for scheme in SCHEMES:
        here = np.array([c["scheme"] == scheme for c in couples])
        for due in (expected, expected_severe):
            assert due[here].any() and not due[here].all()
