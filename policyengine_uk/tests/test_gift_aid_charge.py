"""Donors whose tax is less than the tax reclaimed on their gifts (#3587).

ITA 2007 s. 414(2)(a) treats a gift as made after basic rate tax, 25p for each
£1 given. Sections 423 and 424 bring the donor's income tax and capital gains
tax up to that amount, and s. 425 leaves out the Step 7 charges.
"""

import numpy as np
import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import Variable

WAGES, GIFT, GAINS = "employment_income", "gift_aid", "capital_gains"
NATIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def simulate(year, households, region="LONDON", reform=None, married=False):
    people, benunits, homes = {}, {}, {}
    for h, members in enumerate(households):
        names = [f"p{h}_{i}" for i in range(len(members))]
        for name, facts in zip(names, members):
            people[name] = {
                "age": {year: 45},
                **{fact: {year: value} for fact, value in facts.items()},
            }
        benunits[f"b{h}"] = {
            "members": names,
            "is_married": {year: married and len(members) == 2},
        }
        homes[f"h{h}"] = {"members": names, "region": {year: region}}
    return Simulation(
        situation=dict(people=people, benunits=benunits, households=homes),
        reform=reform,
    )


def values(sim, variable, year=2026):
    return np.asarray(sim.calculate(variable, year), dtype=float)


def test_a_donor_pays_what_their_tax_does_not_cover():
    """Gifts of £1,000 are treated as made after £250 of tax. Tax on wages is
    nil at £12,570, £200 at £13,570, £250 at £13,820 and £3,486 at £30,000."""
    wages = [0, 12_570, 13_570, 13_820, 30_000]
    sim = simulate(2026, [[{WAGES: w, GIFT: 1_000}] for w in wages])
    assert values(sim, "gift_aid_charge") == pytest.approx(
        [250, 250, 50, 0, 0], abs=0.01
    )
    assert values(sim, "income_tax") == pytest.approx(
        [250, 250, 250, 250, 3_486], abs=0.01
    )


@pytest.mark.parametrize("region", NATIONS)
@pytest.mark.parametrize(
    "year, allowance", [(2015, 10_600), (2017, 11_500), (2021, 12_570), (2027, 12_570)]
)
def test_every_nation_and_year(year, allowance, region):
    """£1,000 of taxable wages bears £200, or £190 at the Scottish starter rate
    from 2018-19, and gifts of £2,000 are treated as after £500."""
    sim = simulate(
        year, [[{WAGES: allowance + 1_000, GIFT: gift}] for gift in (0, 2_000)], region
    )
    tax = 190 if region == "SCOTLAND" and year >= 2018 else 200
    assert values(sim, "income_tax", year) == pytest.approx([tax, 500], abs=0.01)


def test_negative_cgt_cannot_charge_a_non_donor():
    child = {"age": 24, "capital_gains_tax": -100}
    for homes in ([[child]], [[child], [{GIFT: 1_000}]]):
        sim = simulate(2026, homes, "NORTHERN_IRELAND")
        assert values(sim, "income_tax")[0] == 0


def test_actual_cgt_on_either_side_of_30_october_2024():
    # FA 2025 s. 7. £10,000 taxable at 10% or 18%, £1,800 reclaimed.
    sim = simulate(
        2024,
        [
            [{GAINS: 13_000, GIFT: 7_200, "capital_gains_tax": tax}]
            for tax in (1_000, 1_800)
        ],
        "WALES",
    )
    assert values(sim, "income_tax", 2024) == pytest.approx([800, 0])


@pytest.mark.parametrize(
    "gift,expected", [(0.40, [0.10, 251.80]), (1.20, [252, 0]), (1_008, [252, 0])]
)
def test_elect_only_if_the_couple_saves_after_gift_aid(gift, expected):
    # A £252 saving costs £251.80. Losing more than 20p defeats the election.
    sim = simulate(2026, [[{WAGES: 13_830, GIFT: gift}, {WAGES: 12_569}]], married=True)
    assert values(sim, "income_tax") == pytest.approx(expected, abs=0.01)


def branches_made(monkeypatch, sim, variable="income_tax", year=2026):
    """Each branch of ``sim`` made while ``variable`` is calculated, by name. It
    leaves out those the means tests make to see the household without its
    earnings, where no tax covers a gift, and branches of the baseline."""
    made = []
    original = Simulation.get_branch

    def record(self, name, *args, **kwargs):
        branch = original(self, name, *args, **kwargs)
        ancestors = [self]
        while getattr(ancestors[-1], "parent_branch", None) is not None:
            ancestors.append(ancestors[-1].parent_branch)
        names = {ancestor.branch_name.rstrip("_") for ancestor in ancestors}
        if ancestors[-1] is sim and "means_test_adjusted_inputs" not in names:
            made.append((name.rstrip("_"), branch))
        return branch

    with monkeypatch.context() as patch:
        patch.setattr(Simulation, "get_branch", record)
        values(sim, variable, year)
    return made


LANDLORD = dict(
    property_income=3_000, property_rental_income=3_000, property_finance_costs=2_000
)


@pytest.mark.parametrize("contribution", [0, 500])
def test_a_covered_gift_costs_the_comparisons_no_branch(monkeypatch, contribution):
    """Two landlords weigh the property allowance and three couples the Marriage
    Allowance. In two of the homes somebody gives £100. Their tax covers it, and
    the comparisons see that without another branch."""

    def names(gift):
        donor = {GIFT: gift, "personal_pension_contributions": contribution}
        homes = [
            [{**LANDLORD, **donor, WAGES: 20_000}, {WAGES: 5_000, GIFT: 0}],
            [{**donor, WAGES: 30_000}, {WAGES: 9_000}],
            [{**LANDLORD, WAGES: 20_000}, {WAGES: 5_000}],
        ]
        made = branches_made(monkeypatch, simulate(2026, homes, married=True))
        return [name for name, _ in made]

    without = names(0)
    assert "property_allowance_used" in without
    assert "marriage_allowance_first_elects" in without
    assert names(100) == without


def test_the_tax_without_relief_is_worked_out_only_where_a_choice_needs_it(
    monkeypatch,
):
    """Both donors' tax falls short, and each pays into a pension at source. So
    their tax is worked out again: once for the charge itself, and once on each
    route for the landlord. The other donor has no choice to weigh, and no spouse
    here gains from the Marriage Allowance. Core keeps removed branches until the
    calculation ends, so they must hold no arrays."""
    donor = {WAGES: 9_000, GIFT: 1_000, "personal_pension_contributions": 400}
    homes = [[{**LANDLORD, **donor}, {WAGES: 9_000}], [donor, {WAGES: 9_000}]]
    sim = simulate(2026, homes, married=True)
    made = branches_made(monkeypatch, sim)
    names = [name for name, _ in made]
    assert "marriage_allowance_first_elects" in names
    assert names.count("without_relief_at_source") == 3
    assert "compared_donors" not in names
    for name, branch in made:
        if name.startswith(("property_allowance_", "without_relief")):
            held = [p._holders for p in branch.populations.values()]
            assert not any(held), name


def test_a_supplied_charge_is_compared_as_it_is():
    """A supplied charge takes the place of the formula in the comparisons too."""
    couple = [{WAGES: 13_830, GIFT: 1, "gift_aid_charge": 5}, {WAGES: 12_569}]
    sim = simulate(2026, [couple], married=True)
    # The same £252 saving for £251.80 as above, and the £5 whichever they choose.
    assert values(sim, "income_tax") == pytest.approx([5, 251.80], abs=0.01)


class NoCharge(Reform):
    """Turns the charge off through ``gov.abolitions``."""

    def apply(self):
        data = {"gift_aid_charge": {"values": {"2010-01-01": True}}}
        node = ParameterNode("gov.abolitions", data=data)
        self.parameters.gov.add_child("abolitions", node)


def test_a_charge_that_a_reform_switches_off_decides_no_choice():
    # Without the charge the couple elects: 20% of £1,260 off the first tax
    # bill, 20% of £1,259 on the second.
    couple = [{WAGES: 13_830, GIFT: 1_008}, {WAGES: 12_569}]
    sim = simulate(2026, [couple], married=True, reform=NoCharge)
    assert values(sim, "income_tax") == pytest.approx([0, 251.80], abs=0.01)


def test_a_switched_off_charge_leaves_a_landlords_choice_alone():
    # The spouse's gift decides nothing once the charge is off.
    landlord = {**LANDLORD, "property_finance_costs": 2_600, WAGES: 11_000}

    def net_income(gift):
        couple = [landlord, {WAGES: 13_500, GIFT: gift}]
        sim = simulate(2026, [couple], married=True, reform=NoCharge)
        return values(sim, "household_net_income")

    assert net_income(700) == pytest.approx(net_income(0), abs=0.01)


def test_a_supplied_gross_gift_counts_beside_another_donor():
    # The first spouse's gross gift of £1,260 is supplied without a gift. An
    # election would save 20p and cost them a charge of £252. The other spouse pays
    # no tax and owes 25p for the £1 gift.
    couple = [
        {WAGES: 13_830, GIFT: 0, "gift_aid_grossed_up": 1_260},
        {WAGES: 12_569, GIFT: 1, "gift_aid_grossed_up": 1.25},
    ]
    sim = simulate(2026, [couple], married=True)
    assert values(sim, "income_tax") == pytest.approx([252, 0.25], abs=0.01)


@pytest.mark.parametrize(
    "gross, expected",
    # The election saves 20p. It costs a charge of 20% of the gross gift: 19p, then
    # 21p, then £252.
    [(0.95, [0.19, 251.80]), (1.05, [252, 0]), (1_260, [252, 0])],
)
def test_a_couple_weighs_a_gift_entered_only_as_its_gross_amount(gross, expected):
    couple = [{WAGES: 13_830, "gift_aid_grossed_up": gross}, {WAGES: 12_569}]
    sim = simulate(2026, [couple], married=True)
    assert values(sim, "income_tax") == pytest.approx(expected, abs=0.004)


@pytest.mark.parametrize("gift", [{GIFT: 800}, {"gift_aid_grossed_up": 1_000}])
def test_a_landlords_couple_weighs_a_gross_gift_too(gift):
    # Rent of £3,000 with £1,600 of finance costs beside wages of £11,000: £1,430 is
    # taxed at 20%, and the relief covers all £286. The spouse's £286 covers the
    # £200 reclaimed. Any transfer of allowance costs £418 with the charge.
    landlord = {**LANDLORD, "property_finance_costs": 1_600, WAGES: 11_000}
    sim = simulate(2026, [[landlord, {WAGES: 14_000, **gift}]], married=True)
    assert values(sim, "income_tax") == pytest.approx([0, 286], abs=0.01)


class ScottishCharge(Reform):
    """Keeps the charge's formula, for Scottish taxpayers only."""

    def apply(self):
        class gift_aid_charge(Variable):
            defined_for = "pays_scottish_income_tax"

        self.update_variable(gift_aid_charge)


@pytest.mark.parametrize("first", ["income_tax", "gift_aid_charge"])
@pytest.mark.parametrize(
    "region, expected", [("LONDON", [0, 251.80]), ("SCOTLAND", [252, 0])]
)
def test_the_choice_follows_a_reform_of_who_pays_the_charge(first, region, expected):
    # In Scotland £13,830 bears 19%, £239.40. The election would take that away
    # and add 19% of £1,259, £239.21, and the gift needs £252 either way.
    couple = [{WAGES: 13_830, GIFT: 1_008}, {WAGES: 12_569}]
    sim = simulate(2026, [couple], region, married=True, reform=ScottishCharge)
    values(sim, first)
    assert values(sim, "income_tax") == pytest.approx(expected, abs=0.01)


def test_uk_dividend_credit_only_affects_gift_aid_before_abolition():
    # 10% of gross covers gifts of 40% of gross through 5 April 2016.
    sim = simulate(
        2015,
        [
            [{WAGES: 10_600, "dividend_income": d, GIFT: g}]
            for d, g in [
                (5_000, 2_000),
                (10_000, 4_000),
                (30_000, 12_000),
                (5_000, 2_400),
            ]
        ],
        "NORTHERN_IRELAND",
    )
    assert values(sim, "gift_aid_charge", 2015) == pytest.approx(
        # £2,400 / 4 less £5,000 / 9. The first three gifts are covered.
        [0, 0, 0, 44.44],
        abs=0.01,
    )
    # Gift Aid extends the basic band, so the credit covers all dividend tax.
    assert values(sim, "income_tax", 2015) == pytest.approx([0, 0, 0, 44.44], abs=0.01)
    # The new £5,000 nil-rate band provides no tax credit.
    sim = simulate(
        2016,
        [[{WAGES: 11_000, "dividend_income": 5_000, GIFT: 2_000}]],
        "NORTHERN_IRELAND",
    )
    assert values(sim, "income_tax", 2016) == pytest.approx([500])


def test_non_donor_in_a_separate_benefit_unit():
    sim = Simulation(
        situation=dict(
            people={
                "parent": {"age": {2026: 50}, GIFT: {2026: 1_000}},
                "adult": {"age": {2026: 24}, "capital_gains_tax": {2026: -100}},
            },
            benunits={name: {"members": [name]} for name in ("parent", "adult")},
            households={
                "home": {
                    "members": ["parent", "adult"],
                    "region": {2026: "NORTHERN_IRELAND"},
                }
            },
        )
    )
    assert values(sim, "income_tax") == pytest.approx([250, 0])


def test_uc_deducts_reported_tax_on_employment_after_allowance_restriction():
    # UC Regulations 55(5)(b) and 22. Assume payroll collects all the
    # tax arising on wages, up to 20% of £12,570, and no residual charge.
    gifts = [0, 1_000, 3_000, 10_056, 12_000]
    sim = simulate(
        2026,
        [
            [
                {
                    "age": 40,
                    WAGES: 12_570,
                    GIFT: gift,
                    "employment_income_tax_paid": min(gift / 4, 2_514),
                },
                {"age": 6},
            ]
            for gift in gifts
        ],
    )
    uc = values(sim, "universal_credit")
    assert uc - uc[0] == pytest.approx(
        [0, 137.50, 412.50, 1_382.70, 1_382.70], abs=0.01
    )


def test_capital_gains_tax_counts():
    """Gains of £4,000 less the £3,000 exemption bear 18%, £180. With no other
    tax the donor of £1,000 owes £70 more, and with £10,000 of gains nothing."""
    sim = simulate(
        2026, [[{GAINS: gains, GIFT: 1_000}] for gains in (0, 4_000, 10_000)]
    )
    assert values(sim, "capital_gains_tax") == pytest.approx([0, 180, 1_260], abs=0.01)
    assert values(sim, "gift_aid_charge") == pytest.approx([250, 70, 0], abs=0.01)


def test_relief_at_source_is_not_a_cut_in_the_donors_tax():
    """Wages of £20,000 bear £1,486. A personal pension contribution of £5,000
    keeps back £1,000 at source, which leaves £486 in the model. Gifts of £4,000
    are treated as after £1,000, which £1,486 covers. A net pay contribution
    does cut the donor's tax to £486 and leaves £514."""
    person = {WAGES: 20_000, GIFT: 4_000}
    sim = simulate(
        2026,
        [
            [{**person, "personal_pension_contributions": 5_000}],
            [{**person, "employee_pension_contributions": 5_000}],
        ],
    )
    assert values(sim, "gift_aid_charge") == pytest.approx([0, 514], abs=0.01)


RELIEVED = "personal_pension_contributions"


@pytest.mark.parametrize(
    "year, region, person, charge",
    [
        # £4,000 of rent bears £960 at 24%, more than the £875 on the gift.
        (2027, "LONDON", {"property_income": 4_000, GIFT: 3_500}, 0),
        # £500 of dividends bear nothing and £5,000 at 10.75% £537.50, of £625.
        (2026, "LONDON", {"dividend_income": 5_500, GIFT: 2_500}, 87.5),
        # £5,000 of interest is in the starting rate band and £1,000 in the
        # savings allowance, so no tax covers £625.
        (2026, "LONDON", {"savings_interest_income": 6_000, GIFT: 2_500}, 625),
        # No tax without the contribution or with it.
        (2026, "LONDON", {GIFT: 2_500}, 625),
    ],
)
def test_the_contribution_stays_in_income_for_the_comparison(
    year, region, person, charge
):
    """Wages of £12,570 and a £5,000 personal pension contribution."""
    donor = {WAGES: 12_570, RELIEVED: 5_000, "uses_property_allowance": False, **person}
    sim = simulate(year, [[donor]], region)
    assert values(sim, "gift_aid_charge", year) == pytest.approx([charge], abs=0.01)


def test_relief_at_source_on_starting_rates():
    """London: wages of £17,570 use the starting rate band, so £20,000 of the
    £21,000 of interest bears 20%, £4,000, with £1,000 on wages: £5,000, all that
    £20,000 of gifts need. Scotland: £1,000 of wages bears 19%, £190 of £250."""
    london = {WAGES: 17_570, "savings_interest_income": 21_000, GIFT: 20_000}
    sim = simulate(2026, [[{**london, RELIEVED: 4_000}]])
    assert values(sim, "gift_aid_charge") == pytest.approx([0], abs=0.01)
    scot = {WAGES: 13_570, GIFT: 1_000, RELIEVED: 1_000}
    sim = simulate(2026, [[scot]], "SCOTLAND")
    assert values(sim, "gift_aid_charge") == pytest.approx([60], abs=0.01)


@pytest.mark.parametrize("year", [2018, 2026, 2027])
@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_drawn_savers_owe_what_their_twin_without_a_pension_owes(year, region):
    """200 donors with incomes under the taper, where the contribution doesn't
    move the Personal Allowance, some of them with a partner."""
    rng = np.random.default_rng(year)
    names = [WAGES, "property_income", "savings_interest_income", "dividend_income"]
    people = [
        {
            **{
                name: round(float(rng.choice([0, 1]) * rng.uniform(0, 20_000)), 2)
                for name in names
            },
            GIFT: round(float(rng.uniform(0, 12_000)), 2),
            "uses_property_allowance": False,
        }
        for _ in range(200)
    ]
    partner = {WAGES: 9_000}

    def homes(contribution):
        return [
            [{**person, RELIEVED: contribution}] + [partner] * (i % 2)
            for i, person in enumerate(people)
        ]

    saver, twin = (
        values(simulate(year, homes(paid), region), "gift_aid_charge", year)
        for paid in (3_600, 0)
    )
    assert saver == pytest.approx(twin, abs=0.02)
    assert 20 < (saver > 0).sum() < 200


def test_other_tax_credits_and_child_benefit_charge_do_not_count():
    """Foreign tax relief doesn't lead to a charge (s. 425(4)). Nor does a Step
    7 charge cover one: the High Income Child Benefit Charge needs far more
    income than any donor here has, so supply it."""
    sim = simulate(
        2026,
        [
            [{WAGES: 30_000, GIFT: 1_000, "other_tax_credits": 3_400}],
            [{WAGES: 12_570, GIFT: 1_000, "CB_HITC": 400}],
        ],
    )
    assert values(sim, "gift_aid_charge") == pytest.approx([0, 250], abs=0.01)
    assert values(sim, "income_tax") == pytest.approx([86, 650], abs=0.01)


def test_a_partner_or_neighbour_does_not_cover_the_gift():
    donor, earner = {GIFT: 1_000}, {WAGES: 30_000}
    sim = simulate(2026, [[donor, earner], [donor], [earner], [{GIFT: -1_000}]])
    assert values(sim, "gift_aid_charge") == pytest.approx([250, 0, 250, 0, 0])


def test_marriage_allowance_reduces_the_tax_that_covers_a_gift():
    """The recipient's £200 on wages of £13,570 goes to nil with the reduction,
    so all £250 is owed."""
    sim = simulate(2026, [[{WAGES: 13_570, GIFT: 1_000}, {}]], married=True)
    assert values(sim, "income_tax")[0] == pytest.approx(250, abs=0.01)


def test_means_tests_ignore_the_charge():
    sims = [
        simulate(2026, [[{WAGES: 9_000, "age": 45, GIFT: gift}]]) for gift in (0, 1_000)
    ]
    for variable in (
        "income_tax_before_winter_fuel_payment_charge",
        "legacy_means_test_deducted_income_tax",
        "universal_credit",
        "housing_benefit",
    ):
        a, b = (values(sim, variable) for sim in sims)
        assert a == pytest.approx(b), variable
    net = [values(sim, "household_net_income") for sim in sims]
    assert net[0] - net[1] == pytest.approx([250], abs=0.02)


def test_drawn_donors_reach_the_tax_treated_as_deducted():
    """300 people: the two taxes are never less than 25p for each £1 given, and
    nobody whose tax covers it pays more."""
    rng = np.random.default_rng(3587)
    people = [
        {
            WAGES: round(float(rng.uniform(0, 25_000)), 2),
            "dividend_income": round(float(rng.uniform(0, 5_000)), 2),
            GAINS: round(float(rng.choice([0, 1]) * rng.uniform(0, 10_000)), 2),
            GIFT: round(float(rng.choice([0, 1]) * rng.uniform(0, 8_000)), 2),
        }
        for _ in range(300)
    ]
    sim = simulate(2026, [[person] for person in people])
    owed = np.array([person[GIFT] for person in people]) * 0.25
    before = values(sim, "income_tax_before_winter_fuel_payment_charge") + values(
        sim, "capital_gains_tax"
    )
    after = values(sim, "income_tax") + values(sim, "capital_gains_tax")
    assert after == pytest.approx(np.maximum(before, owed), abs=0.01)


def test_a_reform_of_the_basic_rate_moves_the_charge():
    """At a 25% basic rate a £900 gift is £1,200 before tax of £300."""
    reform = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2027-12-31": 0.25}}
    sim = simulate(2026, [[{WAGES: 12_570, GIFT: 900}]], reform=reform)
    assert values(sim, "gift_aid_charge") == pytest.approx([300], abs=0.01)


def landlord_homes(scotland, london, reform):
    people, units, homes = {}, {}, {}

    def add(name, age, **facts):
        people[name] = {
            key: {2026: value} for key, value in dict(age=age, **facts).items()
        }

    def couple(region, a, b):
        units[region] = {"members": [a, b], "is_married": {2026: True}}
        homes[region] = {"members": [a, b], "region": {2026: region}}

    if scotland:
        add(
            "parent",
            50,
            property_income=300.54,
            property_rental_income=300.54,
            property_finance_costs=3566.44,
            gift_aid=21.31,
        )
        add("partner", 51)
        add(
            "child", 24, employment_income=50270, capital_gains_before_response=25068.29
        )
        couple("SCOTLAND", "parent", "partner")
        units["adult"] = {"members": ["child"]}
        homes["SCOTLAND"]["members"].append("child")
    if london:
        add(
            "owner",
            71,
            property_income=898.79,
            property_rental_income=898.79,
            property_finance_costs=646.94,
            gift_aid=900,
        )
        add("saver", 70, personal_pension_contributions=391.87, gift_aid=600)
        couple("LONDON", "owner", "saver")
    return Simulation(
        situation=dict(people=people, benunits=units, households=homes), reform=reform
    )


BASIC_RATE = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.25}}


@pytest.mark.parametrize(
    "scotland,london", [(True, True), (True, False), (False, True)]
)
@pytest.mark.parametrize("reform", [None, BASIC_RATE])
def test_landlord_gifts_with_gains_in_another_benefit_unit(
    monkeypatch, scotland, london, reform
):
    # The landlords and saver have no qualifying tax. At 25% the
    # reclaim is one third of the gift, otherwise one quarter.
    sim = landlord_homes(scotland, london, reform)
    # A marginal-rate measurement inside either choice would start it again.
    from policyengine_uk.utils import capital_gains

    measure = capital_gains.measure_mtr

    def check_measurement(simulation, *args, **kwargs):
        assert not simulation.branch_name.startswith(
            ("marriage_allowance_", "property_allowance_")
        )
        return measure(simulation, *args, **kwargs)

    monkeypatch.setattr(capital_gains, "measure_mtr", check_measurement)
    tax = values(sim, "income_tax")
    divisor = 3 if reform else 4
    if scotland:
        assert tax[:2] == pytest.approx([21.31 / divisor, 0], abs=0.01)
        assert tax[2] > 0
    if london:
        assert tax[-2:] == pytest.approx([900 / divisor, 600 / divisor], abs=0.01)


def three_homes(reform):
    """A Welsh couple aged 60 and 70 on income-related ESA; a London trader on
    Universal Credit who gives £1,000, with two families lodging; and a Scottish
    couple with £20,000 of gains."""
    reported = {"esa": "esa_income_reported", "pension": "state_pension_reported"}
    people = {
        "esa": {"age": 60, reported["esa"]: 5_000, "pip_dl_category": "ENHANCED"},
        "older": {"age": 70, reported["pension"]: 5_000},
        "trader": {
            "age": 40,
            "self_employment_income": 12_570,
            GIFT: 1_000,
            "personal_pension_contributions": 300,
        },
        "landlord": {
            "age": 39,
            "property_income": 3_000,
            "property_rental_income": 3_000,
            "property_finance_costs": 2_000,
            GIFT: 600,
        },
        "baby": {"age": 1},
        "lodger": {"age": 45, WAGES: 9_000},
        "pensioner": {"age": 72, reported["pension"]: 8_000},
        "seller": {
            "age": 50,
            WAGES: 30_000,
            "capital_gains_before_response": 20_000,
            "self_employment_income": -1_000,
        },
        "carer": {"age": 49, "care_hours": 40, "carers_allowance_reported": 4_000},
        "pupil": {"age": 18, "current_education": "UPPER_SECONDARY"},
    }
    units = {
        "mixed_age": (["esa", "older"], True, False),
        "family": (["trader", "landlord", "baby"], True, True),
        "lodger": (["lodger"], False, True),
        "pensioner": (["pensioner"], False, False),
        "gains": (["seller", "carer", "pupil"], True, True),
    }
    homes = {
        "WALES": ["mixed_age"],
        "LONDON": ["family", "lodger", "pensioner"],
        "SCOTLAND": ["gains"],
    }
    # Give everyone each fact, so that no default replaces a blank.
    blank = {fact: 0 for facts in people.values() for fact in facts}
    blank |= {"pip_dl_category": "NONE", "current_education": "NOT_IN_EDUCATION"}
    return Simulation(
        situation=dict(
            people={
                name: {fact: {2025: value} for fact, value in (blank | facts).items()}
                for name, facts in people.items()
            },
            benunits={
                f"{name}_unit": {
                    "members": members,
                    "is_married": {2025: married},
                    "would_claim_uc": {2025: claims},
                }
                for name, (members, married, claims) in units.items()
            },
            households={
                region: {
                    "members": [name for unit in names for name in units[unit][0]],
                    "region": {2025: region},
                    "rent": {2025: 8_000},
                    "council_tax": {2025: 1_400},
                    "tenure_type": {2025: "RENT_FROM_COUNCIL"},
                }
                for region, names in homes.items()
            },
        ),
        reform=reform,
    )


@pytest.mark.parametrize("first", ["gov_balance", "tv_licence"])
def test_a_reform_does_not_nest_the_gains_response_in_the_means_tests(first):
    """The tax on trade in Universal Credit reads the charge, which reads capital
    gains tax. A reform measures how gains respond, so asking for either variable
    first reached Python's limit of 1,000 nested calls."""
    sim = three_homes({"gov.contrib.cec.state_pension_increase": -0.1})
    assert np.isfinite(values(sim, first, 2025)).all()
    # The trader's £250 and the landlord's £150 are not covered by any tax.
    charge = values(sim, "gift_aid_charge", 2025)
    assert charge == pytest.approx([0, 0, 250, 150, 0, 0, 0, 0, 0, 0], abs=0.01)
