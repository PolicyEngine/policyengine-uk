"""Property tests: the benefit cap and Council Tax Reduction for families with a
member over State Pension age.

The law:

- The Universal Credit benefit cap turns on earnings and benefit receipt, not
  age (UC Regs 2013 regs 79, 82 and 83). A mixed-age couple can claim
  Universal Credit jointly (reg 3(2)(a)), and the cap applies to that award.
  The one age-based exception, SI 2014/1230 reg 60C, covers only claims where
  every claimant has reached the qualifying age for State Pension Credit.
- The Housing Benefit cap (HB Regs 2006 Part 8A) reaches only Housing Benefit
  under the working-age regulations. By reg 5 those cover a claimant or
  partner over the qualifying age for State Pension Credit only while either
  of them is on Universal Credit, Income Support, income-based JSA or
  income-related ESA.
- For Council Tax Reduction a "pensioner" has reached the qualifying age and
  neither they nor any partner is on those legacy benefits or has an award of
  Universal Credit (England SI 2012/2885 reg 3(1); Wales SI 2013/3029 reg
  3(1); Scotland SSI 2021/249 reg 3 and SSI 2012/319 reg 12).

The drawn families use the ordinary Universal Credit age condition (UC Regs
2013 reg 3(2)(a)). They supply is_claimant_or_partner to identify the drawn
adults as claimants or partners. Without the explicit roles, the age presumption
can treat a much younger partner as the claimant's child.
benefit_unit_structure.yaml covers the presumption for a pensioner's 18-year-old
dependant, with and without is_parent. The ordinary Universal Credit cap and
Council Tax Reduction checks use an award before the cap with a claimant or
partner under State Pension age. The Housing Benefit regime check uses a pre-cap
award at any claimant age. The families supply legacy income-related benefit
as an input.

Invariants, for every drawn population of families:

P1  Both new tests hold exactly when a claimant or partner is over State
    Pension age and the family is neither on Universal Credit nor on a legacy
    income-related benefit.
P2  Every Universal Credit award is capped unless a non-age exception applies:
    such a family has a finite Universal Credit benefit cap.
P3  Differential against the formulas before this change. A family with no
    member over State Pension age, or one over it with neither Universal
    Credit nor a legacy income-related benefit, gets exactly the same Housing
    Benefit cap, Universal Credit, Housing Benefit, Council Tax Reduction and
    household net income. A family with no member over State Pension age also
    gets the same Universal Credit cap; one with such a member and no
    Universal Credit award has no award for that cap to reduce.
P4  The change only removes exemptions: for each scheme, exempt now implies
    exempt before and the cap is never higher, and Universal Credit and
    Housing Benefit never rise. A CTR pensioner now was a CTR pensioner
    before.
P5  The Welsh and Scottish CTR schemes do not depend on pensioner status,
    but they count Universal Credit as income. So with the CTR pensioner test
    held as it is now (it also sets the pension-age applicable amount and
    earnings disregard), the cap change moves their CTR only through Universal
    Credit: unchanged where Universal Credit is unchanged, and never lower
    where the cap has lowered Universal Credit.
P6  Metamorphic: with a Universal Credit award, adding a member over State
    Pension age to a couple's ages (making it mixed-age) never exempts it from
    the cap.
"""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import *

PERIOD = 2026
PROPERTY_SETTINGS = settings(
    max_examples=15,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
PENSION_AGE = st.integers(67, 95)
WORKING_AGE = st.integers(25, 60)
# Qualifying young people are 18: at 19 the UC definition also needs the
# course to have started before 19, which is a separate input.
YOUNG_PERSON = st.just(18)
SHAPES = {
    "single_pension": [("adult", PENSION_AGE)],
    "couple_pension": [("adult", PENSION_AGE), ("adult", PENSION_AGE)],
    "mixed_age": [("adult", PENSION_AGE), ("adult", WORKING_AGE)],
    "single_working": [("adult", WORKING_AGE)],
    "couple_working": [("adult", WORKING_AGE), ("adult", WORKING_AGE)],
    "pension_with_young_person": [("adult", PENSION_AGE), ("young", YOUNG_PERSON)],
}
# Weighted towards the families this change is about.
SHAPE_DRAWS = sorted(SHAPES) + ["mixed_age", "mixed_age", "pension_with_young_person"]
PLACES = [
    ("ENGLAND", "MAIDSTONE", "SOUTH_EAST"),
    ("ENGLAND", "NEWHAM", "LONDON"),
    ("ENGLAND", "WESTMINSTER", "LONDON"),
    ("ENGLAND", "OXFORD", "SOUTH_EAST"),
    ("WALES", "CARDIFF", "WALES"),
    ("SCOTLAND", "GLASGOW_CITY", "SCOTLAND"),
]
TENURES = ["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"]


# The formulas as they were before this change, kept as the reference for
# the differential invariants. Before it, any member over State Pension age
# lifted the cap. Each scheme's cap exceptions now have their own variable,
# so the reference adds that age test to each scheme's non-age exceptions.
def has_pensioner(benunit, period):
    return benunit.any(benunit.members("is_SP_age", period))


class is_uc_benefit_cap_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit benefit cap exemption before this change"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        return (
            has_pensioner(benunit, period)
            | benunit("is_uc_benefit_cap_exempt_earnings", period)
            | benunit("is_uc_benefit_cap_exempt_specified_benefit", period)
        )


class is_housing_benefit_benefit_cap_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit benefit cap exemption before this change"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        return (
            has_pensioner(benunit, period)
            | benunit(
                "is_housing_benefit_benefit_cap_exempt_working_tax_credit", period
            )
            | benunit("is_housing_benefit_benefit_cap_exempt_specified_benefit", period)
        )


class council_tax_reduction_pensioner(Variable):
    value_type = bool
    entity = BenUnit
    label = "CTR pensioner test before this change"
    definition_period = YEAR

    # The age test alone, on each claim's own applicant and partner.
    def formula(benunit, period, parameters):
        person = benunit.members
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        return benunit.any(applicant_or_partner & person("is_SP_age", period))


class before_this_change(Reform):
    def apply(self):
        self.update_variable(is_uc_benefit_cap_exempt)
        self.update_variable(is_housing_benefit_benefit_cap_exempt)
        self.update_variable(council_tax_reduction_pensioner)


# The cap exception alone as it was, with today's pensioner test for Council
# Tax Reduction. council_tax_reduction_pensioner also sets the CTR applicable
# amount and earnings disregard, so P5 holds it fixed to isolate the route
# through Universal Credit.
class before_the_cap_change(Reform):
    def apply(self):
        self.update_variable(is_uc_benefit_cap_exempt)
        self.update_variable(is_housing_benefit_benefit_cap_exempt)


@st.composite
def families(draw):
    shape = draw(st.sampled_from(SHAPE_DRAWS))
    country, local_authority, region = draw(st.sampled_from(PLACES))
    tenure = draw(st.sampled_from(TENURES))
    return dict(
        shape=shape,
        members=[(role, draw(age)) for role, age in SHAPES[shape]],
        children=draw(st.integers(0, 4)),
        country=country,
        local_authority=local_authority,
        region=region,
        tenure=tenure,
        rent=0 if tenure == "OWNED_OUTRIGHT" else draw(st.integers(0, 30_000)),
        earnings=draw(st.sampled_from([0, 0, 5_000, 25_000])),
        state_pension=draw(st.sampled_from([0, 9_000, 12_000])),
        would_claim_uc=draw(st.sampled_from([True, True, False])),
        hb_reported=draw(st.sampled_from([0, 0, 5_000])),
        ctb_reported=draw(st.sampled_from([0, 0, 700])),
        legacy=draw(st.sampled_from([0, 0, 0, 3_000])),
        # Whether is_parent identifies the adult in a family with a young
        # person, as the FRS datasets do; household inputs may leave it out.
        parent_flag=draw(st.booleans()),
    )


def situation(units):
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        names = []
        has_young_person = any(role == "young" for role, _ in unit["members"])
        for j, (role, age) in enumerate(unit["members"]):
            name = f"p{i}_{j}"
            person = {
                "age": {PERIOD: age},
                "is_claimant_or_partner": {PERIOD: role == "adult"},
            }
            if role == "young":
                person["current_education"] = {PERIOD: "UPPER_SECONDARY"}
            elif age >= 67:
                person["state_pension_reported"] = {PERIOD: unit["state_pension"]}
            else:
                person["employment_income"] = {PERIOD: unit["earnings"]}
            if role == "adult" and has_young_person and unit["parent_flag"]:
                person["is_parent"] = {PERIOD: True}
            if j == 0:
                person["housing_benefit_reported"] = {PERIOD: unit["hb_reported"]}
                person["council_tax_benefit_reported"] = {PERIOD: unit["ctb_reported"]}
            people[name] = person
            names.append(name)
        for k in range(unit["children"]):
            name = f"p{i}_c{k}"
            people[name] = {
                "age": {PERIOD: 2 + 3 * k},
                "is_claimant_or_partner": {PERIOD: False},
            }
            names.append(name)
        benunit = {
            "members": names,
            "would_claim_uc": {PERIOD: unit["would_claim_uc"]},
            "claims_all_entitled_benefits": {
                PERIOD: unit["hb_reported"] == 0 and unit["ctb_reported"] == 0
            },
        }
        if unit["legacy"]:
            benunit["jsa_income"] = {PERIOD: unit["legacy"]}
        benunits[f"b{i}"] = benunit
        households[f"h{i}"] = {
            "members": names,
            "country": {PERIOD: unit["country"]},
            "local_authority": {PERIOD: unit["local_authority"]},
            "region": {PERIOD: unit["region"]},
            "tenure_type": {PERIOD: unit["tenure"]},
            "rent": {PERIOD: unit["rent"]},
            "council_tax": {PERIOD: 1_800},
            "savings": {PERIOD: 0},
        }
    return {"people": people, "benunits": benunits, "households": households}


BENUNIT = [
    "relation_type",
    "is_uc_entitled",
    "housing_benefit_pension_age_regulations_apply",
    "council_tax_reduction_pensioner",
    "is_uc_benefit_cap_exempt",
    "is_uc_benefit_cap_exempt_specified_benefit",
    "is_uc_benefit_cap_exempt_earnings",
    "uc_benefit_cap",
    "is_housing_benefit_benefit_cap_exempt",
    "housing_benefit_benefit_cap",
    "universal_credit",
    "housing_benefit",
    "council_tax_benefit",
    "afcs",
    "esa_contrib",
]
HOUSEHOLD = ["household_net_income"]
BEFORE = [
    "is_uc_benefit_cap_exempt",
    "uc_benefit_cap",
    "is_housing_benefit_benefit_cap_exempt",
    "housing_benefit_benefit_cap",
    "universal_credit",
    "housing_benefit",
    "council_tax_benefit",
    "council_tax_reduction_pensioner",
    "household_net_income",
]


def calculate(units, before=False):
    simulation = Simulation(situation=situation(units))
    if before:
        simulation.apply_reform(
            before_the_cap_change if before == "cap" else before_this_change
        )
        names = BEFORE
    else:
        names = BENUNIT + HOUSEHOLD
    values = {name: simulation.calculate(name, PERIOD) for name in names}
    return {
        name: np.asarray(
            value.decode_to_str() if hasattr(value, "decode_to_str") else value
        )
        for name, value in values.items()
    }


def has_pension_age_claimant(unit):
    return any(role == "adult" and age >= 67 for role, age in unit["members"])


def has_working_age_claimant(unit):
    return any(role == "adult" and age < 67 for role, age in unit["members"])


def close(a, b):
    return (a == b) or abs(a - b) < 0.01


@PROPERTY_SETTINGS
@given(st.lists(families(), min_size=10, max_size=30))
def test_benefit_cap_and_ctr_pension_age_invariants(units):
    now = calculate(units)
    before = calculate(units, before=True)
    cap_only = calculate(units, before="cap")
    for i, unit in enumerate(units):
        # The drawn couples stay couples, however far apart their ages.
        adults = sum(role == "adult" for role, _ in unit["members"])
        assert now["relation_type"][i] == ("COUPLE" if adults == 2 else "SINGLE")
        has_uc_award = bool(now["is_uc_entitled"][i])
        on_uc = has_uc_award and has_working_age_claimant(unit)
        legacy = unit["legacy"] > 0
        # P1
        pension_age = has_pension_age_claimant(unit)
        expected_housing_benefit_regime = pension_age and not (has_uc_award or legacy)
        expected_ctr_pensioner = pension_age and not (on_uc or legacy)
        assert (
            now["housing_benefit_pension_age_regulations_apply"][i]
            == expected_housing_benefit_regime
        ), unit
        assert now["council_tax_reduction_pensioner"][i] == expected_ctr_pensioner, unit
        # P2
        other_exception = (
            now["is_uc_benefit_cap_exempt_specified_benefit"][i]
            or now["is_uc_benefit_cap_exempt_earnings"][i]
            or now["afcs"][i] > 0
            or now["esa_contrib"][i] > 0
        )
        if on_uc and not other_exception:
            assert not now["is_uc_benefit_cap_exempt"][i], unit
            assert np.isfinite(now["uc_benefit_cap"][i]), unit
        # P3
        if not has_pension_age_claimant(unit) or not (on_uc or legacy):
            uc_cap = ["is_uc_benefit_cap_exempt", "uc_benefit_cap"]
            for name in BEFORE:
                if name in uc_cap and has_pension_age_claimant(unit):
                    # Before this change the age test lifted the Universal
                    # Credit cap too, but such a family has no award for it
                    # to reduce.
                    assert close(now["universal_credit"][i], 0), unit
                    continue
                assert close(now[name][i], before[name][i]), (name, unit)
        # P4
        for exempt, cap in [
            ("is_uc_benefit_cap_exempt", "uc_benefit_cap"),
            ("is_housing_benefit_benefit_cap_exempt", "housing_benefit_benefit_cap"),
        ]:
            if now[exempt][i]:
                assert before[exempt][i], (exempt, unit)
            assert now[cap][i] <= before[cap][i], (cap, unit)
        assert now["universal_credit"][i] <= before["universal_credit"][i] + 0.01
        assert now["housing_benefit"][i] <= before["housing_benefit"][i] + 0.01
        if now["council_tax_reduction_pensioner"][i]:
            assert before["council_tax_reduction_pensioner"][i], unit
        # P5
        if unit["country"] in ("WALES", "SCOTLAND"):
            ctr_now, ctr_before = (
                now["council_tax_benefit"][i],
                cap_only["council_tax_benefit"][i],
            )
            if close(now["universal_credit"][i], cap_only["universal_credit"][i]):
                assert close(ctr_now, ctr_before), unit
            else:
                assert ctr_now >= ctr_before - 0.01, unit


@PROPERTY_SETTINGS
@given(
    st.lists(
        st.fixed_dictionaries(
            dict(
                working_age=WORKING_AGE,
                pension_age=PENSION_AGE,
                children=st.integers(0, 4),
                uc=st.integers(1, 40_000),
                child_benefit=st.integers(0, 5_000),
                london=st.booleans(),
            )
        ),
        min_size=1,
        max_size=20,
    )
)
def test_a_pension_age_partner_never_exempts_a_uc_award(couples):
    # P6: the same couple on the same Universal Credit award, first with two
    # working-age members, then with the older member over State Pension age.
    def run(older_is_pension_age):
        people, benunits, households = {}, {}, {}
        for i, c in enumerate(couples):
            older = c["pension_age"] if older_is_pension_age else c["working_age"]
            names = [f"p{i}_a", f"p{i}_b"] + [
                f"p{i}_c{k}" for k in range(c["children"])
            ]
            # The two adults are the couple whatever their age gap, so the
            # roles are supplied rather than left to the age presumption.
            couple = {"is_claimant_or_partner": {PERIOD: True}}
            people[names[0]] = {"age": {PERIOD: older}, **couple}
            people[names[1]] = {"age": {PERIOD: c["working_age"]}, **couple}
            for k, name in enumerate(names[2:]):
                people[name] = {"age": {PERIOD: 2 + 3 * k}}
            benunits[f"b{i}"] = {
                "members": names,
                "universal_credit_pre_benefit_cap": {PERIOD: c["uc"]},
                "child_benefit": {PERIOD: c["child_benefit"]},
                "uc_deductions": {PERIOD: 0},
            }
            households[f"h{i}"] = {
                "members": names,
                "region": {PERIOD: "LONDON" if c["london"] else "NORTH_WEST"},
            }
        simulation = Simulation(
            situation={"people": people, "benunits": benunits, "households": households}
        )
        return {
            name: np.asarray(simulation.calculate(name, PERIOD))
            for name in ["is_uc_benefit_cap_exempt", "benefit_cap_reduction"]
        }

    working, mixed = run(False), run(True)
    for i, c in enumerate(couples):
        assert (
            mixed["is_uc_benefit_cap_exempt"][i]
            == working["is_uc_benefit_cap_exempt"][i]
        )
        assert close(
            mixed["benefit_cap_reduction"][i], working["benefit_cap_reduction"][i]
        ), c
