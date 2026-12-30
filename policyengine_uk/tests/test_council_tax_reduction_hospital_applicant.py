"""Who applies, in the disability premium that a hospital stay keeps in
Scotland's and Wales's working-age Council Tax Reduction.

Only a person liable for the council tax can apply, and a couple may choose
which liable partner does. So where nobody is named as the applicant, a couple's
result must be the better of the results with each liable partner named. The
second check compares the premium with the paragraphs, written out below for one
applicant and one partner, without the model's helpers.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUPLES = 500
AA_OR_DLA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PIP_OR_SCOTTISH = (
    "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
)


def draw_couples(year, liability_entered):
    rng = np.random.default_rng([3257, year, liability_entered])
    couples = []
    for _ in range(COUPLES):
        first = int(rng.choice([rng.integers(16, 20), rng.integers(16, 71)]))
        # The model reads a wider gap as a parent and child.
        second = int(np.clip(first + rng.integers(-12, 13), 16, 70))
        liable = [(True, True), (True, False), (False, True)][rng.integers(0, 3)]
        couples.append(
            dict(
                country=str(rng.choice(["SCOTLAND", "WALES"])),
                ages=(first, second),
                stopped=rng.choice([None, None, AA_OR_DLA, PIP_OR_SCOTTISH], 2),
                first_awarded=rng.random(2) < 0.3,
                esa=rng.random(2) < 0.3,
                earnings=rng.choice([0, 6_000, 12_000], 2),
                pension=rng.choice([0, 6_000], 2),
                universal_credit=bool(rng.random() < 0.5),
                outside_award=int(rng.choice([0, 0, 1, 1, 2])),
                liable=liable if liability_entered else None,
            )
        )
    return couples


def simulate(couples, year, named=None):
    people, benunits, households = {}, {}, {}
    for i, couple in enumerate(couples):
        members = [f"p{i}_{k}" for k in range(2)]
        for k, member in enumerate(members):
            person = dict(
                age={year: couple["ages"][k]},
                # Someone under 20 is a partner here, not a dependent child.
                is_hbai_adult={year: True},
                has_own_esa_award={year: bool(couple["esa"][k])},
                employment_income={year: int(couple["earnings"][k])},
                weekly_hours={year: 15 if couple["earnings"][k] else 0},
                private_pension_income={year: int(couple["pension"][k])},
                uc_is_ineligible_partner={year: couple["outside_award"] == k},
                is_council_tax_reduction_applicant={year: named == k},
                disability_benefit_first_awarded_during_hospital_stay={
                    year: bool(couple["first_awarded"][k])
                },
            )
            if couple["stopped"][k] is not None:
                person[couple["stopped"][k]] = {year: True}
            if couple["liable"] is not None:
                person["council_tax_reduction_liable_person"] = {
                    year: couple["liable"][k]
                }
            people[member] = person
        benunits[f"b{i}"] = dict(
            members=members,
            would_claim_uc={year: couple["universal_credit"]},
            would_claim_council_tax_reduction={year: True},
        )
        scotland = couple["country"] == "SCOTLAND"
        households[f"h{i}"] = dict(
            members=members,
            country={year: couple["country"]},
            region={year: couple["country"]},
            local_authority={year: "GLASGOW_CITY" if scotland else "CARDIFF"},
            tenure_type={year: "RENT_FROM_COUNCIL"},
            rent={year: 7_200},
            council_tax={year: 2_000},
            savings={year: 0},
        )
    return Simulation(
        situation=dict(people=people, benunits=benunits, households=households)
    )


def premium_due(applicant, partner, scotland, universal_credit, year):
    """SSI 2021/249 Sch 1 para 12, before it SSI 2012/303 Sch 1 para 10, and WSI
    2013/3029 Sch 7 paras 9 and 10, for a couple in the working-age scheme."""
    if not applicant["liable"] or applicant["esa"]:
        return False

    def counts(person):
        # "Was in receipt of", except that Scotland's own payments need only be
        # what the person "would be in receipt of", since 20 June 2022. The model
        # reads 30 April.
        scottish_payment = scotland and year >= 2023
        return person["stopped"] and (
            not person["first_awarded"]
            or (scottish_payment and person["stopped"] == PIP_OR_SCOTTISH)
        )

    if universal_credit:
        # Scotland, para 12(8) and (9): a patient with a part in the award, or who
        # applies, is treated as having limited capability for work.
        return bool(
            scotland
            and year >= 2022
            and applicant["award"]
            and not applicant["stopped"]
            and counts(partner)
            and not partner["award"]
            and (year >= 2023 or partner["under_pension_age"])
        )
    own_stay = counts(applicant) and applicant["under_pension_age"]
    partners_stay = counts(partner) and partner["under_pension_age"]
    if not scotland and partner["stopped"] == PIP_OR_SCOTTISH:
        partners_stay = False
    return bool(own_stay or partners_stay)


@pytest.mark.parametrize("liability_entered", [False, True])
@pytest.mark.parametrize("year", [2019, 2022, 2026])
def test_unnamed_couple_gets_the_better_of_the_two_applications(
    year, liability_entered
):
    couples = draw_couples(year, liability_entered)
    unnamed = simulate(couples, year)
    named = [simulate(couples, year, named=k) for k in range(2)]

    def per_couple(variable):
        return np.asarray(unnamed.calculate(variable, year)).reshape(-1, 2)

    def by_name(variable):
        return np.stack(
            [np.asarray(s.calculate(variable, year)) for s in named], axis=1
        )

    assert unnamed.calculate("is_couple", year).all()
    liable = per_couple("council_tax_reduction_liable_person").astype(bool)
    anyone = liable.any(axis=1)

    # The better of the two applications. Naming someone who isn't liable names
    # nobody. A couple whose older partner can apply as a pensioner has no
    # working-age premium until the younger one is named.
    pensioner = np.asarray(unnamed.calculate("council_tax_reduction_pensioner", year))
    for variable in (
        "council_tax_reduction_working_age_adult_premiums",
        "council_tax_reduction",
    ):
        result = np.asarray(unnamed.calculate(variable, year))
        results = by_name(variable)
        best = np.where(liable, results, 0).max(axis=1)
        compared = anyone
        if variable != "council_tax_reduction":
            compared = anyone & ~pensioner
        np.testing.assert_allclose(result[compared], best[compared], atol=0.01)
        for k in range(2):
            np.testing.assert_allclose(
                result[~liable[:, k]], results[~liable[:, k], k], atol=0.01
            )

    # The paragraphs. Where the severe disability premium is due too, the total
    # doesn't show whether this one is.
    premium = np.asarray(
        unnamed.calculate("council_tax_reduction_working_age_adult_premiums", year) > 0
    )
    premiums = by_name("council_tax_reduction_working_age_adult_premiums") > 0
    alone = ~np.asarray(
        unnamed.calculate("council_tax_reduction_severe_disability_premium", year) > 0
    )
    pension_age = per_couple("has_attained_state_pension_credit_qualifying_age")
    award = per_couple("is_uc_single_or_joint_claimant").astype(bool)
    has_uc = unnamed.calculate(
        "council_tax_reduction_working_age_has_universal_credit", year
    )
    in_scheme = unnamed.calculate("council_tax_reduction_devolved_working_age", year)
    due = np.zeros((COUPLES, 2), dtype=bool)
    for i, couple in enumerate(couples):
        people = [
            dict(
                liable=liable[i, k],
                esa=couple["esa"][k],
                stopped=couple["stopped"][k],
                first_awarded=couple["first_awarded"][k],
                under_pension_age=not pension_age[i, k],
                award=award[i, k],
            )
            for k in range(2)
        ]
        for k in range(2):
            due[i, k] = in_scheme[i] and premium_due(
                people[k],
                people[1 - k],
                couple["country"] == "SCOTLAND",
                has_uc[i],
                year,
            )
    np.testing.assert_array_equal(premium[alone], due.any(axis=1)[alone])
    both_ways = liable & (alone & ~pensioner)[:, None]
    np.testing.assert_array_equal(premiums[both_ways], due[both_ways])

    # The draw reaches couples whose result depends on who applies, and couples
    # with one liable partner who does and doesn't get the premium.
    one_liable = liable.sum(axis=1) == 1
    assert (liable.all(axis=1) & due.any(axis=1) & ~due.all(axis=1)).any()
    assert (one_liable & due.any(axis=1)).any()
    assert (one_liable & in_scheme & ~due.any(axis=1)).any()
    if year >= 2022:
        assert (has_uc & due.any(axis=1)).any()
