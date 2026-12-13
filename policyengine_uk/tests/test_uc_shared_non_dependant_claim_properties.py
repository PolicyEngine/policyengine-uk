"""Universal Credit assigns a shared non-dependant to one claim."""

from unittest.mock import patch

import numpy as np
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_uk import CountryTaxBenefitSystem, Simulation

PROPERTY_SYSTEM = CountryTaxBenefitSystem()
YEAR = 2026
ANNUAL_CONTRIBUTION = 96.55 * 12
NOT_KNOWN = "NOT_KNOWN"
HEAD = "HOUSEHOLD_HEAD_FAMILY"
OTHER = "OTHER_JOINT_OCCUPIERS"
TREATMENT = st.sampled_from((NOT_KNOWN, HEAD, OTHER))
RENT = st.sampled_from((1_440, 12_000, 40_000))
PROPERTY_SETTINGS = settings(max_examples=12, deadline=None, derandomize=True)
HOUSING_OUTPUTS = (
    "uc_non_dep_deductions",
    "LHA_allowed_bedrooms",
    "LHA_additional_bedrooms",
    "lha_renter_has_non_dependant",
    "uc_housing_costs_element",
)


def simulate(
    claims,
    adults,
    *,
    source=None,
    blind=(),
    rent=12_000,
    tenure="RENT_PRIVATELY",
    renter_age=50,
    housing_costs=None,
    child_age=None,
):
    """A household with one renter per claim flag, and non-paying adults.

    `source` places the non-paying adults in a renter's benefit unit.
    Otherwise each adult has a separate, non-claiming unit.
    """
    people, benunits = {}, {}
    for i, claims_uc in enumerate(claims):
        renter = f"renter_{i}"
        people[renter] = dict(
            age=renter_age,
            is_household_head=i == 0,
            is_claimant_or_partner=True,
            is_blind=i in blind,
        )
        benunits[f"family_{i}"] = dict(
            members=[renter],
            liable_for_share_of_household_rent=i > 0,
            claims_universal_credit=claims_uc,
        )
        if housing_costs is not None:
            benunits[f"family_{i}"]["would_claim_uc_housing_costs_element"] = (
                housing_costs[i]
            )
    for i, (age, treatment, overnight) in enumerate(adults):
        name = f"adult_{i}"
        people[name] = dict(
            age=age,
            is_household_head=False,
            is_claimant_or_partner=source is None,
            dla_sc_middle_plus=overnight,
            has_non_resident_overnight_carer=overnight,
        )
        if age == 16:
            people[name].update(
                current_education="NOT_IN_EDUCATION",
                is_before_first_september_following_16th_birthday=False,
            )
        if treatment != NOT_KNOWN:
            people[name]["uc_non_dependant_first_treated_by"] = treatment
        if source is None:
            benunits[f"adult_family_{i}"] = dict(
                members=[name],
                claims_universal_credit=False,
            )
        else:
            benunits[f"family_{source}"]["members"].append(name)
    if child_age is not None:
        people["child"] = dict(age=child_age, is_claimant_or_partner=False)
        benunits["adult_family_0"]["members"].append("child")
    households = {
        "home": dict(
            members=list(people), rent=rent, tenure_type=tenure, brma="MAIDSTONE"
        )
    }
    situation = {
        entity: {
            name: {
                variable: value if variable == "members" else {YEAR: value}
                for variable, value in record.items()
            }
            for name, record in records.items()
        }
        for entity, records in (
            ("people", people),
            ("benunits", benunits),
            ("households", households),
        )
    }
    with patch(
        "policyengine_uk.simulation.CountryTaxBenefitSystem",
        side_effect=PROPERTY_SYSTEM.clone,
    ):
        return Simulation(situation=situation)


@PROPERTY_SETTINGS
@given(
    head_claims=st.booleans(),
    third_claims=st.booleans(),
    age=st.one_of(st.just(16), st.integers(20, 65)),
    treatment=TREATMENT,
    overnight=st.booleans(),
    rent=RENT,
    source=st.integers(0, 2),
    renter_age=st.sampled_from((30, 50)),
    housing_costs=st.tuples(st.booleans(), st.booleans(), st.booleans()),
)
@example(
    head_claims=True,
    third_claims=False,
    age=26,
    treatment=NOT_KNOWN,
    overnight=False,
    rent=12_000,
    source=1,
    renter_age=50,
    housing_costs=(True, True, True),
)
@example(
    head_claims=True,
    third_claims=True,
    age=26,
    treatment=HEAD,
    overnight=True,
    rent=40_000,
    source=1,
    renter_age=50,
    housing_costs=(True, True, True),
)
@example(
    head_claims=True,
    third_claims=True,
    age=26,
    treatment=OTHER,
    overnight=True,
    rent=40_000,
    source=1,
    renter_age=50,
    housing_costs=(True, True, True),
)
@example(
    head_claims=True,
    third_claims=False,
    age=16,
    treatment=OTHER,
    overnight=False,
    rent=40_000,
    source=0,
    renter_age=30,
    housing_costs=(True, True, True),
)
@example(
    head_claims=True,
    third_claims=False,
    age=16,
    treatment=NOT_KNOWN,
    overnight=True,
    rent=40_000,
    source=0,
    renter_age=30,
    housing_costs=(True, True, True),
)
@example(
    head_claims=True,
    third_claims=False,
    age=26,
    treatment=HEAD,
    overnight=False,
    rent=12_000,
    source=1,
    renter_age=50,
    housing_costs=(False, True, True),
)
@example(
    head_claims=True,
    third_claims=False,
    age=26,
    treatment=NOT_KNOWN,
    overnight=False,
    rent=12_000,
    source=1,
    renter_age=50,
    housing_costs=(False, False, True),
)
def test_shared_non_dependant_treatment_ignores_benefit_unit_coding(
    head_claims,
    third_claims,
    age,
    treatment,
    overnight,
    rent,
    source,
    renter_age,
    housing_costs,
):
    claims = (head_claims, True, third_claims)
    adults = [(age, treatment, overnight)]
    inside = simulate(
        claims,
        adults,
        source=source,
        rent=rent,
        renter_age=renter_age,
        housing_costs=housing_costs,
    )
    outside = simulate(
        claims,
        adults,
        rent=rent,
        renter_age=renter_age,
        housing_costs=housing_costs,
    )
    claims = np.array(claims)
    recipient = expected_claim(claims & housing_costs, treatment)
    expected_assignment = [0] * len(claims) + [
        0 if recipient is None else recipient + 1
    ]
    for sim in (inside, outside):
        np.testing.assert_array_equal(
            sim.calculate("uc_non_dependant_claim", YEAR), expected_assignment
        )
    if recipient is None:
        # Standalone calculations can still count the adult in their own unit.
        return
    for variable in (
        *HOUSING_OUTPUTS,
        "LHA_category",
        "is_lha_shared_accommodation_rate_specified_renter",
    ):
        a = inside.calculate(variable, YEAR)[claims]
        b = outside.calculate(variable, YEAR)[: len(claims)][claims]
        if variable == "LHA_category":
            np.testing.assert_array_equal(
                np.asarray(a), np.asarray(b), err_msg=variable
            )
        else:
            np.testing.assert_allclose(a, b, err_msg=variable)
    # The benefit cap's age-16 proxy depends on benefit-unit membership.
    if age >= 20:
        np.testing.assert_allclose(
            inside.calculate("universal_credit", YEAR)[claims],
            outside.calculate("universal_credit", YEAR)[: len(claims)][claims],
            err_msg="universal_credit",
        )


def expected_claim(claims, treatment):
    """The first candidate in family order, preferring a valid explicit input."""
    candidates = [i for i, claims_uc in enumerate(claims) if claims_uc]
    if treatment == OTHER:
        sharers = [i for i in candidates if i != 0]
        if sharers:
            return sharers[0]
    return candidates[0] if candidates else None


@PROPERTY_SETTINGS
@given(age=st.integers(0, 15), treatment=TREATMENT)
@example(age=8, treatment=OTHER)
def test_child_of_assigned_non_dependant_adds_a_room_to_the_parents_claim(
    age, treatment
):
    claims = (True, True)
    adults = [(40, treatment, False)]
    before = simulate(claims, adults)
    after = simulate(claims, adults, child_age=age)
    recipient = before.calculate("uc_non_dependant_claim", YEAR)[len(claims)] - 1
    assert 0 <= recipient < len(claims)

    # Paragraph 9(2)(g) requires a responsible adult in the extended benefit
    # unit. The model follows that adult's assignment for this child's family.
    rooms_before = before.calculate("LHA_allowed_bedrooms", YEAR)[: len(claims)]
    rooms_after = after.calculate("LHA_allowed_bedrooms", YEAR)[: len(claims)]
    expected_delta = np.arange(len(claims)) == recipient
    np.testing.assert_array_equal(rooms_after - rooms_before, expected_delta)
    flags_before = before.calculate("lha_renter_has_non_dependant", YEAR)[: len(claims)]
    flags_after = after.calculate("lha_renter_has_non_dependant", YEAR)[: len(claims)]
    assert flags_before[recipient]
    np.testing.assert_array_equal(flags_after, flags_before)


@PROPERTY_SETTINGS
@given(
    claims=st.lists(st.booleans(), min_size=1, max_size=4),
    rent=st.sampled_from((0, 1_440, 12_000)),
    blind=st.sets(st.integers(0, 3)),
    adults=st.lists(
        st.tuples(st.integers(20, 65), TREATMENT, st.just(False)),
        min_size=1,
        max_size=4,
    ),
)
@example(claims=[False, False], blind=set(), adults=[(26, OTHER, False)], rent=12_000)
@example(claims=[True, True], blind=set(), adults=[(26, OTHER, False)], rent=0)
@example(claims=[True, True], blind=set(), adults=[(26, NOT_KNOWN, False)], rent=12_000)
@example(
    claims=[True, True],
    rent=12_000,
    blind=set(),
    adults=[(26, NOT_KNOWN, False), (26, OTHER, False)],
)
@example(
    claims=[True, True],
    rent=12_000,
    blind={0},
    adults=[(26, HEAD, False), (20, OTHER, False)],
)
@example(
    claims=[False, False, True, True],
    rent=12_000,
    blind=set(),
    adults=[(26, HEAD, False), (26, OTHER, False)],
)
def test_each_shared_non_dependant_gives_at_most_one_contribution_and_bedroom(
    claims, blind, adults, rent
):
    sim = simulate(claims, adults, source=len(claims) - 1, blind=blind, rent=rent)
    expected_assignments = np.zeros(len(adults), dtype=int)
    expected_rooms = np.ones(len(claims))
    expected_contributions = np.zeros(len(claims))
    for i, (age, treatment, _) in enumerate(adults):
        recipient = expected_claim(claims, treatment)
        if recipient is None:
            continue
        # The model chooses one recipient using the treatment input or default.
        # Paragraph 10(1)(c) gives that claim a bedroom for this non-dependant.
        expected_assignments[i] = recipient + 1
        expected_rooms[recipient] += 1
        # Paras 15 and 16 suppress the contribution alone.
        if recipient not in blind and age >= 21:
            expected_contributions[recipient] += ANNUAL_CONTRIBUTION

    rooms = sim.calculate("LHA_allowed_bedrooms", YEAR)
    np.testing.assert_array_equal(rooms[claims], expected_rooms[claims])
    np.testing.assert_allclose(
        sim.calculate("uc_non_dep_deductions", YEAR),
        expected_contributions,
        atol=0.01,
        rtol=0,
    )
    has_non_dependant = sim.calculate("lha_renter_has_non_dependant", YEAR)
    np.testing.assert_array_equal(has_non_dependant[claims], expected_rooms[claims] > 1)
    assignment = sim.calculate("uc_non_dependant_claim", YEAR)
    np.testing.assert_array_equal(assignment[: len(claims)], 0)
    np.testing.assert_array_equal(assignment[len(claims) :], expected_assignments)


@PROPERTY_SETTINGS
@given(
    claims=st.booleans(),
    blind=st.booleans(),
    rent=st.sampled_from((0, 1_440, 12_000)),
    adults=st.lists(
        st.tuples(st.integers(20, 65), st.just(NOT_KNOWN), st.booleans()),
        max_size=3,
    ),
)
@example(claims=True, blind=False, rent=12_000, adults=[(26, NOT_KNOWN, True)])
@example(claims=False, blind=False, rent=12_000, adults=[(26, NOT_KNOWN, False)])
@example(claims=True, blind=False, rent=0, adults=[(26, NOT_KNOWN, False)])
def test_one_renter_with_external_non_dependants_matches_base(
    claims, blind, rent, adults
):
    sim = simulate(
        [claims],
        adults,
        blind=(0,) if blind else (),
        rent=rent,
        tenure="RENT_FROM_COUNCIL",
    )
    # e6909e8de3 pooled outside adults on the sole claiming renter.
    # Even without a rent amount, the head's legal role can count them.
    overnight = [care for _, _, care in adults]
    head_care = claims and any(overnight)
    contribution = (
        ANNUAL_CONTRIBUTION
        * sum(age >= 21 and not care for age, _, care in adults)
        * (claims and not blind)
    )
    base = {
        "uc_non_dep_deductions": [contribution, *([0] * len(adults))],
        "LHA_additional_bedrooms": [head_care, *overnight],
        "LHA_allowed_bedrooms": [
            1 + claims * len(adults) + head_care,
            *(1 + care for care in overnight),
        ],
        "lha_renter_has_non_dependant": [
            claims and bool(adults),
            *([False] * len(adults)),
        ],
        # Sch 4 paras 33 and 14(3): rent less contributions, floored at nil.
        "uc_housing_costs_element": [
            max(rent - contribution, 0),
            *([0] * len(adults)),
        ],
    }
    for variable, expected in base.items():
        np.testing.assert_allclose(
            sim.calculate(variable, YEAR), expected, atol=0.01, rtol=0, err_msg=variable
        )
