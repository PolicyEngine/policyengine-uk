"""Tax on income exposed by ITA 2007 s. 423 counts in the means test."""

import pytest

from policyengine_uk import Simulation


def homes(year, region, donor, gift, partner=None, rent=0, child=False):
    people, units, households = {}, {}, {}
    for i, amount in enumerate((0, gift)):
        members = [dict(donor, gift_aid=amount)]
        if partner:
            members.append(partner)
        if child:
            members.append(dict(age=1))
        names = [f"p{i}_{j}" for j in range(len(members))]
        for name, facts in zip(names, members):
            people[name] = {k: {year: v} for k, v in facts.items()}
        units[f"b{i}"] = {
            "members": names,
            "is_married": {year: bool(partner)},
            "would_claim_housing_benefit": {year: donor["age"] == 72},
            "would_claim_uc": {year: donor["age"] == 40},
        }
        households[f"h{i}"] = {"members": names, "region": {year: region}}
        if rent:
            households[f"h{i}"].update(
                rent={year: rent},
                council_tax={year: 1500},
                tenure_type={year: "RENT_FROM_COUNCIL"},
            )
    return Simulation(
        situation=dict(people=people, benunits=units, households=households)
    )


@pytest.mark.parametrize(
    "year, region, state, private, partner, rent, gift",
    [
        (2026, "LONDON", 11000, 0, 0, 0, 100),
        (2026, "SCOTLAND", 11000, 0, 0, 0, 100),
        (2026, "WALES", 11000, 0, 0, 0, 1000),
        (2026, "LONDON", 11000, 0, 0, 0, 20),
        (2026, "LONDON", 7000, 5000, 0, 7000, 1000),
        (2026, "NORTH_WEST", 9000, 3560, 0, 6000, 1000),
        (2026, "LONDON", 9000, 0, 5000, 0, 400),
        (2016, "LONDON", 6000, 0, 0, 0, 200),
        (2020, "NORTHERN_IRELAND", 8000, 0, 0, 0, 200),
    ],
)
def test_pension_tax_disregard(year, region, state, private, partner, rent, gift):
    # SPC Regulations 2002 reg. 17(10)(a). The guarantee tops up net income.
    donor = dict(age=72, state_pension=state, private_pension_income=private)
    spouse = dict(age=71, state_pension=partner) if partner else None
    sim = homes(year, region, donor, gift, spouse, rent)
    tax = gift / 4
    deduction = sim.calculate("legacy_means_test_deducted_income_tax", year)
    assert deduction[:: 2 if partner else 1] == pytest.approx([0, tax], abs=0.01)
    before, after = sim.calculate("pension_credit", year)
    # £12,560 starts £184 above the £12,376 guarantee.
    excess = 184 if state + private == 12560 else 0
    guarantee = sim.calculate("guarantee_credit", year)
    assert guarantee[1] - guarantee[0] == pytest.approx(tax - excess, abs=0.01)
    # The 2020 pensioner reached pension age before April 2016. Savings
    # Credit falls by 60% of £50 (SPC Act s. 3, SPC Regulations reg. 7).
    savings_loss = 0.60 * tax if year == 2020 else 0
    savings = sim.calculate("savings_credit", year)
    assert savings[0] - savings[1] == pytest.approx(savings_loss, abs=0.01)
    assert after - before == pytest.approx(tax - excess - savings_loss, abs=0.01)
    if year == 2026 and state == 11000:
        assert after == pytest.approx(1376 + tax, abs=0.01)


@pytest.mark.parametrize(
    "year, region, profit, gift, child, taper",
    [
        (2026, "LONDON", 12570, 1000, True, 0.55),
        (2026, "SCOTLAND", 12570, 100, True, 0.55),
        (2020, "WALES", 12000, 400, True, 0.63),
        (2026, "NORTH_WEST", 9000, 200, False, 0.55),
    ],
)
def test_trade_tax_deducted_once(year, region, profit, gift, child, taper):
    # UC Regulations 2013 reg. 57(2) step 3. Tax comes off before tapering.
    donor = dict(age=40, self_employment_income=profit)
    sim = homes(year, region, donor, gift, child=child)
    tax = gift / 4
    for name in ("uc_income_tax_on_trade", "uc_income_tax_on_earnings"):
        assert sim.calculate(name, year)[:: 2 if child else 1] == pytest.approx(
            [0, tax], abs=0.01
        )
    before, after = sim.calculate("universal_credit", year)
    earnings = sim.calculate("uc_individual_earned_income_before_mif", year)
    assert earnings[0] - earnings[len(earnings) // 2] == pytest.approx(tax, abs=0.01)
    if child:
        assert after - before == pytest.approx(tax * taper, abs=0.01)
    else:
        # Reg. 62(2) replaces both £9,000 and £8,950 by the same floor.
        assert sim.calculate("uc_mif_applies", year).all()
        assert [before, after] == pytest.approx([0, 0], abs=0.01)
        donor["uc_is_in_startup_period"] = True
        startup = homes(year, region, donor, gift)
        before, after = startup.calculate("universal_credit", year)
        assert after - before == pytest.approx(tax * taper, abs=0.01)


@pytest.mark.parametrize("region, most", [("LONDON", 200), ("SCOTLAND", 190)])
def test_residual_charge_is_not_trade_tax(region, most):
    # £11,570 of wages leaves £1,000 of allowance against the trade. It bears 20%,
    # or 19% at the Scottish starter rate.
    wages = dict(age=40, employment_income=11570, self_employment_income=1000)
    # £2,000 receipts less £1,000 expenses leaves the full £1,000 taxable.
    trader = {**wages, "self_employment_gross_receipts": 2000}
    for gift in (4 * most - 0.04, 4 * most + 0.04):
        # With receipts assumed equal to profit, full trading relief leaves
        # no taxable profit (ITTOIA 2005 s. 783AF).
        for donor, limit in ((wages, 0), (trader, most)):
            sim = homes(2026, region, donor, round(gift, 2))
            assert sim.calculate("gift_aid_charge", 2026)[1] == pytest.approx(
                gift / 4, abs=0.004
            )
            for name in ("uc_income_tax_on_trade", "uc_income_tax_on_earnings"):
                assert sim.calculate(name, 2026)[1] == pytest.approx(
                    min(gift / 4, limit), abs=0.004
                )


DEDUCTED = "legacy_means_test_deducted_income_tax"
STATE, PRIVATE = "state_pension", "private_pension_income"
WAGES, PROFIT = "employment_income", "self_employment_income"


@pytest.mark.parametrize(
    "region, income, most",
    [
        # Only the income itself can be taxed: £1,000 at 20%, or at the Scottish
        # starter rate of 19%. Scotland taxes £3,967 at 19%, the next £1,033 at 20%.
        ("LONDON", {STATE: 1000}, 200),
        ("SCOTLAND", {STATE: 1000}, 190),
        ("SCOTLAND", {STATE: 5000}, 960.33),
        # At 72 tax on wages is disregarded as well.
        ("LONDON", {STATE: 1000, WAGES: 1000}, 400),
        # A trade uses £11,570 of the allowance, so £1,000 is left for the pension.
        ("WALES", {STATE: 1000, PROFIT: 11570}, 200),
        # Neither supplement counts, so only the £5,000 pension is left.
        ("SCOTLAND", {STATE: 5000, "carers_allowance_supplement": 600}, 960.33),
        ("SCOTLAND", {STATE: 5000, "scottish_carer_supplement": 600}, 960.33),
    ],
)
def test_no_more_is_deducted_than_the_counted_income_bears(region, income, most):
    # A penny of tax less than the most, and a penny more: s. 424 adds that one.
    for gift, deduction in (
        ((most - 0.01) * 4, most - 0.01),
        ((most + 0.01) * 4, most),
    ):
        sim = homes(2026, region, {"age": 72, **income}, round(gift, 2))
        assert sim.calculate("gift_aid_charge", 2026)[1] == pytest.approx(
            gift / 4, abs=0.004
        )
        assert sim.calculate(DEDUCTED, 2026) == pytest.approx([0, deduction], abs=0.004)


@pytest.mark.parametrize("gift, deduction", [(799.96, 199.99), (800.04, 200)])
def test_wages_use_the_allowance_first_below_pension_age(gift, deduction):
    # Only tax taken from pay comes off it, and payroll needn't collect this. The
    # wages leave £1,000 of the allowance for the pension.
    donor = {"age": 60, WAGES: 11570, PRIVATE: 1000}
    deducted = homes(2026, "LONDON", donor, gift).calculate(DEDUCTED, 2026)
    assert deducted == pytest.approx([0, deduction], abs=0.004)


@pytest.mark.parametrize(
    "income, credit",
    [
        # £12,376 less £11,000, less £40 of wages after £260 disregarded.
        ({STATE: 11000, WAGES: 300}, 1336),
        # The same with £2,000 less £9,000, and £2,000 of profit less £260.
        ({STATE: 9000, PROFIT: 2000}, 1636),
    ],
)
def test_a_pensioner_who_earns_keeps_the_same_net_income(income, credit):
    # All £250 falls on counted income, so Pension Credit makes it up.
    sim = homes(2026, "LONDON", {"age": 72, **income}, 1000)
    assert sim.calculate("income_tax", 2026) == pytest.approx([0, 250], abs=0.01)
    awards = sim.calculate("pension_credit", 2026)
    assert awards == pytest.approx([credit, credit + 250], abs=0.01)
    before, after = sim.calculate("household_net_income", 2026)
    assert after == pytest.approx(before, abs=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "SCOTLAND"])
def test_pension_age_council_tax_reduction_deducts_the_tax(region):
    # Pensions of £16,154.84 bear £716.97, or £681.12 at 19%, less £252 of Marriage
    # Allowance. The gift needs £604.43. SI 2012/2885 Sch. 1 para. 17(13): the
    # reduction rises by 20% of the difference and Housing Benefit by 65%.
    donor = {"age": 72, STATE: 10004.35, PRIVATE: 6150.49}
    spouse = {"age": 72, STATE: 3892.94, PRIVATE: 2598.42}
    sim = homes(2026, region, donor, 2417.71, spouse, rent=4719.98)
    charge = 175.31 if region == "SCOTLAND" else 139.46
    for name, taper in (("council_tax_benefit", 0.2), ("housing_benefit", 0.65)):
        before, after = sim.calculate(name, 2026)
        assert before > 0
        assert after - before == pytest.approx(taper * charge, abs=0.01)


@pytest.mark.parametrize("without, with_gift", [(None, None), (100, 100), (100, 214)])
def test_housing_benefit_beside_reported_payroll_tax(without, with_gift):
    # Income of £14,500 bears £386 and the gift needs £500. Housing Benefit rises by
    # 65% of £114, whatever payroll took and whether or not it took the £114.
    donor = {"age": 72, STATE: 12000, PRIVATE: 2000, WAGES: 500}
    awards = []
    for gift, reported in ((0, without), (2000, with_gift)):
        facts = (
            donor
            if reported is None
            else {**donor, "employment_income_tax_paid": reported}
        )
        sim = homes(2026, "LONDON", facts, gift, rent=8000)
        awards.append(sim.calculate("housing_benefit", 2026)[1])
    assert awards[1] - awards[0] == pytest.approx(74.10, abs=0.01)


def test_tax_on_a_trade_leaves_welsh_working_age_pension_tax_alone():
    # The scheme deducts notional tax on the profit, so the charge on the trade must
    # not lower the £234 it deducts for the private pension.
    donor = {"age": 60, PRIVATE: 13000, PROFIT: 2000}
    sim = homes(2026, "WALES", donor, 1500, {"age": 58}, rent=6000)
    before, after = sim.calculate("council_tax_benefit", 2026)
    assert before > 0
    assert after == pytest.approx(before, abs=0.01)


@pytest.mark.parametrize("region, rise", [("WALES", 50), ("SCOTLAND", 0)])
def test_working_age_council_tax_reduction_and_tax_on_a_pension(region, rise):
    # Wales disregards tax on a pension it counts (WSI 2013/3029 Sch. 9 para. 4), so
    # 20% of £250 comes back. Scotland counts the pension gross (SSI 2021/249 reg. 57).
    donor = {"age": 60, PRIVATE: 10000}
    sim = homes(2026, region, donor, 1000, rent=6000)
    before, after = sim.calculate("council_tax_benefit", 2026)
    assert before > 0
    assert after - before == pytest.approx(rise, abs=0.01)


def test_a_larger_award_can_bring_the_2022_cost_of_living_payment():
    # Tax of £1,800 leaves £11,200 of the £13,000 pension. Savings Credit is 60% of
    # £9,495.20 less £8,240.44, less 40% of what £11,200 is above £9,495.20: £70.94.
    # An award on both 2022 dates brings £326 and £324.
    donor = {"age": 72, STATE: 13000}
    sim = homes(2022, "WALES", donor, 7200, rent=6000)
    savings_credit = sim.calculate("savings_credit", 2022)
    assert savings_credit == pytest.approx([0, 70.94], abs=0.01)
    payment = sim.calculate("cost_of_living_means_tested_payment", 2022)
    assert payment == pytest.approx([0, 650], abs=0.01)
