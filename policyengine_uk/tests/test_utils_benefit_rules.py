from types import SimpleNamespace as Node

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils.dates import grid_month, yyyymmdd_to_grid_months
from policyengine_uk.utils.pip import pip_category
from policyengine_uk.utils.state_pension_age import (
    age_attaining_pensionable_age,
    months_since_attaining,
)
from policyengine_uk.utils.tenure import is_renting_tenure
from policyengine_uk.utils.uc_work_related_requirements import (
    claimants,
    other_member_of_single_claim,
)
from policyengine_uk.utils.winter_heating import (
    couple_receipt,
    is_excluded_relevant_benefit_partner,
    is_on_relevant_benefit,
    paid_relevant_benefit,
    reports_paid_relevant_benefit,
    winter_heating_payment_amount,
)
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory

YEAR = period(2025)
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


class _Group:
    def __init__(self, groups, inputs=None):
        self.groups = np.asarray(groups)
        self.inputs = inputs or {}

    def __call__(self, name, year):
        return np.asarray(self.inputs[name])[self.groups]

    def sum(self, values):
        return np.bincount(self.groups, weights=values)[self.groups]

    def any(self, values):
        return self.sum(values) > 0


class _Person:
    def __init__(self, inputs, benunits, households=None, benunit_inputs=None):
        self.inputs = {name: np.asarray(value) for name, value in inputs.items()}
        self.entity = Node(key="person", is_person=True)
        self.entity.get_variable = lambda name: Node(entity=self.entity)
        self.benunit = _Group(benunits, benunit_inputs)
        self.household = _Group(benunits if households is None else households)

    def __call__(self, name, year, options=None):
        return self.inputs[name]

    def get_rank(self, group, priority, condition):
        ranks = np.full(len(priority), -1)
        for unit in np.unique(group.groups):
            candidates = np.flatnonzero((group.groups == unit) & condition)
            order = candidates[np.argsort(priority[candidates], kind="stable")]
            ranks[order] = np.arange(len(order))
        return ranks


@pytest.mark.parametrize("component", ["dl", "m"])
def test_pip_uses_the_latest_assessment_per_person_and_keeps_tied_categories(component):
    def evidence(category=None, old=None, new=None, future=None):
        data = {}
        if category is not None:
            data[f"pip_{component}_category"] = {2023: category}
        data[f"pip_{component}_points"] = {
            year: score
            for year, score in [(2023, old), (2024, new), (2026, future)]
            if score is not None
        }
        return data

    sim = Simulation(
        situation={
            "people": {
                "tie": evidence("ENHANCED", old=0),
                "unassessed": evidence("STANDARD", old=12, new=-1),
                "zero": evidence("ENHANCED", new=0),
                "below": evidence(new=7, future=12),
                "standard": evidence(new=8),
                "enhanced": evidence(new=12),
                "above": evidence(new=13),
            }
        }
    )
    result = pip_category(sim.person, YEAR, Node(standard=8, enhanced=12), component)
    np.testing.assert_array_equal(
        result,
        [
            PIPCategory[name].index
            for name in [
                "ENHANCED",
                "STANDARD",
                "NONE",
                "NONE",
                "STANDARD",
                "ENHANCED",
                "ENHANCED",
            ]
        ],
    )


def test_pip_defaults_to_none_without_an_assessment_or_category():
    sim = Simulation(situation={"people": {"p": {}}})
    result = pip_category(sim.person, YEAR, Node(standard=8, enhanced=12), "dl")
    np.testing.assert_array_equal(result, [PIPCategory.NONE.index])


def test_pensionable_age_chooses_the_later_day_or_age_and_applies_the_male_rule():
    dates = np.array([19500106, 19500106, 19601006, 19601006])
    birth = yyyymmdd_to_grid_months(dates)
    timetable = Node(
        male=Node(age=780),
        age_by_birth_date=Node(calc=lambda _: np.array([720, 720, 804, 804])),
        day_by_birth_date=Node(
            calc=lambda _: np.array([20130106, 20130106, 20261006, 0])
        ),
    )
    np.testing.assert_allclose(
        age_attaining_pensionable_age(
            timetable, birth, dates, [True, False, False, False]
        ),
        [65, 63, 67, 67],
    )


def test_pensionable_age_accepts_an_empty_population():
    dates = np.array([], dtype=int)
    timetable = Node(
        male=Node(age=780),
        age_by_birth_date=Node(calc=lambda _: dates),
        day_by_birth_date=Node(calc=lambda _: dates),
    )
    assert age_attaining_pensionable_age(timetable, dates, dates, dates).size == 0


def test_months_since_attainment_preserves_both_exact_boundaries_and_negative_time():
    october = grid_month(2025, 10)
    np.testing.assert_array_equal(
        months_since_attaining(
            october - np.array([780, 786, 779.75, 780]), 2025, [65, 65, 65, 65 + 1e-10]
        ),
        [0, 6, -0.25, 0],
    )
    assert months_since_attaining([], 2025, []).size == 0


def test_renting_tenure_includes_private_council_and_housing_association():
    sim = Simulation(situation={"people": {"p": {}}})
    values = sim.tax_benefit_system.get_variable("tenure_type").possible_values
    tenures = list(values)
    expected = [
        v.name in {"RENT_PRIVATELY", "RENT_FROM_COUNCIL", "RENT_FROM_HA"}
        for v in tenures
    ]
    np.testing.assert_array_equal(
        is_renting_tenure(values.encode(np.array([v.name for v in tenures]))), expected
    )
    assert is_renting_tenure(values.encode(np.array([], dtype=str))).size == 0


def test_uc_claimants_exclude_the_partner_but_keep_the_partner_of_a_single_claim():
    person = _Person(
        dict(
            is_uc_assessed_claimant=[True, True, False, True, True, False],
            uc_is_ineligible_partner=[False, True, False, True, True, True],
        ),
        [0, 0, 0, 1, 1, 2],
        benunit_inputs={
            "uc_member_of_couple_claims_as_single_person": [True, False, False]
        },
    )
    np.testing.assert_array_equal(
        claimants(person, YEAR), [True, False, False, False, False, False]
    )
    np.testing.assert_array_equal(
        other_member_of_single_claim(person, YEAR),
        [False, True, False, False, False, False],
    )


def _eligibility(benefits, minimum=np.inf, partner=False):
    return Node(
        relevant_benefits=benefits,
        minimum_tax_credit_award=minimum,
        partner_receipt_counts=partner,
    )


def test_couple_receipt_shares_only_between_claimant_and_partner():
    person = _Person(
        dict(is_claimant_or_partner=[True, True, False, True, True, False]),
        [0, 0, 0, 1, 1, 1],
    )
    receipt = np.array([True, False, False, False, False, True])
    np.testing.assert_array_equal(
        couple_receipt(person, YEAR, receipt), [True, True, False, False, False, True]
    )


@pytest.mark.parametrize("partner", [False, True])
def test_winter_receipt_combines_the_list_and_the_tax_credit_threshold(partner):
    person = _Person(
        dict(
            is_on_pension_credit=[True, False, False, False, False, False],
            tax_credit_award=[0, 0, 25, 26, -1, 27],
            is_claimant_or_partner=[True, True, False, False, False, False],
        ),
        [0, 0, 0, 0, 0, 0],
    )
    eligibility = _eligibility(["is_on_pension_credit"], 26, partner)
    np.testing.assert_array_equal(
        paid_relevant_benefit(person, YEAR, eligibility),
        [True, False, False, True, False, True],
    )
    np.testing.assert_array_equal(
        is_on_relevant_benefit(person, YEAR, eligibility),
        [True, partner, False, True, False, True],
    )


@pytest.mark.parametrize(
    "year, minimum, expected",
    [(2024, 26, [False, True, False]), (2025, np.inf, [False, False, False])],
)
def test_empty_winter_benefit_list_still_uses_the_years_tax_credit_rule(
    year, minimum, expected
):
    sim = Simulation(situation={"people": {"p": {}}})
    params = sim.tax_benefit_system.parameters
    when = period(year)
    params.gov.dwp.winter_fuel_payment.eligibility.relevant_benefits.update(
        period=when, value=[]
    )
    eligibility = params(when).gov.dwp.winter_fuel_payment.eligibility
    assert eligibility.minimum_tax_credit_award == minimum
    person = _Person(dict(tax_credit_award=[25, 26, 0]), [0, 1, 2])
    np.testing.assert_array_equal(
        paid_relevant_benefit(person, when, eligibility), expected
    )


def test_winter_receipt_accepts_an_empty_population():
    person = _Person(dict(tax_credit_award=[], is_on_pension_credit=[]), [])
    assert (
        paid_relevant_benefit(person, YEAR, _eligibility(["is_on_pension_credit"])).size
        == 0
    )


def test_winter_reports_require_the_report_and_payment_on_the_same_person():
    person = _Person(
        dict(
            is_on_pension_credit=[True, False, True, False, False],
            pension_credit_reported=[1, 1, 0, 0, 0],
            tax_credit_award=[0, 0, 26, 26, 25],
            child_tax_credit_reported=[0, 0, 0, 26, 25],
            working_tax_credit_reported=[0] * 5,
        ),
        [0, 0, 1, 2, 3],
    )
    np.testing.assert_array_equal(
        reports_paid_relevant_benefit(
            person, YEAR, _eligibility(["is_on_pension_credit"], 26)
        ),
        [True, False, False, True, False],
    )


def test_winter_partner_exclusion_prefers_report_then_payee_then_head_then_age():
    person = _Person(
        dict(
            age=[80, 70, 80, 70, 70, 80, 70, 80, 70, 80],
            is_claimant_or_partner=[True] * 10,
            is_benunit_head=[
                True,
                False,
                True,
                False,
                True,
                False,
                False,
                False,
                True,
                False,
            ],
            is_on_pension_credit=[
                True,
                True,
                False,
                True,
                True,
                True,
                True,
                True,
                True,
                False,
            ],
            pension_credit_reported=[0, 1] + [0] * 8,
            tax_credit_award=[0] * 10,
            child_tax_credit_reported=[0] * 10,
            working_tax_credit_reported=[0] * 10,
        ),
        [0, 0, 1, 1, 2, 2, 3, 3, 4, 4],
    )
    eligibility = _eligibility(["is_on_pension_credit"])
    on_benefit = paid_relevant_benefit(person, YEAR, eligibility)
    qualifies = np.array([True] * 8 + [False, True])
    np.testing.assert_array_equal(
        is_excluded_relevant_benefit_partner(
            person, YEAR, qualifies, on_benefit, eligibility
        ),
        [True, False, True, False, False, True, True, False, False, False],
    )


def test_winter_amount_prioritises_older_housemates_and_a_relevant_benefit():
    person = _Person(
        dict(
            age=[79, 80, 85, 80, 79, 80, 79, 80, 79, 80],
            is_claimant_or_partner=[False] * 6 + [True, True, False, False],
        ),
        [0, 1, 2, 3, 4, 5, 6, 6, 7, 8],
        [0, 0, 0, 1, 1, 2, 3, 3, 4, 5],
    )
    amount = Node(
        lower=200,
        higher=300,
        lower_shared=100,
        higher_shared_with_under_80=200,
        higher_shared_with_80_or_over=150,
    )
    eligible = np.array([True] * 7 + [False, True, False])
    benefit = np.array([False] * 6 + [True, False, False, False])
    np.testing.assert_array_equal(
        winter_heating_payment_amount(person, YEAR, eligible, benefit, amount, 80),
        [100, 150, 150, 200, 100, 300, 300, 0, 200, 0],
    )
