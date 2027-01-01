"""Working-age CTR couple test, SSI 2021/249 Sch 1 para 13 and
SSI 2012/303 Sch 1 and WSI 2013/3029 Sch 7 para 11.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

STOPPED = "would_receive_aa_or_dla_care_but_for_hospital_stay"
OTHER = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CARER = "is_cared_for_by_carer_benefit_recipient"
SEVERE = "council_tax_reduction_severe_disability_premium"


def simulate(year, cases):
    people, units, homes = {}, {}, {}
    for i, (country, adults) in enumerate(cases):
        members = []
        for j, adult in enumerate(adults):
            name = f"p{i}_{j}"
            members.append(name)
            people[name] = {key: {year: value} for key, value in adult.items()}
        units[f"b{i}"] = dict(members=members, would_claim_uc={year: False})
        homes[f"h{i}"] = dict(
            members=members,
            region={year: country},
            local_authority={
                year: "GLASGOW_CITY" if country == "SCOTLAND" else "CARDIFF"
            },
            tenure_type={year: "RENT_PRIVATELY"},
            rent={year: 9_880},
            council_tax={year: 2_000},
        )
    return Simulation(situation=dict(people=people, benunits=units, households=homes))


def test_couple_keeps_single_rate():
    cases = []
    for country in ("SCOTLAND", "WALES"):
        payment = (
            "adp_daily_living_category" if country == "SCOTLAND" else "pip_dl_category"
        )
        for applicant in (0, 1):
            partners = [{"age": 40, payment: "STANDARD"}, {"age": 38, STOPPED: True}]
            partners[applicant]["is_council_tax_reduction_applicant"] = True
            cases.extend([(country, partners), (country, partners[::-1])])
    sim = simulate(2026, cases)
    # Weekly severe 86.05, ordinary 64, allowances 150.15 and 159.85.
    for name, expected in (
        (SEVERE, 4_474.6000),
        ("council_tax_reduction_working_age_adult_premiums", 7_802.6000),
        (
            "council_tax_reduction_working_age_applicable_amount",
            [15_610.4000] * 4 + [16_114.8000] * 4,
        ),
    ):
        np.testing.assert_allclose(
            sim.calculate(name, 2026), expected, atol=0.001, rtol=0
        )


@pytest.mark.parametrize("country", ["SCOTLAND", "WALES"])
def test_hospital_conditions(country):
    paid = dict(age=40, pip_dl=1)
    patient = {"age": 38, STOPPED: True}
    # The fact itself means more than 28 days: no day count reaches the model.
    # Paragraph (5) asks "would ... be in receipt", without requiring an
    # earlier payment.
    single = 4_474.6000  # 86.05 * 52
    cases = [
        ([paid, {"age": 38, STOPPED: False, OTHER: False}], 0),
        ([paid, {"age": 38, STOPPED: True, OTHER: False}], single),
        ([patient], 0),
        ([patient, {"age": 40, OTHER: True}], single),
        (
            [
                paid,
                dict(
                    patient, disability_benefit_first_awarded_during_hospital_stay=True
                ),
            ],
            single,
        ),
        ([paid | {CARER: True}, patient], single),
        ([paid | {CARER: True}, patient | {CARER: True}], 0),
        ([paid, dict(patient, pip_dl=0)], single),
        ([paid, dict(patient, pip_dl=0.01)], 8_949.2000),  # 172.10 * 52
        (
            [
                paid,
                {
                    "age": 38,
                    OTHER: True,
                    "disability_benefit_stopped_by_hospital_stay": "ADULT_DISABILITY_PAYMENT",
                },
            ],
            single if country == "SCOTLAND" else 0,
        ),
    ]
    sim = simulate(2026, [(country, adults) for adults, _ in cases])
    np.testing.assert_allclose(
        sim.calculate(SEVERE, 2026), [amount for _, amount in cases], atol=0.001, rtol=0
    )


def test_adult_disability_payment_counts_from_2022():
    adults = [
        {"age": 40, "adp_daily_living_category": "STANDARD"},
        {
            "age": 38,
            OTHER: True,
            "disability_benefit_stopped_by_hospital_stay": "ADULT_DISABILITY_PAYMENT",
        },
    ]
    for adult in adults:
        adult["has_transferred_to_adp"] = True
    sim = simulate(2022, [("SCOTLAND", adults), ("SCOTLAND", adults[::-1])])
    # SSI 2021/249 Sch 1 para 17, 69.40 * 52.
    np.testing.assert_allclose(
        sim.calculate(SEVERE, 2022), 3_608.8000, atol=0.001, rtol=0
    )


def test_scottish_predecessor():
    sim = simulate(
        2015, [("SCOTLAND", [dict(age=40, pip_dl=1), {"age": 38, STOPPED: True}])]
    )
    # SSI 2012/303 Sch 1 Part 4, 61.85 * 52.
    np.testing.assert_allclose(
        sim.calculate(SEVERE, 2015), 3_216.2000, atol=0.001, rtol=0
    )
