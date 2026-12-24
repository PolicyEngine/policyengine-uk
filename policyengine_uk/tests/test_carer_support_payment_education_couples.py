"""The education bar on Carer Support Payment never adds a carer to a couple.

SSI 2023/302 reg 13 ends the entitlement of some people under 20 in education
or training. ``is_barred_from_carer_support_payment_by_education`` says whether
it does. It doesn't show who a couple care for, so it can't be the reason that
two partners count as caring for two different people.

Each test draws couples and calculates them twice, as drawn and with the input
false for everyone. It does so with every amount worked out by the model, and
with each input that can supply or take away an entitlement. Then:

1. ``partners_care_for_same_severely_disabled_person`` is the same, exactly.
2. The Universal Credit carer element, the Pension Credit carer addition and the
   carer premiums, Council Tax Reduction's included, are never higher. The one
   exception is a couple who care for the same person, where the award passes
   from the barred partner to the other one: a carer in full-time education
   needs that award for the carer element (Universal Credit Regulations 2013
   reg 30(1)(b)), so it can bring in one element where there was none.
3. Outside Scotland, and from age 20, nothing changes at all.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUPLES = 160
INPUT = "is_barred_from_carer_support_payment_by_education"
SAME_PERSON = "partners_care_for_same_severely_disabled_person"
AWARD = 4_495.40
# Every input that supplies an award or an entitlement, with the values drawn.
SUPPLIED = {
    "carer_support_payment_pre_couple_limit": (0, AWARD),
    "carer_support_payment_pre_overlap": (0, AWARD),
    "carer_support_payment": (0, AWARD),
    "carers_allowance_pre_couple_limit": (0, AWARD),
    "carers_allowance_pre_overlap": (0, AWARD),
    "carers_allowance": (0, AWARD),
    "receives_carer_support_payment": (False, True),
    "receives_carers_allowance": (False, True),
    "receives_carer_benefit": (False, True),
    "is_entitled_to_carer_benefit": (False, True),
}
CARER_AMOUNTS = (
    "uc_carer_element",
    "carer_minimum_guarantee_addition",
    "carer_premium",
    "council_tax_reduction_carer_premium",
    "council_tax_reduction_working_age_carers",
)
AWARDS = ("universal_credit", "pension_credit", "council_tax_reduction")


def drawn_couples(seed, supplied):
    """Couples who mostly care, claim and report an award, one or both of them
    under 20 and barred, in either order. The input is also drawn for people
    it can't touch: those aged 20 or over, and those outside Scotland."""
    rng = np.random.default_rng(seed)

    def pick(*values):
        return values[rng.integers(len(values))]

    couples = []
    for _ in range(COUPLES):
        partners = []
        for age in (pick(16, 17, 19, 19, 20), pick(18, 19, 20, 25, 40, 70)):
            person = {
                "age": age,
                "care_hours": pick(0, 34, 35, 35, 35),
                "carers_allowance_reported": pick(0, 4_000, 4_000),
                "would_claim_carers_allowance": pick(True, True, True, False),
                "cares_for_severely_disabled_person": pick(True, True, True, False),
                "employment_income": pick(0, 0, 0, 10_608, 10_608.52, 20_000),
                "is_in_full_time_education_for_carers_allowance": pick(
                    False, False, True
                ),
                "uc_limited_capability_for_WRA": pick(False, False, False, True),
                "is_claimant_or_partner": True,
                INPUT: pick(True, True, False),
            }
            if supplied:
                person[supplied] = pick(*SUPPLIED[supplied])
            partners.append(person)
        if rng.integers(2):
            partners.reverse()
        couples.append((pick("SCOTLAND", "SCOTLAND", "SCOTLAND", "ENGLAND"), partners))
    return couples


def calculate(couples, year, barred):
    people, benunits, households = {}, {}, {}
    for i, (country, partners) in enumerate(couples):
        names = [f"c{i}_{j}" for j in range(2)]
        for name, person in zip(names, partners):
            inputs = person if barred else {**person, INPUT: False}
            people[name] = {key: {year: value} for key, value in inputs.items()}
        benunits[f"b{i}"] = {"members": names}
        households[f"h{i}"] = {
            "members": names,
            "country": {year: country},
            "council_tax": {year: 1_500},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


@pytest.mark.parametrize("supplied", [None, *SUPPLIED])
def test_the_education_input_never_adds_a_carer(supplied):
    year = 2025 + ([None, *SUPPLIED].index(supplied) % 3)
    couples = drawn_couples(3232, supplied)
    without = calculate(couples, year, barred=False)
    with_bar = calculate(couples, year, barred=True)

    same = with_bar.calculate(SAME_PERSON, year).values
    np.testing.assert_array_equal(same, without.calculate(SAME_PERSON, year).values)

    def by_couple(simulation, name):
        return simulation.calculate(name, year).values.reshape(COUPLES, 2)

    entitled = by_couple(with_bar, "is_entitled_to_carer_benefit")
    entitled_before = by_couple(without, "is_entitled_to_carer_benefit")
    award_passes = same & (entitled & ~entitled_before).any(axis=1)
    for name in CARER_AMOUNTS:
        after = with_bar.calculate(name, year).values
        before = without.calculate(name, year).values
        higher = after > before
        if name == "uc_carer_element":
            student = by_couple(
                with_bar, "is_in_full_time_education_for_carers_allowance"
            )
            newly = (entitled & ~entitled_before & student).any(axis=1)
            higher &= ~(award_passes & newly & (before == 0))
        assert not higher.any(), (name, np.flatnonzero(higher)[:5])

    touched = np.array(
        [
            country == "SCOTLAND" and any(p[INPUT] and p["age"] < 20 for p in partners)
            for country, partners in couples
        ]
    )
    assert touched.any() and not touched.all()
    for name in CARER_AMOUNTS + ("universal_credit", "pension_credit"):
        np.testing.assert_array_equal(
            with_bar.calculate(name, year).values[~touched],
            without.calculate(name, year).values[~touched],
        )
