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


@pytest.mark.parametrize("gift, deduction", [(792, 198), (808, 200)])
def test_residual_charge_is_not_trade_tax(gift, deduction):
    # £11,570 of wages leaves £1,000 of allowance against the trade.
    donor = dict(age=40, employment_income=11570, self_employment_income=1000)
    # With receipts assumed equal to profit, full trading relief leaves
    # no taxable profit (ITTOIA 2005 s. 783AF).
    relieved = homes(2026, "LONDON", donor, gift)
    assert relieved.calculate("gift_aid_charge", 2026)[1] == pytest.approx(
        gift / 4, abs=0.01
    )
    for name in ("uc_income_tax_on_trade", "uc_income_tax_on_earnings"):
        assert relieved.calculate(name, 2026)[1] == pytest.approx(0, abs=0.01)
    # £2,000 receipts less £1,000 expenses leaves the full £1,000 taxable.
    donor["self_employment_gross_receipts"] = 2000
    sim = homes(2026, "LONDON", donor, gift)
    assert sim.calculate("gift_aid_charge", 2026)[1] == pytest.approx(
        gift / 4, abs=0.01
    )
    for name in ("uc_income_tax_on_trade", "uc_income_tax_on_earnings"):
        assert sim.calculate(name, 2026)[1] == pytest.approx(deduction, abs=0.01)


@pytest.mark.parametrize("gift, deduction", [(792, 198), (808, 200)])
def test_residual_charge_is_not_pension_tax(gift, deduction):
    # Only £1,000 of pension can be brought into charge.
    sim = homes(2026, "LONDON", dict(age=72, state_pension=1000), gift)
    before, after = sim.calculate("pension_credit", 2026)
    assert after - before == pytest.approx(deduction, abs=0.01)


@pytest.mark.parametrize(
    "supplement", ["carers_allowance_supplement", "scottish_carer_supplement"]
)
def test_tax_on_a_carers_supplement_is_not_deducted(supplement):
    # The tests don't count the two Scottish supplements, so only the tax on
    # the £5,000 pension comes off: £1,000, not £1,120.
    donor = {"age": 72, "state_pension": 5000, supplement: 600}
    sim = homes(2026, "SCOTLAND", donor, 8000)
    assert sim.calculate("gift_aid_charge", 2026) == pytest.approx([0, 2000], abs=0.01)
    deduction = sim.calculate("legacy_means_test_deducted_income_tax", 2026)
    assert deduction == pytest.approx([0, 1000], abs=0.01)
