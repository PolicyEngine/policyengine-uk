"""Recipients at the edge of the Marriage Allowance rate test (#2924).

ITA 2007 s. 55B(2)(b) gives the reduction only to a person liable at the basic
rates (and the nil rates) and no higher, and income can reach each limit
(s. 10(2)). The model holds amounts in float32, which can hide the last penny
over a limit or add a fraction of one at it. In 2026-27 the basic rate limit is
£37,700 and the Personal Allowance £12,570, so a recipient with £500 or more of
savings and no dividends left can have £38,200 after allowances: £50,770. The
reduction is 20% of £1,260, £252.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
INCOME_TAX = "gov.hmrc.income_tax."
ALL_YEAR = "2026-01-01.2027-12-31"
SAVER = dict(savings_interest_income=9_000, dividend_income=1_570)


def couples(recipients, region="LONDON", reform=None, year=YEAR):
    """One married couple a household: a recipient and a spouse with nothing."""
    people, benunits, households = {}, {}, {}
    for i, recipient in enumerate(recipients):
        people[f"r{i}"] = {
            name: {year: value}
            for name, value in {
                "age": 40,
                "uses_property_allowance": False,
                **recipient,
            }.items()
        }
        people[f"s{i}"] = {"age": {year: 40}}
        members = [f"r{i}", f"s{i}"]
        benunits[f"b{i}"] = {"members": members, "is_married": {year: True}}
        households[f"h{i}"] = {"members": members, "region": {year: region}}
    situation = dict(people=people, benunits=benunits, households=households)
    return Simulation(situation=situation, reform=reform)


def results(sim, year=YEAR):
    reduction = sim.calculate("marriage_allowance_tax_reduction", year)[0::2]
    tax = sim.calculate("income_tax", year)[0::2]
    return reduction.astype(float), tax.astype(float)


def test_a_company_car_benefit_of_a_penny_counts():
    """A petrol car of £400,015 at 37% is £148,005.55. Payments of £148,005.54
    leave a penny, so £38,200.01 is left after allowances. £500 of savings and
    of dividends bear nil rates and £37,200.01 bears 20%: £7,440.00. Payments of
    a pound more leave no benefit, and that recipient is on the limit."""
    car = dict(
        SAVER,
        employment_income=40_200,
        company_car_list_price=400_015,
        company_car_co2_emissions=300,
    )
    reduction, tax = results(
        couples(
            [
                dict(car, company_car_private_use_payments=148_005.54),
                dict(car, company_car_private_use_payments=148_006.54),
                dict(SAVER, employment_income=40_200),
            ]
        )
    )
    assert reduction == pytest.approx([0, 252, 252])
    assert tax == pytest.approx([7_440.00, 7_288.00, 7_288.00], abs=0.01)


def test_the_taper_takes_a_pound_at_the_pound():
    """Under a reform that starts the taper at £50,768, income of £50,770 cuts
    the allowance by £1 (s. 35(3)), to £12,569. That leaves £38,201, £1 over.
    Tax: £27,231 of pay at 20%, £5,446.20; £9,000.01 of savings less £500 at
    20%, £1,700.00; dividends of £1,969.99 less £500, £968.99 of it to the
    limit at 10.75% and £501 at 35.75%, £104.17 and £179.11."""
    recipient = dict(
        employment_income=39_800,
        savings_interest_income=9_000.01,
        dividend_income=1_969.99,
    )
    sim = couples(
        [recipient],
        reform={
            INCOME_TAX + "allowances.personal_allowance.maximum_ANI": {ALL_YEAR: 50_768}
        },
    )
    reduction, tax = results(sim)
    assert sim.calculate("personal_allowance", YEAR)[0] == 12_569
    assert reduction[0] == 0
    assert tax[0] == pytest.approx(7_429.48, abs=0.01)


def test_pay_in_fractions_of_a_penny_over_the_limit():
    """Float32 holds pay of £40,200.001 as £40,200. The entry is over the
    limit, so the recipient does not qualify; the next couple's, at the limit,
    does. A later input of £40,200.00 replaces the first entry."""
    sim = couples(
        [
            dict(SAVER, employment_income=40_200.001),
            dict(SAVER, employment_income=40_200),
        ]
    )
    reduction, tax = results(sim)
    assert reduction == pytest.approx([0, 252])
    assert tax == pytest.approx([7_440, 7_288], abs=0.01)
    for pay, expected in ((40_200.0, 252), (40_200.001, 0), (40_200.0, 252)):
        for sim_ in (sim, sim.clone()):
            sim_.set_input(
                "employment_income_before_lsr", YEAR, np.array([pay, 0, 40_200, 0])
            )
            assert results(sim_)[0] == pytest.approx([expected, 252])


@pytest.mark.parametrize("pay, qualifies", [(43_662.03, True), (43_662.04, False)])
def test_a_scottish_recipient_can_reach_a_limit_a_gift_raises(pay, qualifies):
    """A reform sets the Scottish higher rate threshold to £31,092.005. A 2p gift
    is £0.025 grossed up and raises it to £31,092.03 (s. 414(2)(b)). Pay of
    £43,662.03 leaves exactly that after the allowance."""
    sim = couples(
        [dict(employment_income=pay, gift_aid=0.02)],
        region="SCOTLAND",
        reform={
            INCOME_TAX + "rates.scotland.rates[3].threshold": {ALL_YEAR: 31_092.005}
        },
    )
    assert results(sim)[0] == pytest.approx([252 if qualifies else 0])


@pytest.mark.parametrize("region", ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
def test_whole_pence_recipients_fall_on_the_right_side(region):
    """Drawn recipients a penny under, at and a penny over the limit.

    Outside Scotland the limit is £50,770 of pay, savings and dividends: the
    allowance covers all but £500 of the savings, and all the dividends. In
    Scotland it is £43,662 of pay and pension, the £31,092 higher rate
    threshold and the allowance. All amounts are under £65,536, where float32
    tells one penny from the next."""
    rng = np.random.default_rng(2924)
    recipients, qualifies = [], []
    for i in range(300):
        over = i % 3 - 1
        if region == "SCOTLAND":
            pension = int(rng.integers(1, 1_200_000))
            recipient = dict(
                employment_income=(4_366_200 + over - pension) / 100,
                private_pension_income=pension / 100,
            )
        else:
            savings = int(rng.integers(800_000, 1_100_000))
            dividends = int(rng.integers(1, 150_000))
            recipient = dict(
                employment_income=(5_077_000 + over - savings - dividends) / 100,
                savings_interest_income=savings / 100,
                dividend_income=dividends / 100,
            )
        recipients.append(recipient)
        qualifies.append(over <= 0)
    reduction, _ = results(couples(recipients, region=region))
    assert (reduction > 0).tolist() == qualifies


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"])
def test_twelve_month_pay_at_the_national_rate_limit(region):
    # £12,570 plus £31,092 in Scotland or £37,700 elsewhere.
    limit = 43_662 if region == "SCOTLAND" else 50_270
    recipients = [dict(employment_income=limit + delta) for delta in (0, 0.001)]
    sim = couples(recipients, region=region, year="month:2026-01:12")
    assert results(sim)[0] == pytest.approx([252, 0], abs=0.01)
