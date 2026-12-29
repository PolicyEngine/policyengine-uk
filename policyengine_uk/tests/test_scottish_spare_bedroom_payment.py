"""The Discretionary Housing Payment for a spare bedroom in Scotland (#3675).

The rent is £9,600 a year unless a test says otherwise, so one spare bedroom
takes 14% (£1,344) and two or more take 25% (£2,400).
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.scenarios import abolish_benefit_cap

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

PAYMENT = "scottish_spare_bedroom_payment"
CLAIMS = "would_claim_scottish_spare_bedroom_payment"
NET = "household_net_income"
REGIONS = {
    "SCOTLAND": "SCOTLAND",
    "ENGLAND": "NORTH_WEST",
    "WALES": "WALES",
    "NORTHERN_IRELAND": "NORTHERN_IRELAND",
}


def home(rooms, country="SCOTLAND", year=2026, age=40, rent=9_600, **family):
    """One council tenant. The Universal Credit standard allowance is £5,000."""
    return {
        "people": {"tenant": {"age": {year: age}}},
        "benunits": {
            "family": {
                "members": ["tenant"],
                "uc_standard_allowance": {year: 5_000},
                **{name: {year: value} for name, value in family.items()},
            }
        },
        "households": {
            "home": {
                "members": ["tenant"],
                "country": {year: country},
                "region": {year: REGIONS[country]},
                "tenure_type": {year: "RENT_FROM_COUNCIL"},
                "rent": {year: rent},
                "num_bedrooms": {year: rooms},
            }
        },
    }


def housing_benefit_home(rooms, country="SCOTLAND", year=2026, **facts):
    """The same tenant on a continuing Housing Benefit claim, with no income."""
    facts = {"housing_benefit_applicable_income": 0, **facts}
    data = home(rooms, country, year, would_claim_uc=False, **facts)
    data["people"]["tenant"]["housing_benefit_reported"] = {year: 9_600}
    return data


def combine(*cases):
    data = {"people": {}, "benunits": {}, "households": {}}
    for i, case in enumerate(cases):
        for group, items in case.items():
            for name, facts in items.items():
                data[group][f"{name}{i}"] = {
                    key: [f"{m}{i}" for m in value] if key == "members" else value
                    for key, value in facts.items()
                }
    return data


def check(sim, year=2026, **expected):
    for name, amount in expected.items():
        np.testing.assert_allclose(
            sim.calculate(name, year), amount, atol=0.01, err_msg=name
        )


@pytest.mark.parametrize(
    "rooms, lost", [(0, 0), (1, 0), (2, 1_344), (3, 2_400), (5, 2_400)]
)
def test_universal_credit(rooms, lost):
    sim = Simulation(situation=home(rooms))
    check(sim, universal_credit=14_600 - lost, **{PAYMENT: lost})


@pytest.mark.parametrize("rooms, lost", [(1, 0), (2, 1_344), (3, 2_400)])
def test_housing_benefit(rooms, lost):
    sim = Simulation(situation=housing_benefit_home(rooms))
    check(sim, universal_credit=0, housing_benefit=9_600 - lost, **{PAYMENT: lost})


def test_four_countries_in_one_simulation():
    """Scotland is made whole. England and Wales keep the loss, and Northern
    Ireland has none, because its rent stays whole."""
    countries = ["SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"]
    sim = Simulation(situation=combine(*[home(2, country) for country in countries]))
    check(
        sim,
        universal_credit=[13_256, 13_256, 13_256, 14_600],
        uc_spare_bedroom_reduction=[1_344, 1_344, 1_344, 0],
        **{PAYMENT: [1_344, 0, 0, 0]},
    )
    whole = Simulation(situation=combine(*[home(1, country) for country in countries]))
    change = sim.calculate(NET, 2026) - whole.calculate(NET, 2026)
    np.testing.assert_allclose(change, [0, -1_344, -1_344, 0], atol=0.01)


def test_two_scottish_households():
    sim = Simulation(
        situation=combine(home(2), housing_benefit_home(3), home(3, rent=5_000))
    )
    check(sim, **{PAYMENT: [1_344, 2_400, 1_250]})


def test_every_total_counts_it_once():
    with_payment = Simulation(situation=home(2))
    without = Simulation(situation=home(2, **{CLAIMS: False}))
    check(without, universal_credit=13_256, **{PAYMENT: 0})
    for total in (
        NET,
        "household_benefits",
        "gov_spending",
        "hbai_benefits",
        "hbai_household_net_income",
        "pre_budget_change_household_benefits",
    ):
        change = with_payment.calculate(total, 2026) - without.calculate(total, 2026)
        assert change[0] == pytest.approx(1_344, abs=0.01), total


@pytest.mark.parametrize(
    "case", [home(2), housing_benefit_home(2)], ids=["universal_credit", "legacy"]
)
def test_no_award_counts_it_as_income(case):
    refused = combine(case)
    refused["benunits"]["family0"][CLAIMS] = {2026: False}
    paid, unpaid = Simulation(situation=combine(case)), Simulation(situation=refused)
    assert paid.calculate(PAYMENT, 2026)[0] == pytest.approx(1_344, abs=0.01)
    for name in (
        "universal_credit",
        "uc_unearned_income",
        "housing_benefit",
        "housing_benefit_applicable_income",
        "income_support",
        "pension_credit",
        "council_tax_benefit",
        "benefit_cap_welfare_benefits",
        "income_tax",
    ):
        np.testing.assert_array_equal(
            paid.calculate(name, 2026), unpaid.calculate(name, 2026), err_msg=name
        )


@pytest.mark.parametrize(
    "income, award, payment",
    [
        # £5,000 + £8,256 = £13,256 before income.
        (13_200, 56, 1_344),
        # £14,600 - £13,300 = £1,300 on the whole rent, and nothing on the
        # reduced rent. No award, so no payment.
        (13_300, 0, 0),
        # Nothing on the whole rent either.
        (15_000, 0, 0),
    ],
)
def test_nil_universal_credit(income, award, payment):
    sim = Simulation(situation=home(2, uc_unearned_income=income))
    check(sim, universal_credit=award, **{PAYMENT: payment})


@pytest.mark.parametrize(
    "excess, award, payment",
    # 65% of £12,000 is £7,800, and of £13,000 £8,450.
    [(12_000, 8_256 - 7_800, 1_344), (13_000, 0, 0)],
)
def test_nil_housing_benefit(excess, award, payment):
    sim = Simulation(
        situation=housing_benefit_home(
            2,
            housing_benefit_applicable_amount=5_000,
            housing_benefit_applicable_income=5_000 + excess,
        )
    )
    check(sim, housing_benefit=award, **{PAYMENT: payment})


def test_pension_age_housing_benefit_is_exempt():
    sim = Simulation(situation=home(3, age=75, housing_benefit_applicable_income=0))
    check(sim, housing_benefit=9_600, **{PAYMENT: 0})


def test_first_funded_year():
    """Full funding starts on 1 April 2014. The model can't work out either
    award before 2015-16, so this checks the date on the parameter."""
    share = CountryTaxBenefitSystem().parameters.get_child(
        "gov.social_security_scotland.spare_bedroom_payment.share"
    )
    assert share("2013-04-30") == share("2014-03-31") == 0
    assert share("2014-04-01") == share("2015-04-30") == 1


@pytest.mark.parametrize("year", range(2015, 2031))
def test_every_year_from_2015(year):
    sim = Simulation(situation=housing_benefit_home(2, year=year))
    check(sim, year, housing_benefit=8_256, **{PAYMENT: 1_344})


def test_reform_of_the_percentage():
    reform = {"gov.dwp.social_rent.one_spare": {"2026-01-01.2030-12-31": 0.2}}
    situation = combine(home(2), home(2, "ENGLAND"), housing_benefit_home(2))
    sim = Simulation(situation=situation, reform=reform)
    # 20% of £9,600 is £1,920.
    check(
        sim,
        universal_credit=[12_680, 12_680, 0],
        housing_benefit=[0, 0, 7_680],
        **{PAYMENT: [1_920, 0, 1_920]},
    )


def test_reform_of_the_share_paid():
    share = "gov.social_security_scotland.spare_bedroom_payment.share"
    reform = {share: {"2026-01-01.2030-12-31": 0.5}}
    sim = Simulation(situation=home(3), reform=reform)
    check(sim, **{PAYMENT: 1_200})


def test_joint_tenants_on_housing_benefit():
    """Two single tenants in a three-bedroom home: one spare bedroom, and
    each owes half of the rent."""
    data = housing_benefit_home(3)
    data["people"]["tenant"]["is_household_head"] = {2026: True}
    data["people"]["other"] = {
        "age": {2026: 40},
        "housing_benefit_reported": {2026: 4_800},
    }
    data["benunits"]["second"] = {
        "members": ["other"],
        "would_claim_uc": {2026: False},
        "liable_for_share_of_household_rent": {2026: True},
        "housing_benefit_applicable_income": {2026: 0},
    }
    data["households"]["home"]["members"].append("other")
    sim = Simulation(situation=data)
    check(sim, housing_benefit=[4_128, 4_128], **{PAYMENT: [672, 672]})


@pytest.mark.parametrize(
    "rent, award, payment",
    [
        # The 2026-27 cap for a single person outside London is £14,753.
        # £5,000 + 86% of £10,800 = £14,288. On the whole rent, £15,800 less
        # the cap's £1,047 is £14,753, so the reduction costs £465.
        (10_800, 14_288, 465),
        # £5,000 + 86% of £12,000 is over the cap, so the whole rent would
        # bring no more.
        (12_000, 14_753, 0),
    ],
)
def test_benefit_cap_on_universal_credit(rent, award, payment):
    sim = Simulation(situation=home(2, rent=rent))
    check(sim, universal_credit=award, **{PAYMENT: payment})


def test_benefit_cap_on_housing_benefit():
    # 86% of £17,000 is £14,620, and the cap would hold £17,000 to £14,753.
    sim = Simulation(situation=housing_benefit_home(2, rent=17_000))
    check(sim, housing_benefit=14_620, **{PAYMENT: 133})


def test_abolishing_the_benefit_cap():
    # Without a cap, the whole £1,680 (14% of £12,000) is a loss.
    sim = Simulation(situation=home(2, rent=12_000), scenario=abolish_benefit_cap)
    check(sim, universal_credit=15_320, **{PAYMENT: 1_680})


def test_supplied_cap_total_for_a_housing_benefit_tenant():
    """Universal Credit's cap can't be worked out from this total alone, so a
    tenant on Housing Benefit must not need it."""
    data = housing_benefit_home(2, benefit_cap_welfare_benefits=8_256)
    check(Simulation(situation=data), housing_benefit=8_256, **{PAYMENT: 1_344})


def test_no_payment_without_the_housing_costs_element():
    sim = Simulation(situation=home(2, would_claim_uc_housing_costs_element=False))
    check(sim, universal_credit=5_000, **{PAYMENT: 0})


def test_private_tenant_gets_nothing():
    data = home(3, uc_LHA_cap=7_000)
    data["households"]["home"]["tenure_type"] = {2026: "RENT_PRIVATELY"}
    check(Simulation(situation=data), universal_credit=12_000, **{PAYMENT: 0})
