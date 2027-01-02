"""Results do not depend on the order people, families or households are entered.

Made-up households are entered twice: once in order, and once with the people,
families and households each shuffled. Every variable must give each person,
family and household the same result both times.

Two populations are compared. In one, everybody in a household has a different
age, so nearly every variable has to hold. In the other, partners and children
are often the same age, which is where a rule such as "the elder" runs out and
listing order can creep in. The heads are supplied there, because without them
the first listed of the eldest is the head on purpose.

A new variable is compared automatically, but only as far as these households
reach it: one that is zero for all of them cannot fail. If one fails here, make
its formula choose by a fact about the people. ``KNOWN_FAILURES`` lists the
faults found for issue #3339; delete a name once its fault is fixed. Then keep
``adult_index_cg``, ``is_cared_for_by_carer_benefit_recipient`` and
``is_higher_earner`` in the equal-age list, because twins can still tie.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

IDENTIFIERS = {
    "person_id",
    "benunit_id",
    "household_id",
    "person_benunit_id",
    "person_household_id",
}

# This holds a family's position in the order entered, so the number moves with the
# order. The family it names must not: test_uc_shared_non_dependant_claim_properties.py
# checks that, and every amount that follows from it is compared here.
POSITIONS = {"uc_non_dependant_claim"}

# These name one of several equals of the same age, so one of them has to come first. The
# amounts are those that follow the first of two twins.
ON_PURPOSE = {
    "adult_index",
    "cliff_evaluated",
    "child_benefit_child_index",
    "child_benefit_respective_amount",
    "child_index",
    # One of two equal spouses gives up part of the Personal Allowance, and the
    # tax on that spouse's pension follows. The couple's total is checked below.
    "council_tax_reduction_income_tax_on_other_counted_income",
    "ctc_child_limit_position",
    "is_CTC_child_element_included",
    "is_CTC_child_limit_exception",
    "is_eldest_child",
    "uc_child_index",
    "uc_child_limit_position",
    "uc_individual_child_element",
    "uc_is_child_limit_affected",
}

# Each recalculates the whole simulation, for 6 to 21 seconds a time, which
# would take this test past two minutes.
TOO_SLOW = {
    "cliff_gap",
    "is_on_cliff",
    "marginal_tax_rate",
    "marginal_tax_rate_wrt_employer_cost",
    "relative_income_change",
    "relative_wage_change",
}

# Faults that show whatever the people's ages (#3339, and #2617 for wealth).
KNOWN_FAILURES = {
    "adult_index_cg",
    "household_wealth_decile",
    "is_cared_for_by_carer_benefit_recipient",
    "is_higher_earner",
    "marginal_tax_rate_on_capital_gains",
    # They follow is_higher_earner.
    "CB_HITC",
    "council_tax_reduction_net_earnings",
    "housing_benefit_childcare_earnings_limit",
    "housing_benefit_net_earnings",
    "income_support_net_earnings",
    "income_tax",
    "income_tax_before_winter_fuel_payment_charge",
    "income_tax_charges",
    "legacy_means_test_deducted_income_tax",
    "legacy_means_test_uncounted_income_tax_without_earnings",
    "pension_credit_income_tax_without_earnings",
    "pension_credit_income_tax_without_employment_income",
    "tax",
    "tax_modelling",
}

# Faults that show only between people of the same age (#3339). Most follow
# from uc_is_responsible_carer and uc_carer_element_included_for_claimant.
KNOWN_FAILURES_AT_EQUAL_AGES = {
    "additional_minimum_guarantee",
    "benefit_cap_reduction",
    "benefit_cap_welfare_benefits",
    "benefits_premiums",
    "care_to_learn",
    "childcare_grant",
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_individual_non_dep_deduction",
    "council_tax_reduction_non_dep_deduction_exempt",
    "council_tax_reduction_premiums",
    "council_tax_reduction_relevant_universal_credit_payments",
    "council_tax_reduction_severe_disability_premium",
    "council_tax_reduction_tax_deduction",
    "council_tax_reduction_working_age_adult_premiums",
    "council_tax_reduction_working_age_applicable_amount",
    "council_tax_reduction_working_age_applicable_income",
    "council_tax_reduction_working_age_earned_income",
    "council_tax_reduction_working_age_person_earned_income",
    "council_tax_reduction_working_age_universal_credit_award",
    "deep_poverty_gap",
    "equiv_hbai_household_net_income",
    "equiv_hbai_household_net_income_ahc",
    "equiv_household_net_income",
    "extended_childcare_entitlement",
    "extended_childcare_entitlement_eligible",
    "extended_childcare_entitlement_limited_capability_or_specified_benefit",
    "extended_childcare_entitlement_per_child",
    "extended_childcare_entitlement_total_per_child",
    "extended_childcare_entitlement_work_condition",
    "gov_balance",
    "gov_spending",
    "has_uc_award_with_carer_element",
    "hbai_benefits",
    "hbai_household_net_income",
    "hbai_household_net_income_ahc",
    "hbai_household_net_income_before_reset_to_zero",
    "household_benefits",
    "household_gross_income",
    "household_income_decile",
    "household_income_decile_ahc",
    "household_net_income",
    "household_net_income_ahc",
    "housing_benefit_applicable_income",
    "housing_benefit_applicable_income_disregard",
    "housing_benefit_applied_standard_earnings_disregard",
    "housing_benefit_savings_credit_only_income",
    "housing_benefit_severe_disability_premium",
    "housing_benefit_special_earnings_disregard",
    "housing_benefit_special_earnings_disregard_eligible",
    "in_absolute_poverty_fye2011_ahc",
    "in_absolute_poverty_fye2011_bhc",
    "in_deep_poverty",
    "in_deep_poverty_ahc",
    "in_deep_poverty_bhc",
    "in_poverty",
    "in_poverty_ahc",
    "in_poverty_bhc",
    "in_relative_poverty_ahc",
    "in_relative_poverty_bhc",
    "income_decile",
    "income_support_applicable_amount",
    "income_support_applicable_income",
    "is_child_receiving_extended_childcare",
    "is_child_receiving_targeted_childcare",
    "meets_universal_credit_criteria_for_targeted_childcare_entitlement",
    "minimum_guarantee",
    "oxford_council_tax_reduction_universal_credit_income",
    "pawhp_eligible",
    "pension_age_winter_heating_payment",
    "pension_credit_employment_income_tax",
    "pension_credit_income",
    "poverty_gap",
    "poverty_gap_ahc",
    "poverty_gap_bhc",
    "pre_budget_change_household_benefits",
    "pre_budget_change_household_net_income",
    "pre_budget_change_ons_household_income_decile",
    "real_hbai_household_net_income",
    "real_hbai_household_net_income_ahc",
    "real_household_net_income",
    "real_household_net_income_ahc",
    "receives_uc_carer_element",
    "savings_credit_income",
    "severe_disability_minimum_guarantee_addition",
    "severe_disability_premium",
    "severe_disability_premium_before_non_dependant_test",
    "squared_poverty_gap_ahc",
    "squared_poverty_gap_bhc",
    "targeted_childcare_entitlement",
    "targeted_childcare_entitlement_eligible",
    "uc_benefit_cap_reduction",
    "uc_benefit_cap_reduction_after_floor",
    "uc_benefit_cap_welfare_benefits",
    "uc_carer_element_included_for_claimant",
    "uc_earned_income",
    "uc_earned_income_before_work_allowance",
    "uc_expected_hours",
    "uc_income_reduction",
    "uc_individual_earned_income",
    "uc_is_responsible_carer",
    "uc_mif_applies",
    "uc_minimum_income_floor",
    "uc_minimum_income_floor_gross",
    "uc_minimum_income_floor_income_tax",
    "uc_minimum_income_floor_national_insurance",
    "uc_work_related_group_apart_from_earnings",
    "universal_credit",
    "universal_credit_pre_benefit_cap",
    "wales_childcare_offer_parent_condition",
    "winter_fuel_payment",
    "winter_fuel_payment_eligible",
    "working_age_benefits_premiums",
}

ENTITIES = ("person", "benunit", "household")
REGIONS = (
    "LONDON",
    "NORTH_WEST",
    "SOUTH_EAST",
    "WALES",
    "SCOTLAND",
    "NORTHERN_IRELAND",
)


def households(seed, count, equal_ages):
    """People, families and households by name, as plain values."""
    rng = np.random.default_rng(seed)
    people, families, homes = {}, {}, {}

    def maybe(record, chance, name, *values):
        if rng.random() < chance:
            record[name] = values[rng.integers(len(values))]

    def adult(age, pensioner):
        person = {"age": age, "is_claimant_or_partner": True}
        maybe(person, 0.6, "employment_income_before_lsr", 3e3, 9e3, 3e4, 7e4)
        if "employment_income_before_lsr" in person:
            maybe(person, 0.8, "hours_worked", 400.0, 1_900.0)
        maybe(person, 0.3, "self_employment_income", -3e3, 2e3, 9e3, 3e4)
        maybe(person, 0.2, "savings_interest_income", 300.0, 7e3)
        maybe(person, 0.2, "dividend_income", 5e3, 7e4)
        maybe(person, 0.2, "property_income", -500.0, 2e4)
        maybe(person, 0.2, "capital_gains_before_response", 5e3, 4e4)
        maybe(person, 0.2, "personal_pension_contributions", 3e3)
        maybe(person, 0.3, "pip_dl_category", "STANDARD", "ENHANCED")
        maybe(person, 0.1, "is_blind", True)
        maybe(person, 0.3, "care_hours", 35.0)
        maybe(person, 0.1, "receives_limited_capability_for_work_credits", True)
        for award in (
            "carers_allowance",
            "child_tax_credit",
            "council_tax_benefit",
            "esa_income",
            "housing_benefit",
            "income_support",
            "jsa_income",
            "pension_credit",
            "universal_credit",
            "working_tax_credit",
        ):
            maybe(person, 0.15, f"{award}_reported", 500.0, 3e3)
        maybe(person, 0.15, "property_rental_income", 900.0, 1.5e3, 2e4)
        maybe(person, 0.1, "is_disabled_for_benefits", True)
        if pensioner:
            maybe(person, 0.3, "aa_category", "LOWER", "HIGHER")
            maybe(person, 0.8, "state_pension_reported", 4e3, 12e3)
            maybe(person, 0.5, "private_pension_income", 1e3, 3e4)
        return person

    def student(person):
        young = person["age"] < 20
        person["current_education"] = "UPPER_SECONDARY" if young else "TERTIARY"
        person["childcare_grant_full_time_student"] = not young

    def child(age):
        person = {"age": age, "is_claimant_or_partner": False}
        maybe(person, 0.2, "dla_sc_category", "HIGHER")
        maybe(person, 0.4, "childcare_expenses", 3e3)
        if age >= 16:
            person["current_education"] = "UPPER_SECONDARY"
        return person

    for h in range(count):
        home, members, used = f"home {h}", [], set()

        def new_age(low, high, like=None):
            if equal_ages and like is not None and rng.random() < 0.6:
                return like
            free = [a for a in range(low, high) if a not in used]
            age = int(rng.choice(free or [a for a in range(19) if a not in used]))
            used.add(age)
            return age

        # Two in five households have a second family, a lodger or both.
        for f in range(rng.choice([1, 2, 3], p=[0.6, 0.3, 0.1])):
            pensioner = rng.random() < 0.2
            young = f == 0 and not pensioner and rng.random() < 0.15
            low, high = (66, 90) if pensioner else (17, 20) if young else (20, 65)
            ages = [new_age(low, high)]
            if rng.random() < 0.65:
                ages.append(new_age(low, high, like=ages[0]))
            family = [adult(age, pensioner) for age in ages]
            if len(family) == 2 and rng.random() < 0.25:
                family[1] = {**family[0], "age": ages[1]}
            if young or (not pensioner and rng.random() < 0.15):
                for person in family:
                    student(person)
            if not pensioner and rng.random() < 0.6:
                oldest = 3 if young else 19
                child_ages = [new_age(0, oldest)]
                for _ in range(rng.integers(0, 2 if young else 4)):
                    child_ages.append(new_age(0, oldest, like=child_ages[-1]))
                for person in family:
                    person["is_parent"] = True
                family += [child(age) for age in child_ages]
            # An adult son or daughter is neither claimant nor partner.
            if low > 40 or (ages[0] > 45 and rng.random() < 0.3):
                grown_up = adult(new_age(20, 28), False)
                family.append({**grown_up, "is_claimant_or_partner": False})
            if f > 0:
                maybe(family[0], 0.4, "rent_paid_as_lodger", 2e3, 5e3)
            names = [f"{home} family {f} person {p}" for p in range(len(family))]
            people.update(zip(names, family))
            families[f"{home} family {f}"] = {"members": names}
            unit = families[f"{home} family {f}"]
            maybe(unit, 0.3, "partners_care_for_same_severely_disabled_person", True)
            maybe(unit, 0.4, "would_claim_uc", False)
            members += names
        homes[home] = {
            "members": members,
            "region": REGIONS[h % len(REGIONS)],
            "tenure_type": str(
                rng.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
            ),
            "rent": float(rng.choice([0, 6e3, 12e3])),
            "council_tax": float(rng.choice([900, 2_500])),
            "savings": float(rng.choice([0, 7e3, 2e4])),
        }
    if equal_ages:
        for groups, flag in (
            (families, "is_benunit_head"),
            (homes, "is_household_head"),
        ):
            for group in groups.values():
                head = max(group["members"], key=lambda name: people[name]["age"])
                for name in group["members"]:
                    people[name][flag] = name == head
    return dict(zip(ENTITIES, (people, families, homes)))


def simulate(tables, year):
    situation = {
        plural: {
            name: {
                key: value if key == "members" else {year: value}
                for key, value in record.items()
            }
            for name, record in table.items()
        }
        for plural, table in zip(("people", "benunits", "households"), tables.values())
    }
    return Simulation(situation=situation)


def changed_by_order(seed, count, year, equal_ages, skip):
    """Each variable that gives someone another result once everyone is
    shuffled, with the first of them and both results."""
    tables = households(seed, count, equal_ages)
    rng = np.random.default_rng(seed + 1)
    shuffled, places = {}, {}
    for entity, table in tables.items():
        order = rng.permutation(len(table))
        names = list(table)
        shuffled[entity] = {names[i]: table[names[i]] for i in order}
        places[entity] = np.argsort(order)
    listed, relisted = simulate(tables, year), simulate(shuffled, year)
    changed = {}
    for name, variable in system.variables.items():
        if name in IDENTIFIERS | POSITIONS | TOO_SLOW | skip:
            continue
        entity = variable.entity.key
        period = f"{year}-06" if variable.definition_period == "month" else str(year)
        before = np.asarray(listed.calculate(name, period))
        after = np.asarray(relisted.calculate(name, period))[places[entity]]
        if before.dtype.kind == "f":
            # Sums in another order differ in the last bits of 32-bit floats.
            same = np.isclose(before, after, rtol=2e-5, atol=0.02, equal_nan=True)
        else:
            same = before == after
        if not same.all():
            row = int(np.argmin(same))
            who = list(tables[entity])[row]
            changed[name] = f"{who}: {before[row]} or {after[row]}"
    return changed


def test_order_changes_nothing_where_ages_differ():
    changed = changed_by_order(1, 150, 2026, False, skip=KNOWN_FAILURES)
    assert changed == {}


@pytest.mark.parametrize("year", [2018, 2026])
def test_order_changes_nothing_where_ages_are_equal(year):
    skip = ON_PURPOSE | KNOWN_FAILURES | KNOWN_FAILURES_AT_EQUAL_AGES
    changed = changed_by_order(year, 150, year, True, skip=skip)
    assert changed == {}


def test_every_exception_is_a_variable():
    named = ON_PURPOSE | TOO_SLOW | KNOWN_FAILURES | KNOWN_FAILURES_AT_EQUAL_AGES
    assert named | POSITIONS <= set(system.variables)


def test_equal_spouses_pay_the_same_tax_together_in_either_order():
    """Each spouse has £70,000 of pay, a £12,000 pension and £5,000 of dividends.
    Both pay tax at the higher rate, so neither can take a transferred allowance
    (ITA 2007 s 55B) and both keep £12,570. It covers the pension, so no tax
    falls on it. Without the pay one of them could elect, and the sum for the
    pension must not assume that, whichever spouse is listed first."""
    spouse = {
        "age": 73,
        "is_claimant_or_partner": True,
        "employment_income_before_lsr": 70_000.0,
        "dividend_income": 5_000.0,
        "state_pension_reported": 12_000.0,
    }
    for order in (("first", "second"), ("second", "first")):
        members = list(order)
        tables = {
            "person": {name: dict(spouse) for name in members},
            "benunit": {"couple": {"members": members, "is_married": True}},
            "household": {
                "home": {
                    "members": members,
                    "region": "SOUTH_EAST",
                    "council_tax": 2_500.0,
                }
            },
        }
        sim = simulate(tables, 2026)
        tax = sim.calculate(
            "council_tax_reduction_income_tax_on_other_counted_income", 2026
        )
        assert float(tax.sum()) == pytest.approx(0, abs=0.01)
