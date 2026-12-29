"""Property-based tests for who claims Council Tax Reduction in a household
of several families.

Only a person liable to pay the council tax is in a class entitled to a
reduction (SI 2012/2885 Sch 1 paras 2-3; SI 2013/3029 regs 22-25; SSI
2021/249 reg 13; SSI 2012/319 reg 14). The model takes the household head
(the household reference person, a householder) as the liable resident, and
families liable for a share of the rent as jointly liable with the head's.

Where the rent is shared, the Default Scheme excludes full-time students
who are not pensioners (Sch paras 3(2), 74 and 75(1)). Newham's working-age
scheme counts students (paras 24 and 29(5) refer to the blank para 75).

Invariants, for any generated population of households, including ties in
age, no head flagged, several heads flagged, sharer families with no member
aged 18 or over, and adults in higher education. Invariants marked "pin"
restate the formula, so they guard against regressions rather than check it
independently.

1. One head: exactly one family in each household contains the household
   head. With one or more members flagged, it holds a flagged member; with
   none, it holds a member of the greatest age.
2. Only the head's family claims if nobody else shares the rent. Where
   rent is shared, the head's family claims whenever the adult head is
   eligible under the student rules. This includes a grandparent heading
   a family whose claimant and partner are 17-year-old parents. Everyone
   liable is 18 or over (LGFA 1992 s.6(5)) and in the head's family or a
   sharer family. Here the model treats liability as joint when another
   rent-sharing family has an adult, students included.
   A family claims exactly when at least one liable member meets the
   student rules for that claim.
3. Simulated reductions: no family outside the claimants gets one, and a
   household's total never exceeds its council tax. (Reported reductions,
   used where a scheme is not modelled, are outside this test.)
4. Non-dependants: no applicant or partner of a claimant family
   (is_council_tax_reduction_applicant_or_partner) is a non-dependant (the
   applicant's family, SI 2012/2885 reg 9(2)(a)). Pin: no member of a sharer
   family is one except a member outside its applicant's family
   (is_benefit_unit_non_dependant_for_council_tax_reduction), and every
   adult outside the claimant families, the sharer families and boarders'
   and lodgers' families is one.
5. Differential: where the input flags exactly one member of a household,
   or no household in the simulation has the input (so the flag's formula
   picks the eldest), the family holding the head is the one holding the
   person-level is_household_head flag.
   (Every programme reads the same head; see
   test_household_head_agreement_properties.py.)
6. Not age: with one head flagged, raising every other adult's age above
   the head's does not change who claims when family roles, Pension Credit
   age eligibility and each family's scheme are held fixed.
7. No-op: where the flagged head is strictly the eldest member and the rent
   is not shared, the claimant family is the eldest adult's family, the
   previous rule.
8. Shares: where all claims count the same tenants, their shares sum to at
   most one. In Newham each claim uses its own scheme's divisor, so the
   shares can sum to more than one. The award limit in 3 still applies.
"""

import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

YEAR = 2026
PROPERTY_SETTINGS = settings(
    max_examples=20,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
SCHEMES = [
    ("ENGLAND", "MAIDSTONE"),
    ("ENGLAND", "MERTON"),
    ("ENGLAND", "KINGSTON_UPON_THAMES"),
    ("ENGLAND", "NEWHAM"),
    ("ENGLAND", "WESTMINSTER"),
    ("ENGLAND", "OXFORD"),
    ("SCOTLAND", "CITY_OF_EDINBURGH"),
    ("WALES", "CARDIFF"),
]
HEAD_FLAGS = ["one", "unset", "none", "several"]
# Ages around State Pension age and repeated values, so ties are common.
adult_age = st.one_of(
    st.sampled_from([18, 25, 40, 66, 67, 80, 85]), st.integers(18, 100)
)
money = st.floats(0, 40_000, allow_nan=False, allow_infinity=False)


@st.composite
def family(draw):
    return dict(
        ages=draw(st.lists(adult_age, min_size=1, max_size=2)),
        child_age=draw(st.one_of(st.none(), st.integers(0, 15))),
        earnings=draw(st.lists(money, min_size=2, max_size=2)),
        # Each adult is sometimes in higher education.
        students=draw(
            st.lists(st.sampled_from([False, False, True]), min_size=2, max_size=2)
        ),
        sharer=draw(st.booleans()),
        # Outside the first family: sometimes a single person aged 15-17.
        minor_age=draw(st.one_of(st.none(), st.none(), st.integers(15, 17))),
        # In the first family: sometimes a couple of parents aged 16-17 with
        # a baby, living in the head's family (#1896's parent-couple rule).
        minor_parents=draw(st.one_of(st.none(), st.none(), st.integers(16, 17))),
    )


def adult_ages(fam, f):
    """The family's adults (none for a minor-only family after the first)."""
    return [] if f > 0 and fam["minor_age"] is not None else fam["ages"]


@st.composite
def households(draw):
    families = draw(st.lists(family(), min_size=1, max_size=4))
    adults = sum(len(adult_ages(fam, f)) for f, fam in enumerate(families))
    return dict(
        families=families,
        scheme=draw(st.sampled_from(SCHEMES)),
        council_tax=draw(st.floats(0, 4_000, allow_nan=False)),
        rent=draw(money),
        savings=draw(st.floats(0, 20_000, allow_nan=False)),
        head_flags=draw(st.sampled_from(HEAD_FLAGS)),
        # Which adult is flagged ("one"), or which are ("several").
        head_choice=draw(st.lists(st.integers(0, adults - 1), min_size=1)),
    )


population = st.lists(households(), min_size=1, max_size=8)


def build(population, age_override=None):
    """One situation for the whole population, plus per-person facts.

    age_override(house, adult_index, age, flagged) -> new age, if given.
    """
    people, benunits, homes = {}, {}, {}
    facts = dict(flagged=[], age=[], household=[], benunit=[], sharer=[])
    benunit_index = 0
    for h, house in enumerate(population):
        country, local_authority = house["scheme"]
        if house["head_flags"] == "one":
            flagged_adults = {house["head_choice"][0]}
        elif house["head_flags"] == "several":
            flagged_adults = set(house["head_choice"])
        else:
            flagged_adults = set()
        members, adult_index = [], 0
        for f, fam in enumerate(house["families"]):
            ids = []
            for i, age in enumerate(adult_ages(fam, f)):
                pid = f"h{h}_f{f}_adult_{i}"
                flagged = adult_index in flagged_adults
                if age_override is not None:
                    age = age_override(house, adult_index, age, flagged)
                person = {
                    "age": age,
                    "employment_income": fam["earnings"][i],
                    "in_HE": fam["students"][i],
                }
                if house["head_flags"] != "unset":
                    person["is_household_head"] = flagged
                # The pinned cap case requires four liable adults. Under
                # s 6(4) the two students would drop out of inferred liability.
                if house.get("bill_limit_binds", False):
                    person["council_tax_reduction_liable_person"] = True
                    person["is_in_full_time_education"] = fam["students"][i]
                people[pid] = person
                ids.append(pid)
                facts["flagged"].append(flagged)
                facts["age"].append(age)
                adult_index += 1
            if f == 0 and fam["minor_parents"] is not None:
                for i in range(3):
                    pid = f"h{h}_f{f}_young_{i}"
                    age = fam["minor_parents"] if i < 2 else 0
                    people[pid] = {"age": age, "is_parent": i < 2}
                    if house["head_flags"] != "unset":
                        people[pid]["is_household_head"] = False
                    ids.append(pid)
                    facts["flagged"].append(False)
                    facts["age"].append(age)
            child_age = fam["child_age"]
            if f > 0 and fam["minor_age"] is not None:
                child_age = fam["minor_age"]
            if child_age is not None:
                pid = f"h{h}_f{f}_child"
                people[pid] = {"age": child_age}
                if house["head_flags"] != "unset":
                    people[pid]["is_household_head"] = False
                ids.append(pid)
                facts["flagged"].append(False)
                facts["age"].append(child_age)
            facts["household"].extend([h] * len(ids))
            facts["benunit"].extend([benunit_index] * len(ids))
            # Only families after the first can have the rent-sharing flag.
            facts["sharer"].append(fam["sharer"] and f > 0)
            benunits[f"h{h}_f{f}"] = {
                "members": ids,
                "liable_for_share_of_household_rent": fam["sharer"] and f > 0,
                "claims_all_entitled_benefits": True,
                "would_claim_uc": True,
            }
            members.extend(ids)
            benunit_index += 1
        homes[f"h{h}"] = {
            "members": members,
            "country": country,
            "local_authority": local_authority,
            "council_tax": house["council_tax"],
            "rent": house["rent"],
            "tenure_type": "RENT_PRIVATELY",
            "savings": house["savings"],
        }
    situation = {
        group: {
            name: {
                key: value if key == "members" else {YEAR: value}
                for key, value in entity.items()
            }
            for name, entity in entities.items()
        }
        for group, entities in (
            ("people", people),
            ("benunits", benunits),
            ("households", homes),
        )
    }
    return situation, {k: np.array(v) for k, v in facts.items()}


def calc(simulation, variable, map_to=None):
    return np.asarray(simulation.calculate(variable, YEAR, map_to=map_to))


def household_of_benunit(facts):
    """The household index of each benefit unit."""
    households = np.zeros(facts["sharer"].size, dtype=int)
    households[facts["benunit"]] = facts["household"]
    return households


def per_household(values, facts):
    """Sum benefit-unit values within each household."""
    return np.bincount(household_of_benunit(facts), weights=values.astype(float))


def single_adult_family(age, *, student=False, sharer=False):
    """Complete generator-shaped facts for a pinned single-adult family."""
    return dict(
        ages=[age],
        child_age=None,
        earnings=[0.0, 0.0],
        students=[student, False],
        sharer=sharer,
        minor_age=None,
        minor_parents=None,
    )


@PROPERTY_SETTINGS
# #3138: Two liable students make the mixed-scheme awards exceed the bill.
@example(
    population=[
        dict(
            families=[
                single_adult_family(70),
                single_adult_family(40, sharer=True),
                single_adult_family(20, student=True, sharer=True),
                single_adult_family(21, student=True, sharer=True),
            ],
            scheme=("ENGLAND", "NEWHAM"),
            bill_limit_binds=True,
            council_tax=3_000.0,
            rent=12_000.0,
            savings=0.0,
            head_flags="one",
            head_choice=[0],
        )
    ]
)
# The national pensioner scheme includes this liable student of Pension Credit age.
@example(
    population=[
        dict(
            families=[
                single_adult_family(70, student=True),
                single_adult_family(40, sharer=True),
            ],
            scheme=("ENGLAND", "MAIDSTONE"),
            council_tax=3_000.0,
            rent=12_000.0,
            savings=0.0,
            head_flags="one",
            head_choice=[0],
        )
    ]
)
@given(population)
def test_claimant_invariants(population):
    situation, facts = build(population)
    sim = Simulation(situation=situation)
    head = calc(sim, "benunit_contains_household_head")
    claimant = calc(sim, "council_tax_reduction_claimant_benunit")
    sharer = facts["sharer"] & ~head
    shared = per_household(sharer, facts) > 0
    n_households = shared.size
    person_household = facts["household"]
    unit_household = household_of_benunit(facts)
    person_head_family = head[facts["benunit"]]

    # 1. One head, holding a flagged member if any, else the eldest.
    assert np.all(per_household(head, facts) == 1)
    for h in range(n_households):
        in_h = person_household == h
        flagged = facts["flagged"][in_h]
        if population[h]["head_flags"] in ("one", "several"):
            assert np.any(flagged & person_head_family[in_h])
        elif population[h]["head_flags"] == "none" or not all(
            house["head_flags"] == "unset" for house in population
        ):
            ages = facts["age"][in_h]
            assert np.any((ages == ages.max()) & person_head_family[in_h])

    # 2. Claimants.
    claimants = per_household(claimant, facts)
    assert np.all(claimants[~shared] == 1)  # every head here is 18 or over
    age = calc(sim, "age")
    has_adult = np.zeros(claimant.size, dtype=bool)
    np.logical_or.at(has_adult, facts["benunit"], facts["age"] >= 18)
    # No independent tenants are generated. A rent sharer under 18 cannot
    # share council tax liability (LGFA 1992 s 6(5)). The model counts a
    # liable student as sharing it.
    joint = per_household(sharer & has_adult, facts) > 0
    assert np.array_equal(joint, calc(sim, "council_tax_reduction_claims_are_joint"))
    assert not np.any(claimant & ~has_adult)
    liable = calc(sim, "council_tax_reduction_liable_person")
    head_person = calc(sim, "is_resolved_household_head")
    in_head_or_sharer = (head | sharer)[facts["benunit"]]
    assert np.all(age[liable] >= 18)
    assert np.all(in_head_or_sharer[liable])
    # The generator supplies no independent tenants. Every liable person
    # is an applicant or partner, so the family's benefit test applies.
    applicant_or_partner = calc(sim, "is_council_tax_reduction_applicant_or_partner")
    assert np.all(applicant_or_partner[liable])
    pensioner = calc(sim, "council_tax_reduction_pensioner")
    qualifying_age = calc(sim, "has_attained_state_pension_credit_qualifying_age")
    default_excluded = calc(sim, "in_HE") & ~(
        qualifying_age & pensioner[facts["benunit"]]
    )
    newham = np.array(
        [house["scheme"] == ("ENGLAND", "NEWHAM") for house in population]
    )
    # Newham counts part-time students in the pensioner's divisor. Without an
    # entry of full-time study a student counts as full-time. Only the homes
    # with bill_limit_binds have one.
    entered = np.array([house.get("bill_limit_binds", False) for house in population])
    default_excluded &= ~(newham & entered)[person_household] | calc(
        sim, "is_in_full_time_education"
    )
    newham_working_age = newham[unit_household] & ~pensioner
    excluded_student = (
        shared[person_household]
        & default_excluded
        & ~newham_working_age[facts["benunit"]]
    )
    head_adult = np.zeros(claimant.size, dtype=bool)
    np.logical_or.at(
        head_adult,
        facts["benunit"],
        head_person & (age >= 18) & ~excluded_student,
    )
    assert np.all(claimant[head_adult])
    has_liable = np.zeros(claimant.size, dtype=bool)
    np.logical_or.at(has_liable, facts["benunit"], liable & ~excluded_student)
    assert np.array_equal(claimant, has_liable)

    # 3. Simulated reductions: none outside claimant families; never above
    # the council tax.
    reduction = calc(sim, "simulated_council_tax_reduction_benunit")
    assert np.all(reduction[~claimant] == 0)
    council_tax = calc(sim, "council_tax")
    assert np.all(per_household(reduction, facts) <= council_tax + 0.01)

    # Keep the pinned Newham example above the bill before its limit applies.
    if any(house.get("bill_limit_binds", False) for house in population):
        local = calc(sim, "newham_council_tax_reduction")
        uncapped = per_household(np.where(pensioner, reduction, local), facts)
        capped = per_household(reduction, facts)
        for h, house in enumerate(population):
            if house.get("bill_limit_binds", False):
                assert uncapped[h] > council_tax[h]
                assert np.isclose(capped[h], council_tax[h], atol=0.01, rtol=0)

    # 8. SI 2012/2885 Sch 1 para 7(3)-(5) and Newham para 29(3)-(5).
    # A couple sharing only with each other gets one undivided bill.
    share = calc(sim, "council_tax_reduction_joint_liability_share")
    for h in range(n_households):
        claims = np.flatnonzero(claimant & (unit_household == h))
        tenants = liable & (person_household == h)
        mixed = newham[h] and np.any(pensioner[claims]) and np.any(~pensioner[claims])
        if not mixed or not np.any(tenants & default_excluded):
            assert share[claims].sum() <= 1 + 1e-6
            continue
        for unit in claims:
            counted = tenants & ~default_excluded if pensioner[unit] else tenants
            other_family = np.any(counted & (facts["benunit"] != unit))
            divisor = counted.sum() if other_family else 1
            assert np.isclose(share[unit], 1 / divisor)

    # 4. Non-dependants.
    non_dep = calc(sim, "council_tax_reduction_individual_non_dep_deduction_eligible")
    person_claimant = claimant[facts["benunit"]]
    person_sharer = sharer[facts["benunit"]]
    lodger = calc(sim, "pays_rent_to_householder")
    adult = age >= 18
    in_unit = calc(sim, "is_benefit_unit_non_dependant_for_council_tax_reduction")
    assert not np.any(non_dep & person_claimant & applicant_or_partner)
    assert not np.any(non_dep & person_sharer & ~in_unit)
    assert np.all(non_dep[adult & ~person_claimant & ~person_sharer & ~lodger])

    # 5. Differential with the person-level household head flag. Once anyone in
    # the simulation has the input, everyone else's defaults to false, so an
    # "unset" household is well formed only if every household is.
    all_unset = all(house["head_flags"] == "unset" for house in population)
    well_formed = np.array(
        [
            population[h]["head_flags"] == "one"
            or (population[h]["head_flags"] == "unset" and all_unset)
            for h in person_household
        ]
    )
    person_level_head = calc(sim, "is_household_head")
    assert np.array_equal(
        person_head_family[well_formed],
        sim.map_result(
            sim.map_result(person_level_head, "person", "benunit") > 0,
            "benunit",
            "person",
        ).astype(bool)[well_formed],
    )


@PROPERTY_SETTINGS
@given(population)
def test_claimant_does_not_follow_age(population):
    for house in population:
        house["head_flags"] = "one"
    situation, facts = build(population)

    def older_than_head(house, adult_index, age, flagged):
        return age if flagged else 101 + adult_index

    raised, _ = build(population, age_override=older_than_head)
    # 6. Not age.
    drawn = Simulation(situation=situation)
    before = calc(drawn, "council_tax_reduction_claimant_benunit")
    # Crossing Pension Credit age can change a student's eligibility or
    # switch a Newham family to the pensioner scheme.
    for variable in (
        "is_claimant_or_partner",
        "has_attained_state_pension_credit_qualifying_age",
    ):
        for person, value in zip(raised["people"].values(), calc(drawn, variable)):
            person[variable] = {YEAR: bool(value)}
    pensioner = calc(drawn, "council_tax_reduction_pensioner")
    for unit, value in zip(raised["benunits"].values(), pensioner):
        unit["council_tax_reduction_pensioner"] = {YEAR: bool(value)}
    after = calc(Simulation(situation=raised), "council_tax_reduction_claimant_benunit")
    assert np.array_equal(before, after)


@PROPERTY_SETTINGS
@given(population)
def test_no_op_where_head_is_eldest(population):
    for house in population:
        house["head_flags"] = "one"
        for fam in house["families"]:
            fam["sharer"] = False

    def head_eldest(house, adult_index, age, flagged):
        return 110 if flagged else min(age, 100)

    situation, facts = build(population, age_override=head_eldest)
    sim = Simulation(situation=situation)
    claimant = calc(sim, "council_tax_reduction_claimant_benunit")
    # 7. The previous rule: the family of the household's eldest adult.
    age = calc(sim, "age")
    benunit_max_age = sim.map_result(
        sim.map_result(age, "person", "benunit", how="max"), "benunit", "person"
    )
    household_max_age = sim.map_result(
        sim.map_result(age, "person", "household", how="max"), "household", "person"
    )
    previous = sim.map_result(
        (benunit_max_age == household_max_age).astype(float), "person", "benunit"
    )
    assert np.array_equal(claimant, previous > 0)
