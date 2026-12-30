"""A reform that moves a family out of a simulated Council Tax Reduction scheme
does not swap its simulated reduction for the one it reported (#2943).

The couple are 70 and 55 in a council whose working-age scheme the model does
not simulate, with £5,200 of State Pension, £5,500 of pay, a £3,000 bill and a
reported reduction of £300. Without Universal Credit they are in the
pension-age scheme, which takes off the whole bill.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Scenario, Simulation
from policyengine_uk.data import UKSingleYearDataset

ALLOWANCE = "gov.dwp.universal_credit.standard_allowance.amount"
AWARD = "council_tax_benefit"
SUPPORTED = "council_tax_reduction_scheme_supported"
NET_INCOME = "household_net_income"
NEW_CLAIMANT = "uc_receives_new_claimant_health_element"
OUTPUTS = (AWARD, SUPPORTED, "universal_credit", NET_INCOME)
ID_COLUMNS = (
    "person_id",
    "person_benunit_id",
    "person_household_id",
    "benunit_id",
    "household_id",
)


def couple(pay=5_500, partner_age=55, bill=3_000, **place):
    return {
        "people": [
            {
                "age": 70,
                "is_household_head": True,
                "basic_state_pension": 5_200,
                "council_tax_benefit_reported": 300,
            },
            {"age": partner_age, "employment_income": pay},
        ],
        "lodger": None,
        "home": {
            "region": "SOUTH_EAST",
            "local_authority": "MAIDSTONE",
            "tenure_type": "OWNED_OUTRIGHT",
            "council_tax": bill,
            "rent": 0,
            **place,
        },
    }


def built(homes, year):
    def dated(inputs):
        return {name: {year: value} for name, value in inputs.items()}

    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, home in enumerate(homes):
        members = []
        for j, person in enumerate(home["people"]):
            members.append(f"person {i} {j}")
            situation["people"][members[-1]] = dated(person)
        situation["benunits"][f"family {i}"] = {
            "members": list(members),
            **dated({"would_claim_uc": True}),
        }
        if home["lodger"]:
            members.append(f"lodger {i}")
            situation["people"][members[-1]] = dated(home["lodger"])
            situation["benunits"][f"lodger family {i}"] = {"members": members[-1:]}
        situation["households"][f"home {i}"] = {
            "members": members,
            **dated(home["home"]),
        }
    return situation


def before_and_after(*homes, year=2026, monthly=30, extra=None):
    """Every output on current law, and with ``monthly`` pounds more in each
    standard allowance of Universal Credit."""
    situation = built(homes, year)
    baseline = Simulation(situation=situation)
    amounts = baseline.tax_benefit_system.parameters(year)
    for name in ALLOWANCE.split("."):
        amounts = getattr(amounts, name)
    changes = {
        f"{ALLOWANCE}.{name}": {
            f"{year}-01-01.{year}-12-31": float(getattr(amounts, name)) + monthly
        }
        for name in ("SINGLE_YOUNG", "SINGLE_OLD", "COUPLE_YOUNG", "COUPLE_OLD")
    }
    reform = Simulation(
        situation=situation,
        scenario=Scenario(parameter_changes={**changes, **(extra or {})}),
    )
    return [
        {name: np.asarray(each.calculate(name, year)) for name in OUTPUTS}
        for each in (baseline, reform)
    ]


def test_a_small_universal_credit_award_does_not_cost_the_simulated_reduction():
    before, after = before_and_after(couple())
    # 12 x £666.97 - £5,200 - 55% x £5,500 is below nothing; £30 more a month
    # makes it £138.64. That ends the claim under the pension-age scheme.
    assert before["universal_credit"] == [0]
    assert after["universal_credit"] == pytest.approx([138.64], abs=0.01)
    assert before[SUPPORTED].tolist() == [True]
    assert after[SUPPORTED].tolist() == [False]
    assert before[AWARD] == after[AWARD] == [3_000]
    change = after["household_net_income"] - before["household_net_income"]
    assert change == pytest.approx([138.64], abs=0.01)


def test_losing_universal_credit_does_not_add_a_simulated_reduction():
    # On £4,500 of pay the award is £328.64, and £30 a month less ends it.
    before, after = before_and_after(couple(pay=4_500), monthly=-30)
    assert before["universal_credit"] == pytest.approx([328.64], abs=0.01)
    assert after["universal_credit"] == [0]
    assert after[SUPPORTED].tolist() == [True]
    assert before[AWARD] == after[AWARD] == [300]


def test_the_award_moves_at_the_exact_end_of_universal_credit():
    # £8,003.64 + £360 - £5,200 = £3,163.64, which 55% of £5,752.07 uses up.
    before, after = before_and_after(couple(pay=5_752), couple(pay=5_753))
    assert after[SUPPORTED].tolist() == [False, True]
    assert before[AWARD].tolist() == after[AWARD].tolist() == [3_000, 3_000]


@pytest.mark.parametrize("year", [2015, 2018, 2020, 2023, 2026, 2029])
def test_only_universal_credit_changes_in_every_year_and_nation(year):
    homes = [
        couple(),
        couple(region="LONDON", local_authority="CAMDEN"),
        couple(region="WALES", local_authority="CARDIFF"),
        couple(region="SCOTLAND", local_authority="GLASGOW_CITY"),
        couple(region="NORTHERN_IRELAND", local_authority="BELFAST", bill=0),
        couple(pay=0),
        couple(bill=0),
        couple(partner_age=69),
    ]
    before, after = before_and_after(*homes, year=year)
    moved = before[SUPPORTED] != after[SUPPORTED]
    # Wales and Scotland are simulated at every age, and Northern Ireland never.
    assert not moved[[2, 3, 4]].any()
    np.testing.assert_array_equal(before[AWARD][moved], after[AWARD][moved])


def test_a_lodgers_report_stays_out_of_the_award():
    # Beside a simulated claim the lodger's reported £100 is not counted. It
    # must not appear because the couple's claim stopped being simulated.
    home = couple()
    home["lodger"] = {"age": 30, "council_tax_benefit_reported": 100}
    before, after = before_and_after(home, couple())
    assert after[SUPPORTED].tolist()[0] is False
    assert before[AWARD].tolist() == after[AWARD].tolist() == [3_000, 0, 3_000]


def test_a_business_loss_and_a_family_that_does_not_move():
    loss = couple(pay=5_500)
    loss["people"][1]["self_employment_income"] = -1_000
    young = couple()
    young["people"][0].update(age=40, basic_state_pension=0)
    before, after = before_and_after(loss, young)
    assert before[AWARD].tolist() == after[AWARD].tolist() == [3_000, 300]


def test_a_reduction_simulated_on_both_sides_still_follows_the_reform():
    # Two pensioners of 70 are in the pension-age scheme either way. Their
    # income of £19,446 is £557 over the applicable £18,889, and 20% of that
    # comes off the £3,000. A reform to that rate still counts.
    rate = "gov.local_authorities.england.council_tax_reduction.pensioners"
    before, after = before_and_after(
        couple(partner_age=70, pay=15_000),
        extra={f"{rate}.means_test.withdrawal_rate": {"2026-01-01.2026-12-31": 0.0}},
    )
    assert before[SUPPORTED].tolist() == after[SUPPORTED].tolist() == [True]
    assert before[AWARD] == pytest.approx([3_000 - 0.2 * 557], abs=0.01)
    assert after[AWARD] == [3_000]


def test_the_held_reduction_is_no_more_than_a_lower_bill():
    situation = built([couple(), couple()], 2026)
    changes = {
        f"{ALLOWANCE}.COUPLE_OLD": {"2026-01-01.2026-12-31": 696.97},
    }

    def halve_the_first_bill(simulation):
        simulation.set_input("council_tax", 2026, [1_500, 3_000])

    reform = Simulation(
        situation=situation,
        scenario=Scenario(
            parameter_changes=changes, simulation_modifier=halve_the_first_bill
        ),
    )
    assert reform.calculate(SUPPORTED, 2026).tolist() == [False, False]
    assert reform.calculate(AWARD, 2026).tolist() == [1_500, 3_000]


def test_a_simulation_built_from_a_dataset_keeps_it_too():
    # 2025-26: 12 x £628.10 - £5,200 - 55% x £4,500 is below nothing, and £30
    # more a month makes it £222.20.
    situation = built([couple(pay=4_500), couple(pay=0)], 2025)
    for table, name in (
        ("people", "person_id"),
        ("benunits", "benunit_id"),
        ("households", "household_id"),
    ):
        for number, entry in enumerate(situation[table].values()):
            entry[name] = {2025: number + 1}
    for number, home in enumerate(situation["households"].values()):
        home["household_weight"] = {2025: 1}
        for member in home["members"]:
            situation["people"][member]["person_household_id"] = {2025: number + 1}
            situation["people"][member]["person_benunit_id"] = {2025: number + 1}
    dataset = Simulation(situation=situation).dataset
    changes = {f"{ALLOWANCE}.COUPLE_OLD": {"2025-01-01.2025-12-31": 658.10}}
    before = Simulation(dataset=dataset)
    after = Simulation(dataset=dataset, scenario=Scenario(parameter_changes=changes))
    assert before.calculate(SUPPORTED, 2025).tolist() == [True, False]
    assert after.calculate(SUPPORTED, 2025).tolist() == [False, False]
    np.testing.assert_array_equal(
        before.calculate(AWARD, 2025), after.calculate(AWARD, 2025)
    )
    assert after.calculate(AWARD, 2025).tolist() == [3_000, 300]


# £30 a month more for the eldest child, for people with no children.
UNRELATED = {
    "gov.hmrc.child_benefit.amount.eldest": {"2026-01-01.2026-12-31": 30.0},
}
MORE_UNIVERSAL_CREDIT = {
    f"{ALLOWANCE}.COUPLE_OLD": {"2026-01-01.2026-12-31": 696.97},
}


def reformed(homes, changes, modifier=None):
    return Simulation(
        situation=built(homes, 2026),
        scenario=Scenario(parameter_changes=changes, simulation_modifier=modifier),
    )


def test_an_unrelated_reform_leaves_marginal_rates_and_gains_to_work_alone():
    # Each measures on other pay, which can move the claim by itself.
    from policyengine_uk.dynamics.participation import calculate_gain_to_work

    homes = [couple(pay=pay) for pay in (4_500, 5_000, 6_000)]
    reform = reformed(homes, UNRELATED)
    rates = [
        each.calculate("marginal_tax_rate", 2026) for each in (reform.baseline, reform)
    ]
    np.testing.assert_array_equal(*rates)
    gains = [
        calculate_gain_to_work(
            each, 2026, count_adults=2, impute_nonworker_wages=False
        )["gain_to_work"]
        for each in (reform.baseline, reform)
    ]
    np.testing.assert_array_equal(*gains)


def test_pay_set_later_counts_on_both_sides():
    reform = reformed([couple()], UNRELATED)
    assert reform.calculate(AWARD, 2026) == [3_000]
    # On £2,000 the award of Universal Credit is current law's own doing.
    reform.set_input("employment_income", 2026, [0, 2_000])
    assert reform.calculate(AWARD, 2026) == [300]


def joint_tenants(*families):
    """Families who share a rented home's bill, each with the couple's facts."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    everyone = []
    for i, home in enumerate(families):
        members = [f"person {i} {j}" for j in (0, 1)]
        for name, facts in zip(members, home["people"]):
            facts = {**facts}
            if i:
                facts.pop("is_household_head", None)
            situation["people"][name] = {k: {2026: v} for k, v in facts.items()}
        situation["benunits"][f"family {i}"] = {
            "members": members,
            "would_claim_uc": {2026: True},
            "liable_for_share_of_household_rent": {2026: True},
        }
        everyone += members
    home = {**families[0]["home"], "tenure_type": "RENT_PRIVATELY"}
    situation["households"]["home"] = {
        "members": everyone,
        **{k: {2026: v} for k, v in home.items()},
    }
    return situation


def test_joint_tenants_stay_within_a_lower_bill():
    def lower_the_bill(simulation):
        simulation.set_input("council_tax", 2026, [1_000])

    reform = Simulation(
        situation=joint_tenants(couple(), couple()),
        scenario=Scenario(
            parameter_changes=MORE_UNIVERSAL_CREDIT, simulation_modifier=lower_the_bill
        ),
    )
    assert reform.calculate(SUPPORTED, 2026).tolist() == [False, False]
    assert reform.calculate(AWARD, 2026).sum() <= 1_000


def test_a_held_report_gives_way_to_a_simulated_award_beside_it():
    # The first family's report of £3,000 is all of the bill. The reform moves
    # it into the simulated scheme, and gives the second family, too well off
    # before, a quarter of the bill: £750. That leaves £2,250.
    first = couple(pay=4_500)
    first["people"][0]["council_tax_benefit_reported"] = 3_000
    second = couple(partner_age=70, pay=60_000)
    second["people"][0]["council_tax_benefit_reported"] = 0
    pensioners = "gov.local_authorities.england.council_tax_reduction.pensioners"
    year = "2026-01-01.2026-12-31"
    situation = joint_tenants(first, second)
    reform = Simulation(
        situation=situation,
        scenario=Scenario(
            parameter_changes={
                f"{ALLOWANCE}.COUPLE_OLD": {year: 630.0},
                f"{pensioners}.means_test.withdrawal_rate": {year: 0.0},
            }
        ),
    )
    before = reform.baseline.calculate(AWARD, 2026).tolist()
    after = reform.calculate(AWARD, 2026).tolist()
    assert before == [3_000, 0]
    assert after[1] > 0
    assert sum(after) == pytest.approx(3_000)


def test_a_reformed_health_element_is_not_an_input():
    # £475 a month for a protected claimant gives £381.26 of Universal Credit,
    # which ends the pension-age claim.
    home = couple(pay=16_500)
    home["people"][0]["basic_state_pension"] = 9_400
    home["people"][1]["uc_limited_capability_for_WRA"] = True
    element = "gov.dwp.universal_credit.rebalancing.protected_health_element"
    reform = reformed([home], {element: {"2026-01-01.2026-12-31": 475.0}})
    assert reform.calculate("universal_credit", 2026) == pytest.approx(
        [381.26], abs=0.01
    )
    assert reform.calculate(SUPPORTED, 2026).tolist() == [False]
    before = reform.baseline.calculate(AWARD, 2026)
    assert before[0] > 300
    assert reform.calculate(AWARD, 2026) == before


def drawn_couple(draw, entered=None):
    """A dataset of one couple, 70 and 60, whose younger member has limited
    capability, with this draw for who is a new claimant of the element, and
    whether they are one where that is entered."""
    people = {
        "person_id": [1, 2],
        "person_benunit_id": [1, 1],
        "person_household_id": [1, 1],
        "benunit_id": [1, 1],
        "household_id": [1, 1],
        "household_weight": [1.0, 1.0],
        "age": [70, 60],
        "basic_state_pension": [9_400.0, 0.0],
        "employment_income": [0.0, 14_000.0],
        "is_claimant_or_partner": [True, True],
        "uc_limited_capability_for_WRA": [False, True],
        "council_tax": [3_000.0, 3_000.0],
        "council_tax_benefit_reported": [300.0, 0.0],
        "uc_new_claimant_health_element_draw": [draw, draw],
    }
    if entered is not None:
        people[NEW_CLAIMANT] = [entered, entered]
    return pd.DataFrame({f"{name}__2026": values for name, values in people.items()})


def reform_of_the_share(share):
    path = "gov.dwp.universal_credit.rebalancing.new_claimant_share"
    return {path: {"2026-01-01.2026-12-31": share}}


@pytest.mark.parametrize(
    "view",
    [
        lambda reform: reform,
        lambda reform: reform.clone(),
        lambda reform: reform.get_branch("view"),
        lambda reform: reform.subsample(1),
    ],
    ids=["itself", "clone", "branch", "subsample"],
)
def test_a_new_claimant_drawn_at_the_reforms_share_is_not_an_input(view):
    # The model draws who is a new claimant when it builds each simulation. With
    # a share of nil the couple get the protected element, and so Universal
    # Credit, which ends the pension-age claim. Its reduction stays.
    built_reform = Simulation(
        dataset=drawn_couple(0.0), reform=reform_of_the_share(0.0)
    )
    baseline = built_reform.baseline
    reform = view(built_reform)
    assert baseline.calculate(NEW_CLAIMANT, 2026).tolist() == [True]
    assert reform.calculate(NEW_CLAIMANT, 2026).tolist() == [False]
    assert baseline.calculate(SUPPORTED, 2026).tolist() == [True]
    assert reform.calculate(SUPPORTED, 2026).tolist() == [False]
    before = baseline.calculate(AWARD, 2026)
    assert before[0] > 300
    assert reform.calculate(AWARD, 2026) == before
    more_credit = reform.calculate("universal_credit", 2026)
    assert more_credit[0] > 0 == baseline.calculate("universal_credit", 2026)[0]
    gain = reform.calculate(NET_INCOME, 2026) - baseline.calculate(NET_INCOME, 2026)
    assert gain == pytest.approx(more_credit, abs=0.01)


@pytest.mark.parametrize("draw, entered", [(0.0, False), (0.9, True)])
def test_a_new_claimant_entered_later_is_an_input(draw, entered):
    # An unrelated reform leaves the couple with the reduction that current law
    # gives once the same status is entered there.
    simulations = [
        Simulation(dataset=drawn_couple(draw)),
        Simulation(
            dataset=drawn_couple(draw), scenario=Scenario(parameter_changes=UNRELATED)
        ),
    ]
    for simulation in simulations:
        assert simulation.calculate(NEW_CLAIMANT, 2026).tolist() == [not entered]
        simulation.set_input(NEW_CLAIMANT, 2026, [entered])
    plain, reform = (each.calculate(AWARD, 2026).tolist() for each in simulations)
    assert (plain[0] > 300) == entered
    assert reform == plain


def entered_at_the_start_and_later(draw, entered):
    """The couple under a reform that sets the share of new claimants to 50%,
    with a status given at the start, and with it entered once built."""
    return [
        Simulation(dataset=dataset, reform=reform_of_the_share(0.5))
        for dataset in (drawn_couple(draw, entered), drawn_couple(draw))
    ]


@pytest.mark.parametrize("branch", [False, True], ids=["itself", "branch"])
@pytest.mark.parametrize("draw, entered", [(0.0, False), (0.9, True), (0.3, False)])
def test_a_status_entered_later_counts_when_a_reform_changes_the_share(
    draw, entered, branch
):
    # Neither the reform's 50% nor, for a draw of 0.0 or 0.9, current law's 11%
    # draws the status entered (#3784).
    at_the_start, later = entered_at_the_start_and_later(draw, entered)
    assert later.calculate(NEW_CLAIMANT, 2026).tolist() == [not entered]
    if branch:
        later = later.get_branch("entered")
    later.set_input(NEW_CLAIMANT, 2026, [entered])
    for name in (NEW_CLAIMANT, *OUTPUTS):
        assert later.calculate(name, 2026) == at_the_start.calculate(name, 2026), name
    assert (later.calculate(AWARD, 2026)[0] > 300) == entered


def test_an_entry_equal_to_the_draw_counts_when_a_reform_changes_the_share():
    # A draw of 0.3 makes the couple new claimants at 50%, not at 11%.
    at_the_start, later = entered_at_the_start_and_later(0.3, True)
    drawn = later.clone()
    later.set_input(NEW_CLAIMANT, 2026, drawn.calculate(NEW_CLAIMANT, 2026))
    for name in (NEW_CLAIMANT, *OUTPUTS):
        assert later.calculate(name, 2026) == at_the_start.calculate(name, 2026), name
    assert later.calculate(AWARD, 2026)[0] > 300
    assert drawn.calculate(AWARD, 2026).tolist() == [300]


@pytest.mark.parametrize("given", [False, True])
def test_a_status_given_at_the_start_counts_when_a_reform_changes_the_share(given):
    simulation = Simulation(
        dataset=drawn_couple(0.3, given), reform=reform_of_the_share(0.5)
    )
    for each in (simulation, simulation.baseline):
        assert each.calculate(NEW_CLAIMANT, 2026).tolist() == [given]
        assert (each.calculate(AWARD, 2026)[0] > 300) == given


def test_exports_samples_and_copies_keep_each_familys_drawn_status():
    # Data without a stored draw takes a seeded one in the order of its rows, so
    # drawing again from fewer rows, or at another share, would change it.
    families = 60
    people = {name: np.arange(1, families + 1) for name in ID_COLUMNS}
    people |= {
        "household_weight": np.ones(families),
        "age": np.full(families, 40),
        "region": np.full(families, "LONDON"),
        "tenure_type": np.full(families, "OWNED_OUTRIGHT"),
        "rent": np.zeros(families),
        "council_tax": np.zeros(families),
    }
    data = pd.DataFrame({f"{name}__2026": values for name, values in people.items()})
    simulation = Simulation(dataset=data, reform=reform_of_the_share(0.5))

    def statuses(each):
        return dict(
            zip(
                each.calculate("benunit_id", 2026).tolist(),
                each.calculate(NEW_CLAIMANT, 2026).tolist(),
            )
        )

    drawn = statuses(simulation)
    assert 0 < sum(drawn.values()) < families
    exported = simulation.to_input_dataframe()
    kept = {
        "copy": simulation.clone(),
        "sample": simulation.clone().subsample(20),
        "dataset": Simulation(
            dataset=UKSingleYearDataset.from_simulation(simulation.clone(), 2026)
        ),
        "last rows of the export": Simulation(dataset=exported.tail(20)),
    }
    for name, each in kept.items():
        found = statuses(each)
        assert found == {family: drawn[family] for family in found}, name


@pytest.mark.parametrize("read_first", [True, False])
def test_an_entered_value_counts_even_where_current_law_calculated_it(read_first):
    reform = reformed([couple(), couple(pay=4_500)], UNRELATED)
    plain = Simulation(situation=built([couple(), couple(pay=4_500)], 2026))
    if read_first:
        reform.baseline.calculate("household_net_income", 2026)
    for each in (plain, reform):
        entitled = np.asarray(each.calculate("is_uc_entitled", 2026))
        each.set_input("is_uc_entitled", 2026, entitled)
        each.set_input("employment_income", 2026, [0, 2_000, 0, 9_000])
    assert plain.calculate(AWARD, 2026).tolist() == [3_000, 300]
    assert reform.calculate(AWARD, 2026).tolist() == [3_000, 300]


def test_marginal_rates_after_a_labour_supply_response_are_the_taper():
    homes = [couple(pay=5_150), couple(pay=5_400)]
    for home in homes:
        home["people"][1]["hours_worked"] = 1_000
    payment = "gov.dwp.winter_fuel_payment.amount"
    simulation = "gov.simulation"
    values = {
        f"{simulation}.labour_supply_responses.income_elasticity": -0.5,
        f"{simulation}.marginal_tax_rate_delta": 100.0,
        f"{payment}.lower": 2_500.0,
        f"{payment}.higher": 2_500.0,
    }
    reform = reformed(
        homes, {name: {"2026-01-01.2026-12-31": v} for name, v in values.items()}
    )
    # The bigger payment cuts pay enough to bring them on to Universal Credit,
    # which falls by 55p in the pound.
    assert (reform.calculate("universal_credit", 2026) > 55).all()
    rates = reform.calculate("marginal_tax_rate", 2026)
    assert rates == pytest.approx([0.55] * 4, abs=0.01)
