"""Throwaway: drawn families against a rule written from regulation 3."""
import random
import warnings
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.model_api import Reform


def dob(index):  # grid month index -> the 6th
    return (index // 12) * 10000 + (index % 12 + 1) * 100 + 6


OLD_SOURCE = '''from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.utils.supplied_inputs import latest_supplied_input_period
from policyengine_uk.variables.gov.dhsc.healthy_start._qualifying_benefits import (
    mother_on_older_benefits,
    mother_on_pension_credit,
    mother_on_universal_credit,
)
from policyengine_uk.variables.gov.dhsc.healthy_start.healthy_start_mother_location import (
    HealthyStartMotherLocation,
)
from policyengine_uk.variables.household.demographic.country import Country


class healthy_start_vouchers(Variable):
    label = "Healthy Start"
    documentation = (
        "Annual Healthy Start credit for milk, formula, fruit, vegetables and "
        "pulses in England, Wales and Northern Ireland. A supplied amount, "
        "such as the survey's reported vouchers, is used as it is, and a year "
        "with no amount keeps the latest earlier one. As for any input, an "
        "amount supplied for one person means none for people left out. "
        "Without a supplied amount the model pays the weekly rates for "
        "children under four, doubled in the first year, and for the "
        "pregnancy weeks entered, prorated by the child's birth date. It "
        "treats annual circumstances, including a pregnant person's age, as "
        "representative throughout the year. In law the doubling is a second "
        "weekly amount for the child's mother, who must be 16 or over and "
        "covered by a qualifying benefit herself. healthy_start_mother_location "
        "says whether she is in the child's benefit unit, and what the model "
        "presumes if nobody says. The model takes her to be a parent "
        "(is_parent) who is not the claimant or partner, if there is one, and "
        "otherwise the claimant or partner. The amounts for a child and the "
        "child's mother are both held on the child. "
        "Scotland has Best Start Foods instead. The discretionary extension "
        "for families without access to public funds is not modelled, as the "
        "model does not hold immigration status."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/contents",
        "https://www.legislation.gov.uk/nisr/2006/478/contents",
    )

    def formula(person, period, parameters):
        # Datasets give the reported amount for each year they cover, and
        # later years keep the latest one.
        latest = latest_supplied_input_period(person, "healthy_start_vouchers", period)
        if latest is not None:
            return person("healthy_start_vouchers", latest)
        p = parameters(period).gov.dhsc.healthy_start
        if p.basic_rate == 0:
            return 0
        country = person.household("country", period)
        in_scheme_area = (
            (country == Country.ENGLAND)
            | (country == Country.WALES)
            | (country == Country.NORTHERN_IRELAND)
        )
        age = person("age", period)
        birth = birth_instant(person, period)
        due_date = person("healthy_start_estimated_delivery_date", period)
        due = yyyymmdd_to_grid_months(where(due_date > 0, due_date, 19700106))
        start = grid_month(period.start.year, 4)
        end = start + MONTHS_IN_YEAR
        # The child's own amount, regulation 3(3)(e) and (f).
        child_qualifies = person("healthy_start_eligible_for_children", period)
        last_child_month = birth + p.child_age_limit * MONTHS_IN_YEAR
        first_eligible_month = max_(birth, start)
        child_months = max_(min_(last_child_month, end) - first_eligible_month, 0)

        # The mother's own amount, regulation 3(3)(d), (da) and (db). She must
        # be 16 or over, and a benefit must cover her. A dependant or another
        # adult flagged as a parent is the mother if there is one. Otherwise
        # she is the flagged claimant or partner, or either if neither is
        # flagged. Where several people fit, the youngest stands for her.
        parent = person("is_parent", period)
        claimant_or_partner = person("is_claimant_or_partner", period)
        other_parent = parent & ~claimant_or_partner
        possible_mother = where(
            person.benunit.any(other_parent),
            other_parent,
            where(person.benunit.any(parent), parent, claimant_or_partner),
        )
        on_older_benefits = mother_on_older_benefits(person, period, p)
        covered = (
            on_older_benefits
            | mother_on_universal_credit(person, period, p)
            | mother_on_pension_credit(person, period)
        )
        mother = possible_mother & covered
        mother_reaches_age_limit = person.benunit.max(
            where(mother, birth + p.mother_age_limit * MONTHS_IN_YEAR, -np.inf)
        )
        location = person("healthy_start_mother_location", period)
        mother_in_benefit_unit = (
            location == HealthyStartMotherLocation.IN_BENEFIT_UNIT
        ) | ((location == HealthyStartMotherLocation.UNKNOWN) & child_qualifies)
        # Paragraph (3)(d)(ii): on the older benefits her amount runs to the
        # first anniversary of the due date if that is later. Paragraphs (da)
        # and (db), for Universal Credit and Pension Credit, stop at the first
        # birthday.
        runs_from_due_date = (due_date > 0) & person.benunit.any(
            mother & on_older_benefits
        )
        last_mother_month = min_(
            where(runs_from_due_date, max_(birth, due), birth)
            + p.higher_rate_age_limit * MONTHS_IN_YEAR,
            last_child_month,
        )
        mother_months = max_(
            min_(last_mother_month, end)
            - max_(first_eligible_month, mother_reaches_age_limit),
            0,
        )
        # Paragraph (5) gives her amount to the child if she does not have
        # parental responsibility, so the total is the same either way.
        mother_qualifies = mother_in_benefit_unit & person.benunit.any(mother)
        # A reform can set the multiplier below 1, which lowers the child's
        # amount but takes nothing from a family with no child's amount.
        paid_months = max_(
            child_months * child_qualifies
            + mother_months * mother_qualifies * (p.higher_rate_multiplier - 1),
            0,
        )
        child_weeks = paid_months * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        pregnancy_weeks = clip(
            person("healthy_start_pregnancy_paid_weeks", period), 0, WEEKS_IN_YEAR
        )
        # Regulation 3(3)(b): under 18, pregnancy needs no qualifying benefit.
        eligible_in_pregnancy = (age < p.pregnancy_benefit_exception_age_limit) | (
            person("healthy_start_eligible_for_pregnancy", period)
        )
        weeks = child_weeks + pregnancy_weeks * eligible_in_pregnancy
        return (
            in_scheme_area
            * person.benunit("would_claim_healthy_start", period)
            * p.basic_rate
            * weeks
        )
'''
space = {}


class Note(UserWarning):
    pass


exec(OLD_SOURCE, space)


class before_repair(Reform):
    def apply(self):
        self.update_variable(space["healthy_start_vouchers"])



def members_of(people, babies):
    return [x[0] for x in people] + [x[0] for x in babies]


@pytest.mark.parametrize("year,rate", [(2024, 4.25), (2025, 4.25), (2026, 4.65)])
@pytest.mark.parametrize("limit_years", [4, 1])
@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_rule(year, rate, seed, limit_years):
    rnd = random.Random(seed * year)
    start = 12 * year + 3
    s = {"people": {}, "benunits": {}, "households": {}}
    rows = {}

    def person(name, born, **kw):
        age = (start + 6 - born) // 12
        d = dict(
            age=age, date_of_birth=dob(born), is_parent=False,
            is_claimant_or_partner=False, uc_is_ineligible_partner=False,
            current_education="NOT_IN_EDUCATION",
            is_looked_after_by_local_authority=False,
            healthy_start_mother_location="UNKNOWN",
            healthy_start_estimated_delivery_date=0,
            healthy_start_pregnancy_paid_weeks=0, employment_income=0,
        )
        d.update(kw)
        s["people"][name] = {k: {year: v} for k, v in d.items()}

    for i in range(700):
        benefit = rnd.choice(["UC", "UC", "IS", "ISW", "PC", "PC0", "ESA", "NONE"])
        nation = rnd.choice(["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"])
        people = []  # name, birth, flagged, cop, covered, older route
        flag = rnd.random() < 0.5
        young = rnd.random() < 0.15 and benefit != "PC"
        born = start - 16 * 12 + rnd.randint(-8, 6) if young else start - 12 * rnd.randint(20, 44)
        on = benefit in ("UC", "IS", "PC")
        weeks = rnd.choice([0, 0, 10])
        person(f"a{i}", born, is_claimant_or_partner=True, is_parent=flag,
               healthy_start_pregnancy_paid_weeks=weeks)
        fam_older = benefit == "IS"
        people.append((f"a{i}", born, flag, True, on, fam_older))
        if rnd.random() < 0.4:
            b = start - 12 * rnd.randint(20, 44)
            f2, inel = rnd.random() < 0.5, rnd.random() < 0.4
            person(f"p{i}", b, is_claimant_or_partner=True, is_parent=f2,
                   uc_is_ineligible_partner=inel)
            people.append((f"p{i}", b, f2, True, on and not (benefit == "UC" and inel), fam_older))
        for k in range(0 if young else rnd.choice([0, 0, 1, 2, 2, 3])):
            grown = rnd.random() < 0.4
            own = rnd.random() < 0.4
            own_counts = own and year < 2026  # Income Support has ended by 2026
            if own:
                grown = True
            b = start - (rnd.choice([18, 19, 22]) * 12 if grown else rnd.randint(14 * 12 + 6, 18 * 12))
            f3 = rnd.random() < 0.8
            person(f"d{i}_{k}", b, is_parent=f3, income_support_reported=5000 if own else 0,
                   current_education="NOT_IN_EDUCATION" if grown else "UPPER_SECONDARY")
            people.append((f"d{i}_{k}", b, f3, False, own_counts or (on and not grown), own_counts or (fam_older and not grown)))
        babies = []
        for j in range(rnd.randint(1, 3)):
            b = start + rnd.randint(-50, 11)
            la = rnd.random() < 0.4
            loc = rnd.choice(["UNKNOWN", "IN_BENEFIT_UNIT", "ELSEWHERE"])
            due = b + rnd.choice([0, 0, 1, 3])
            has_due = rnd.random() < 0.5
            person(f"b{i}_{j}", b, is_looked_after_by_local_authority=la,
                   healthy_start_mother_location=loc,
                   healthy_start_estimated_delivery_date=dob(due) if has_due else 0)
            babies.append((f"b{i}_{j}", b, la, loc, due if has_due else b))
        s["benunits"][f"u{i}"] = {
            "members": rnd.sample(members_of(people, babies), len(people) + len(babies)),
            **{k: {year: v} for k, v in dict(
                universal_credit=1000 if benefit == "UC" else 0,
                uc_earned_income_before_work_allowance=0,
                income_support=1000 if benefit.startswith("IS") else 0,
                working_tax_credit=500 if benefit == "ISW" else 0,
                child_tax_credit=0,
                claimant_or_partner_jsa_income=0,
                claimant_or_partner_esa_income=1000 if benefit == "ESA" else 0,
                pension_credit=1000 if benefit.startswith("PC") else 0,
                child_minimum_guarantee_addition=1000 if benefit == "PC" else 0,
                would_claim_healthy_start=True,
            ).items()},
        }
        s["households"][f"h{i}"] = {
            "members": s["benunits"][f"u{i}"]["members"], "region": {year: nation}
        }
        others = [x for x in people if x[2] and not x[3]]
        flagged = [x for x in people if x[2]]
        candidates = others or flagged or [x for x in people if x[3]]
        candidates = [x for x in candidates if x[4]]
        hers = max((x[1] for x in candidates), default=None)
        older = any(x[5] for x in candidates if x[1] == hers)
        mixed = any(x[5] for x in candidates) and not older
        for x in people:
            under18 = max((start + 6 - x[1]) // 12, 0) < 18
            w = weeks if x[0][0] == "a" else 0
            ok = benefit != "NONE" or under18
            rows[x[0]] = (w * rate * ok * (nation != "SCOTLAND"), (x, benefit, nation), False)
        for name, b, la, loc, due in babies:
            covered = on and not la
            months = 0
            for m in range(start, start + 12):
                if b > m:
                    continue
                months += covered and m < b + 12 * limit_years
                here = loc == "IN_BENEFIT_UNIT" or (loc == "UNKNOWN" and covered)
                limit = (max(b, due) if older else b) + 12
                if here and m < limit and candidates:
                    months += m >= hers + 192
            rows[name] = (months * 52 / 12 * rate * (nation != "SCOTLAND"), (name, b - start, la, loc, due - b, benefit, nation, people), mixed)
    reform = {"gov.dhsc.healthy_start.child_age_limit": {str(year): 1}} if limit_years == 1 else None
    sim = Simulation(situation=s, reform=reform)
    got = np.asarray(sim.calculate("healthy_start_vouchers", year))
    before = np.asarray(Simulation(situation=s, reform=before_repair).calculate("healthy_start_vouchers", year)) if limit_years == 4 else got
    expected, info, mixes = zip(*(rows[name] for name in s["people"]))
    bad = [(round(float(g), 2), round(e, 2), x) for g, e, x in zip(got, expected, info) if abs(g - e) > 0.02]
    moved = got != before
    unexplained = [(float(g), float(o), x) for g, o, x, k in zip(got, before, info, mixes) if g != o and not k]
    text = f"year {year} limit {limit_years} seed {seed} people {len(got)} paid {int((got > 0).sum())} bad {len(bad)} moved {int(moved.sum())} lower {int((got < before).sum())} mixed {sum(mixes)} moved-not-mixed {len(unexplained)}"
    warnings.warn("ZZ " + text, Note)
    print("E  ZZ " + text)
    assert not bad, bad[:2]
    if limit_years == 4:
        assert not unexplained, unexplained[:6]
        assert not (got > before).any()
        assert moved.sum() > 0 or year == 2026
