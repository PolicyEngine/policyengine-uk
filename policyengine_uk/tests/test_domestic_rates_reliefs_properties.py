"""Lone Pensioner Allowance and Disabled Person's Allowance on Northern
Ireland's domestic rates.

SR 2008/124 regs. 3 and 8: 20% off the rates of someone aged 70 or over who
lives alone, ignoring the residents in the Schedule. Rates (NI) Order 1977
art. 31A(10): the rates on 25% of the capital value of an adapted home.

By hand on a bill of 1,200: Lone Pensioner Allowance 240, leaving 960;
Disabled Person's Allowance 300, leaving 900; both, 900 less 20% = 720, because
Lone Pensioner Allowance comes after other reliefs.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

RATE = "gov.local_authorities.domestic_rates.lone_pensioner_allowance.rate"
AGE = "gov.local_authorities.domestic_rates.lone_pensioner_allowance.minimum_age"


def situation(year, homes):
    """Made-up homes: families is a list of lists of ages, one per benefit
    unit; ignored lists the residents, by position, supplied as disregarded."""
    people, benunits, households = {}, {}, {}
    for i, home in enumerate(homes):
        members = []
        for k, ages in enumerate(home["families"]):
            names = [f"p{i}_{k}_{j}" for j in range(len(ages))]
            for name, age in zip(names, ages):
                people[name] = {"age": {year: age}}
                people[name]["has_other_lone_pensioner_allowance_disregard"] = {
                    year: len(members) in home.get("ignored", [])
                }
                members.append(name)
            # Rate Relief with Universal Credit has its own tests below.
            benunits[f"b{i}_{k}"] = {
                "members": names,
                "would_claim_uc": {year: False},
            }
        households[f"h{i}"] = {
            "members": members,
            "region": {year: home.get("region", "NORTHERN_IRELAND")},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "domestic_rates": {year: home.get("bill", 1_200)},
            "qualifies_for_domestic_rates_disabled_persons_allowance": {
                year: home.get("adapted", False)
            },
            "would_claim_lone_pensioner_allowance": {year: home.get("claims", True)},
        }
    return {"people": people, "benunits": benunits, "households": households}


CASES = [
    (dict(families=[[75]]), 960),
    (dict(families=[[70]]), 960),
    (dict(families=[[69]]), 1_200),
    (dict(families=[[75, 74]]), 1_200),
    (dict(families=[[75], [40]]), 1_200),
    # Paragraph 6 ignores under-18s, and a carer once supplied.
    (dict(families=[[75, 17]]), 960),
    (dict(families=[[75], [18]]), 1_200),
    (dict(families=[[75], [40]], ignored=[1]), 960),
    # A pensioner who is in a listed description themselves still qualifies.
    (dict(families=[[75]], ignored=[0]), 960),
    # Ignoring the pensioner doesn't help another resident under 70.
    (dict(families=[[75], [40]], ignored=[0]), 1_200),
    # Two pensioners who are both ignored get one allowance, not two.
    (dict(families=[[75], [80]], ignored=[0, 1]), 960),
    (dict(families=[[75]], claims=False), 1_200),
    (dict(families=[[40]], adapted=True), 900),
    (dict(families=[[75]], adapted=True), 720),
    (dict(families=[[75]], bill=0), 0),
    (dict(families=[[75]], bill=-100, adapted=True), 0),
    *[
        (dict(families=[[75]], region=region, bill=1_200, adapted=True), 1_200)
        for region in ("LONDON", "WALES", "SCOTLAND")
    ],
]


@pytest.mark.parametrize("year", [2015, 2020, 2025, 2027])
def test_bill_after_reliefs(year):
    simulation = Simulation(situation=situation(year, [home for home, _ in CASES]))
    np.testing.assert_allclose(
        simulation.calculate("domestic_rates_less_reliefs", year),
        [expected for _, expected in CASES],
        atol=0.01,
    )


def test_an_adult_still_on_child_benefit_is_ignored():
    """Paragraph 7 of the Schedule: a grandchild of 18 at school doesn't stop
    the allowance; one who has left education does, as does one for whom
    nobody claims Child Benefit."""
    inputs = situation(2025, [dict(families=[[75, 18]]) for _ in range(3)])
    for i, education in enumerate(["UPPER_SECONDARY", "NOT_IN_EDUCATION"] * 2):
        if i < 3:
            inputs["people"][f"p{i}_0_1"]["current_education"] = {2025: education}
    inputs["benunits"]["b2_0"]["would_claim_child_benefit"] = {2025: False}
    simulation = Simulation(situation=inputs)
    np.testing.assert_allclose(
        simulation.calculate("domestic_rates_less_reliefs", 2025), [960, 1_200, 1_200]
    )


def test_totals_and_net_income_use_the_bill_after_reliefs():
    homes = [
        dict(families=[[75]]),
        dict(families=[[75]], claims=False),
        dict(families=[[75]], bill=0),
    ]
    simulation = Simulation(situation=situation(2025, homes))
    for name in ["household_tax", "gov_tax", "pre_budget_change_household_tax"]:
        tax = simulation.calculate(name, 2025)
        assert tax[0] - tax[2] == pytest.approx(960, abs=0.01), name
        assert tax[1] - tax[2] == pytest.approx(1_200, abs=0.01), name
    for name in ["household_net_income", "hbai_household_net_income"]:
        income = simulation.calculate(name, 2025)
        assert income[0] - income[1] == pytest.approx(240, abs=0.01), name


def test_reform_changes_the_rate_and_the_age():
    reform = Reform.from_dict({RATE: {"2025": 0.5}, AGE: {"2025": 66}}, country_id="uk")
    homes = [dict(families=[[66]]), dict(families=[[65]])]
    simulation = Simulation(situation=situation(2025, homes), reform=reform)
    np.testing.assert_allclose(
        simulation.calculate("domestic_rates_less_reliefs", 2025), [600, 1_200]
    )


HOMES = st.fixed_dictionaries(
    {
        "families": st.lists(
            st.lists(st.integers(18, 95), min_size=1, max_size=2).flatmap(
                lambda adults: st.lists(st.integers(0, 17), max_size=2).map(
                    lambda children: adults + children
                )
            ),
            min_size=1,
            max_size=3,
        ),
        "ignored": st.lists(st.integers(0, 5), max_size=3),
        "bill": st.sampled_from([0, 0.01, 999.99, 1_200, 5_000]),
        "adapted": st.booleans(),
        "claims": st.booleans(),
        "region": st.sampled_from(["NORTHERN_IRELAND", "NORTHERN_IRELAND", "WALES"]),
    }
)


@settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(homes=st.lists(HOMES, min_size=10, max_size=20), year=st.integers(2015, 2027))
def test_drawn_homes_match_the_regulations(homes, year):
    """Compare with the rule written out resident by resident. No drawn adult
    is a Child Benefit young person unless the model says so."""
    simulation = Simulation(situation=situation(year, homes))
    child_benefit = simulation.calculate("is_child_benefit_payable_for_person", year)
    actual = simulation.calculate("domestic_rates_less_reliefs", year)
    start = 0
    for home, result in zip(homes, actual):
        ages = [age for family in home["families"] for age in family]
        payable = child_benefit[start : start + len(ages)]
        start += len(ages)
        ignored = [
            age < 18 or i in home["ignored"] or bool(payable[i])
            for i, age in enumerate(ages)
        ]
        alone = any(
            age >= 70 and all(ignored[k] for k in range(len(ages)) if k != i)
            for i, age in enumerate(ages)
        )
        share = 1.0
        if home["region"] == "NORTHERN_IRELAND":
            share -= 0.25 * home["adapted"]
            share *= 1 - 0.2 * (alone and home["claims"])
        assert result == pytest.approx(home["bill"] * share, abs=0.01)


def on_universal_credit(year, families, **household):
    """One home for each family: dicts of ages, earnings and other amounts."""
    people, benunits, households = {}, {}, {}
    for i, family in enumerate(families):
        members = []
        for j, age in enumerate(family["ages"]):
            name = f"p{i}_{j}"
            people[name] = {"age": {year: age}}
            members.append(name)
        people[members[0]]["employment_income"] = {year: family.get("earnings", 0)}
        people[members[0]]["council_tax_benefit_reported"] = {
            year: family.get("reported", 0)
        }
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_uc": {year: family.get("uc", True)},
        }
        for name in ["uc_earned_income_before_work_allowance", "uc_unearned_income"]:
            if name in family:
                benunits[f"b{i}"][name] = {year: family[name]}
        households[f"h{i}"] = {
            "members": members,
            "region": {year: family.get("region", "NORTHERN_IRELAND")},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "domestic_rates": {year: family.get("bill", 1_200)},
            "qualifies_for_domestic_rates_disabled_persons_allowance": {
                year: family.get("adapted", False)
            },
        }
    return {"people": people, "benunits": benunits, "households": households}


def test_rate_relief_with_universal_credit():
    """2025-26, by hand. A lone parent of one child born before April 2017
    who owns their home:

    - maximum amount (400.14 + 339.00) x 12 = 8,869.68;
    - work allowance without housing 684 x 12 = 8,208;
    - net earnings 14,000: Universal Credit takes 55% x (14,000 - 8,208) =
      3,185.60, leaving 5,684.08;
    - Rate Relief income 14,000 - 4,104 + 5,684.08 = 15,580.08, which is
      6,710.40 over the maximum amount; 15% of that is 1,006.56, so the
      relief on 1,200 is 193.44 and the bill is 1,006.56;
    - net earnings 10,000: Universal Credit 8,869.68 - 985.60 = 7,884.08;
      income 5,896 + 7,884.08 = 13,780.08; excess 4,910.40; 15% is 736.56;
    - unearned income of 2,000 lowers Universal Credit by 2,000, so income
      stays at the maximum amount and the bill is nil.
    """
    parent = dict(ages=[35, 10])
    net = "uc_earned_income_before_work_allowance"
    families = [
        parent,
        dict(parent, **{net: 14_000}),
        dict(parent, **{net: 10_000}),
        dict(parent, uc_unearned_income=2_000),
        dict(parent, uc=False),
        dict(parent, region="WALES"),
        # Relief on the bill left after Disabled Person's Allowance, 900.
        dict(parent, adapted=True, **{net: 10_000}),
        # A report counts as part of the relief, not on top of it.
        dict(parent, reported=300),
    ]
    simulation = Simulation(situation=on_universal_credit(2025, families))
    np.testing.assert_allclose(
        simulation.calculate("domestic_rates_less_reliefs", 2025),
        [0, 1_006.56, 736.56, 0, 1_200, 1_200, 736.56, 300],
        atol=0.02,
    )


def test_reported_support_counts_for_its_own_family_and_first():
    """A lone pensioner reporting 600 or 1,200 gets 20% of what is left, 120
    or nothing. One family's report doesn't use up another's relief: joint
    tenants, one reporting 600 and the other on Universal Credit with half
    the bill, 600, to relieve."""
    pensioner = dict(ages=[75], uc=False)
    inputs = on_universal_credit(
        2025,
        [
            dict(pensioner, reported=600),
            dict(pensioner, reported=1_200),
            dict(ages=[60], uc=False, reported=600),
            dict(ages=[35]),
        ],
    )
    # Put the last two families in one rented home.
    home = inputs["households"]["h2"]
    home["members"] = home["members"] + inputs["households"].pop("h3")["members"]
    home["tenure_type"] = {2025: "RENT_PRIVATELY"}
    for benunit in ["b0", "b1", "b2", "b3"]:
        inputs["benunits"][benunit]["share_of_household_rent"] = {
            2025: 0.5 if benunit in ["b2", "b3"] else 1
        }
    simulation = Simulation(situation=inputs)
    np.testing.assert_allclose(
        simulation.calculate("lone_pensioner_allowance", 2025), [120, 0, 0], atol=0.01
    )
    np.testing.assert_allclose(
        simulation.calculate("domestic_rates_less_reliefs", 2025),
        [1_080, 1_200, 600],
        atol=0.01,
    )


@pytest.mark.parametrize(
    "first,second,left",
    [
        # Support already reported for the whole bill leaves nothing to relieve.
        (dict(ages=[60], uc=False, reported=1_200), dict(ages=[35]), 1_200),
        (dict(ages=[60], reported=1_200), dict(ages=[35]), 1_200),
        (dict(ages=[60], uc=False, reported=900), dict(ages=[35]), 900),
    ],
)
def test_relief_and_reports_never_exceed_the_bill(first, second, left):
    """Joint tenants with half of a 1,200 bill each."""
    inputs = on_universal_credit(2025, [first, second])
    home = inputs["households"]["h0"]
    home["members"] = home["members"] + inputs["households"].pop("h1")["members"]
    home["tenure_type"] = {2025: "RENT_PRIVATELY"}
    for benunit in inputs["benunits"].values():
        benunit["share_of_household_rent"] = {2025: 0.5}
    simulation = Simulation(situation=inputs)
    assert simulation.calculate("domestic_rates_less_reliefs", 2025)[0] == left


def test_no_rate_relief_beside_housing_benefit_and_the_cap_lowers_income():
    """Regulation 10(1)(c), and 10(6)(c): the award counts after the cap."""
    inputs = on_universal_credit(2025, [dict(ages=[35]), dict(ages=[35])])
    for benunit, amount in [("b0", 0), ("b1", 1)]:
        inputs["benunits"][benunit]["housing_benefit"] = {2025: amount}
        inputs["benunits"][benunit]["in_specified_or_temporary_accommodation"] = {
            2025: True
        }
    simulation = Simulation(situation=inputs)
    np.testing.assert_allclose(
        simulation.calculate("universal_credit_rate_relief", 2025), [1_200, 0]
    )
    # Unearned income of 1,000 with no cap leaves income at the maximum. A
    # cap of 2,000 lowers it, so the relief is still the whole bill.
    capped = on_universal_credit(2025, [dict(ages=[35], uc_unearned_income=1_000)])
    capped["benunits"]["b0"]["uc_benefit_cap_reduction_after_floor"] = {2025: 2_000}
    simulation = Simulation(situation=capped)
    assert simulation.calculate("universal_credit_rate_relief", 2025)[0] == 1_200


@pytest.mark.parametrize("year,bill", [(2016, 1_200), (2017, 1_200), (2018, 0)])
def test_rate_relief_starts_with_universal_credit(year, bill):
    simulation = Simulation(situation=on_universal_credit(year, [dict(ages=[35])]))
    assert simulation.calculate("domestic_rates_less_reliefs", year)[0] == bill


@settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    ages=st.lists(st.integers(0, 15), max_size=4),
    steps=st.lists(st.integers(-1_000, 60_000), min_size=8, max_size=16),
    bill=st.sampled_from([0, 0.01, 700, 1_200, 5_000]),
    year=st.integers(2018, 2027),
)
def test_rate_relief_bounds(ages, steps, bill, year):
    """The bill after relief stays between nothing and the bill, and doesn't
    fall as earnings rise."""
    families = [
        dict(ages=[35, *ages], earnings=earnings, bill=bill)
        for earnings in sorted(steps)
    ]
    simulation = Simulation(situation=on_universal_credit(year, families))
    after = simulation.calculate("domestic_rates_less_reliefs", year)
    assert (after >= 0).all() and (after <= bill + 0.01).all()
    entitled = simulation.calculate("is_uc_entitled", year)
    np.testing.assert_allclose(after[~entitled], bill, atol=0.01)
    assert (np.diff(after[entitled]) >= -0.02).all()


def check_abolition(inputs, gain, support):
    for home in inputs["households"].values():
        home["tv_licence"] = {2025: 0}
        home["winter_fuel_allowance"] = {2025: 0}
    off = Simulation(situation=inputs)
    on = Simulation(
        situation=inputs, reform={"gov.contrib.abolish_domestic_rates": True}
    )
    for name, expected in [
        ("household_net_income", gain),
        ("hbai_household_net_income_before_reset_to_zero", gain),
        ("gov_balance", -gain),
        ("household_benefits", -support),
        ("gov_spending", -support),
        ("household_tax", -gain - support),
        ("pre_budget_change_household_tax", -gain - support),
        ("gov_tax", -gain - support),
    ]:
        before = off.calculate(name, 2025)
        after = on.calculate(name, 2025)
        np.testing.assert_allclose(after - before, expected, atol=0.02, err_msg=name)
    return off


@pytest.mark.parametrize(
    "ages,report,gain,removed",
    [
        ([35, 10], 300, 0, 300),  # UC covers the entire bill.
        ([75], 1200, 0, 1200),
        ([75], 600, 480, 600),  # 80% of the unsupported 600.
        ([75], 0, 960, 0),
        ([75], 1500, 0, 1200),  # Keep the excess.
    ],
)
def test_abolition_removes_only_rates_support(ages, report, gain, removed):
    inputs = on_universal_credit(2025, [dict(ages=ages, reported=report)])
    check_abolition(inputs, gain, removed)


def test_rate_rebate_before_pensioner_allowance():
    inputs = on_universal_credit(2025, [dict(ages=[75])])
    person = inputs["people"]["p0_0"]
    person["housing_benefit_reported"] = {2025: 360}
    person["housing_benefit_report_is_rate_rebate_only"] = {2025: True}
    # 20% of (1,200 - 360) = 168.
    off = check_abolition(inputs, 672, 0)
    assert off.calculate("lone_pensioner_allowance", 2025)[0] == 168


@pytest.mark.parametrize("bill,region", [(-100, "NORTHERN_IRELAND"), (1200, "WALES")])
def test_abolition_only_changes_positive_ni_bills(bill, region):
    inputs = on_universal_credit(
        2025, [dict(ages=[40], earnings=30000, bill=bill, region=region)]
    )
    check_abolition(inputs, 0, 0)


@pytest.mark.parametrize("share,gain", [(None, 1200), (0.5, 600), (1, 0)])
def test_joint_owners_rates_share(share, gain):
    inputs = on_universal_credit(
        2025, [dict(ages=[35]), dict(ages=[40], earnings=30000)]
    )
    home = inputs["households"]["h0"]
    home["members"] = home["members"] + inputs["households"].pop("h1")["members"]
    for i, unit in enumerate(inputs["benunits"].values()):
        unit["share_of_household_rent"] = {2025: i}
        if share is not None:
            unit["share_of_domestic_rates"] = {2025: share if i == 0 else 1 - share}
    off = check_abolition(inputs, gain, 0)
    assert off.calculate("universal_credit_rate_relief", 2025)[0] == 1200 - gain


@pytest.mark.parametrize(
    "age,adapted,bill", [(75, False, 960), (70, True, 720), (69, False, 1200)]
)
def test_pensioner_switch_examples(age, adapted, bill):
    # Income tax is 20% of 30,000 less 12,570. Disability relief comes first.
    inputs = on_universal_credit(
        2025, [dict(ages=[age], earnings=30000, adapted=adapted)]
    )
    off = check_abolition(inputs, bill, 0)
    assert off.calculate("household_tax", 2025)[0] == pytest.approx(
        3486 + bill, abs=0.02
    )
    assert off.calculate("household_net_income", 2025)[0] == pytest.approx(
        26514 - bill, abs=0.02
    )


def test_reported_support_across_joint_owners():
    # Two reports totalling 1,500 cover 1,200. Keep 20% of each report.
    inputs = on_universal_credit(
        2025, [dict(ages=[75], reported=900), dict(ages=[75], reported=600)]
    )
    home = inputs["households"]["h0"]
    home["members"] = home["members"] + inputs["households"].pop("h1")["members"]
    check_abolition(inputs, 0, 1200)
    on = Simulation(
        situation=inputs, reform={"gov.contrib.abolish_domestic_rates": True}
    )
    np.testing.assert_allclose(
        on.calculate("council_tax_benefit", 2025), [180, 120], atol=0.01
    )


def test_unrelated_reports_survive_abolition():
    # Unmarked Housing Benefit is for rent. A zero bill cannot absorb any
    # reported support, and the switch does not apply in Great Britain.
    inputs = on_universal_credit(
        2025,
        [
            dict(ages=[75], reported=300),
            dict(ages=[75], reported=300, bill=0),
            dict(ages=[40], reported=300, region="LONDON", earnings=30000),
        ],
    )
    for person in inputs["people"].values():
        person["housing_benefit_reported"] = {2025: 360}
    for unit in inputs["benunits"].values():
        unit["housing_benefit"] = {2025: 360}
    # The first pensioner owes 80% of (1,200 - 300).
    off = check_abolition(inputs, np.array([720, 0, 0]), np.array([300, 0, 0]))
    np.testing.assert_allclose(off.calculate("housing_benefit_rate_rebate", 2025), 0)


def test_omitted_rates_share_in_a_mixed_simulation():
    inputs = on_universal_credit(2025, [dict(ages=[35]) for _ in range(3)])
    inputs["benunits"]["b1"]["share_of_domestic_rates"] = {2025: 0}
    inputs["benunits"]["b2"]["share_of_domestic_rates"] = {2025: 0.5}
    sim = Simulation(situation=inputs)
    np.testing.assert_allclose(
        sim.calculate("universal_credit_rate_relief", 2025), [1200, 0, 600]
    )


def test_rate_only_housing_benefit_excludes_uc_rate_relief():
    """SR 2017/184 reg. 10(1)(c): only the £360 rebate comes off."""
    inputs = on_universal_credit(2025, [dict(ages=[35, 10], earnings=14_000)])
    parent = inputs["people"]["p0_0"]
    parent["housing_benefit_reported"] = {2025: 360}
    parent["housing_benefit_report_is_rate_rebate_only"] = {2025: True}
    sim = Simulation(situation=inputs)
    assert sim.calculate("domestic_rates_less_reliefs", 2025)[0] == 840
    assert sim.calculate("universal_credit_rate_relief", 2025)[0] == 0


def test_rate_rebate_only_excludes_its_own_family():
    inputs = on_universal_credit(2025, [dict(ages=[35]), dict(ages=[40])])
    home = inputs["households"]["h0"]
    home["members"] = home["members"] + (inputs["households"].pop("h1")["members"])
    for family in inputs["benunits"].values():
        family["share_of_domestic_rates"] = {2025: 0.5}
    person = inputs["people"]["p0_0"]
    person["housing_benefit_reported"] = {2025: 360}
    person["housing_benefit_report_is_rate_rebate_only"] = {2025: True}
    sim = Simulation(situation=inputs)
    np.testing.assert_array_equal(
        sim.calculate("universal_credit_rate_relief", 2025), [0, 600]
    )


@pytest.mark.parametrize("bill,left", [(1_200, 1_200), (0.01, 0.01)])
def test_negative_report_cannot_create_relief(bill, left):
    inputs = on_universal_credit(
        2025, [dict(ages=[35], uc=False, reported=-50, bill=bill)]
    )
    sim = Simulation(situation=inputs)
    assert sim.calculate("domestic_rates_less_reliefs", 2025)[0] == pytest.approx(left)


def test_negative_report_cannot_increase_allowances():
    inputs = on_universal_credit(
        2025, [dict(ages=[75], reported=-50), dict(ages=[35], reported=-50)]
    )
    sim = Simulation(situation=inputs)
    assert sim.calculate("lone_pensioner_allowance", 2025)[0] == 240
    assert sim.calculate("universal_credit_rate_relief_above_report", 2025)[1] == 1_200


def test_negative_report_cannot_offset_another_familys_support():
    inputs = on_universal_credit(
        2025, [dict(ages=[35], reported=-50), dict(ages=[45], uc=False, reported=900)]
    )
    home = inputs["households"]["h0"]
    home["members"] = home["members"] + inputs["households"].pop("h1")["members"]
    for family in inputs["benunits"].values():
        family["share_of_domestic_rates"] = {2025: 0.5}
    # Only £300 of the £1,200 bill is unsupported.
    sim = Simulation(situation=inputs)
    assert sim.calculate("domestic_rates_less_reliefs", 2025)[0] == 900


REPORTED_BENEFITS = {"gov.contrib.policyengine.disable_simulated_benefits": True}


@pytest.mark.parametrize("reported", [False, True])
def test_rate_relief_uses_supplied_uc(reported):
    inputs = on_universal_credit(2025, [dict(ages=[35, age]) for age in (6, 6, 10)])
    for i, award in enumerate([0, 5000, 9869.68]):
        if reported:
            inputs["people"][f"p{i}_0"]["universal_credit_reported"] = {2025: award}
        else:
            inputs["benunits"][f"b{i}"]["universal_credit"] = {2025: award}
    sim = Simulation(situation=inputs, reform=REPORTED_BENEFITS if reported else None)
    # No award, full relief, then 15% of £1,000 above the older child's £8,869.68 maximum.
    np.testing.assert_allclose(
        sim.calculate("domestic_rates_payable", 2025), [1200, 0, 150], atol=0.01
    )


@pytest.mark.parametrize("reported", [False, True])
def test_supplied_housing_benefit_counts_rebate_once(reported):
    inputs = on_universal_credit(
        2025, [dict(ages=[80, 78]), dict(ages=[50], earnings=9000), dict(ages=[35, 6])]
    )
    for i, home in enumerate(inputs["households"].values()):
        home["tv_licence"] = {2025: 0}
        home["winter_fuel_allowance"] = {2025: 0}
        person = inputs["people"][f"p{i}_0"]
        person["housing_benefit_reported"] = {2025: 360}
        person["housing_benefit_report_is_rate_rebate_only"] = {2025: True}
        if not reported:
            inputs["benunits"][f"b{i}"]["housing_benefit"] = {2025: 360}
    inputs["people"]["p0_0"]["state_pension_reported"] = {2025: 9000}
    inputs["people"]["p2_0"]["universal_credit_reported"] = {2025: 5000}
    sim = Simulation(situation=inputs, reform=REPORTED_BENEFITS if reported else None)
    income = sim.calculate("household_net_income", 2025)
    if reported:
        np.testing.assert_allclose(income, [8160, 8160, 4160], atol=0.01)
    else:
        # The same supplied award already pays the rebate as income.
        for person in inputs["people"].values():
            person["housing_benefit_report_is_rate_rebate_only"] = {2025: False}
        ordinary = Simulation(situation=inputs)
        np.testing.assert_allclose(
            income, ordinary.calculate("household_net_income", 2025), atol=0.01
        )


def test_abolition_preserves_negative_report_in_shared_home():
    inputs = on_universal_credit(
        2025,
        [
            dict(ages=[40], uc=False, reported=900),
            dict(ages=[45], uc=False, reported=-40),
        ],
    )
    home = inputs["households"]["h0"]
    home["members"] = home["members"] + inputs["households"].pop("h1")["members"]
    inputs["people"]["p0_0"]["council_tax_reduction_liable_person"] = {2025: True}
    inputs["people"]["p1_0"]["council_tax_reduction_liable_person"] = {2025: False}
    check_abolition(inputs, 300, 900)


def test_abolition_keeps_supplied_council_tax_benefit():
    inputs = on_universal_credit(2025, [dict(ages=[75], reported=700)])
    sim = Simulation(
        situation=inputs,
        reform={**REPORTED_BENEFITS, "gov.contrib.abolish_domestic_rates": True},
    )
    assert sim.calculate("council_tax_benefit", 2025)[0] == 700
    assert sim.calculate("domestic_rates_payable", 2025)[0] == 0


@pytest.mark.parametrize("abolish", [False, True])
def test_negative_domestic_rates_outside_ni(abolish):
    inputs = on_universal_credit(2025, [dict(ages=[40], region="LONDON", bill=-80)])
    sim = Simulation(
        situation=inputs, reform={"gov.contrib.abolish_domestic_rates": abolish}
    )
    assert sim.calculate("domestic_rates_payable", 2025)[0] == -80
