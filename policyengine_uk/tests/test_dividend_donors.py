"""ITA 2007 ss. 423–425 and ITTOIA 2005 s. 397(3), 2015-16."""

import pytest
from test_gift_aid_charge import simulate, values


def test_credit_on_dividends_exposed_by_gift_aid():
    # Cash x 10/9 gives the gross dividend. The reclaim is a quarter
    # of the gift. £30,000 and £20,000 each need £600 more taxed.
    cases = [
        (27_000, 8_000, 0, 0.0000),
        (18_000, 4_000, 0, 0.0000),
        (4_500, 2_000, 0, 0.0000),
        # £9,540 grossed up equals the £10,600 allowance.
        *((cash, 2_000, 0, 0.0000) for cash in (9_539.99, 9_540, 9_540.01)),
        # Wages use £8,000 first. All £5,000 gross dividends can
        # cover £500, then £100 of the £600 reclaim falls on wages.
        (4_500, 2_400, 8_000, 100.0000),
        (4_500, 2_000, 8_000, 0.0000),
        (4_500, 2_400, 0, 100.0000),
        # Each penny above £2,000 adds a quarter-penny of uncovered tax.
        (4_500, 1_999.99, 0, 0.0000),
        (4_500, 2_000.01, 0, 0.0025),
        # Wages at the allowance leave all the dividend already taxed.
        # £2,400 / 4 reclaims £600. The £5,000 gross dividend bears
        # £500 at 10% and carries £500 credit, leaving £100.0000.
        (4_500, 2_400, 10_599.99, 100.0000),
        (4_500, 2_400, 10_600, 100.0000),
        (4_500, 2_400, 10_600.01, 100.0000),
    ]
    homes = [
        [dict(age=35, dividend_income=d, gift_aid=g, employment_income=w)]
        for d, g, w, _ in cases
    ]
    sim = simulate(2015, homes)
    assert values(sim, "income_tax", 2015) == pytest.approx(
        [due for _, _, _, due in cases], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_credit_stays_with_the_donor(reverse):
    donor = dict(dividend_income=4_500, gift_aid=2_000)
    worker = dict(employment_income=11_600, dividend_income=0, gift_aid=0)
    pair = [worker, donor] if reverse else [donor, worker]
    # £1,000 above the allowance at 20%. No dividend credit for the
    # neighbouring donor with no income to cover the £500 reclaim.
    sim = simulate(2015, [pair, [dict(gift_aid=2_000)]])
    due = [200.0000, 0.0000] if reverse else [0.0000, 200.0000]
    assert values(sim, "income_tax", 2015) == pytest.approx(due + [500.0000], abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_credit_stops_when_the_reclaim_is_covered(reverse):
    # £2,385 at 10% leaves £821.50 at 32.5%. The tax left after
    # credit is £821.50 x 22.5/32.5. The neighbour starts £115
    # above the limit and ends £71.50 / 32.5% = £220 above it.
    donor = dict(dividend_income=72_000, gift_aid=32_000)
    partner = dict(dividend_income=0, gift_aid=0, employment_income=0)
    pair = [partner, donor] if reverse else [donor, partner]
    sim = simulate(2015, [pair, [dict(dividend_income=67_500, gift_aid=26_000)]])
    due = [0.0000, 568.7308] if reverse else [568.7308, 0.0000]
    assert values(sim, "income_tax", 2015) == pytest.approx(due + [49.5000], abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_interest_at_nil_takes_allowances_after_dividends(reverse):
    # ITA 2007 s. 25(2): the allowance goes to dividends at 10% before
    # interest at 0%. £3,000 of interest, £70,000 of gross dividends, limit
    # 31,785 + 33,750 = 65,535. All £10,600 goes to the dividends:
    # 59,400 x 10% = 5,940, and the reclaim is 6,750. Of the £810 missing,
    # £313.50 comes at 10% (3,135) and £496.50 at 32.5% (1,527.69). Dividends
    # in charge 64,062.69, credit 6,406.27: 6,750 - 6,406.27.
    partial = dict(savings_interest_income=3_000, dividend_income=63_000)
    # The £8,000 share gift stays deducted (s. 24): £3,000 of it on interest
    # above the starting band, £5,000 on all the dividends. No dividend comes
    # into charge, so no credit: the reclaim of £500 is charged (s. 424).
    share_gift = dict(
        savings_interest_income=8_000,
        dividend_income=4_500,
        charitable_investment_gifts=8_000,
    )
    # By law £482.19. The model's income tax gives £5,000 of the allowance to
    # the interest, and the charge doesn't undo that.
    full_band = dict(savings_interest_income=5_000, dividend_income=63_000)
    donors = [
        dict(**partial, gift_aid=27_000),
        dict(**share_gift, gift_aid=2_000),
        dict(**full_band, gift_aid=27_000),
    ]
    neighbour = dict(dividend_income=0, gift_aid=0, savings_interest_income=0)
    homes = [[neighbour, x] if reverse else [x, neighbour] for x in donors]
    due = values(simulate(2015, homes), "income_tax", 2015)
    assert due[1 if reverse else 0 :: 2] == pytest.approx(
        [343.7308, 500.0000, 310.0000], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_a_trading_loss_takes_dividends_before_interest_at_nil(reverse):
    # ITA 2007 ss. 25(2) and 64. The loss stays deducted, as a share gift does.
    # £8,000 of it covers £3,000 of interest above the starting band and all
    # £5,000 of dividends, so the £500 reclaim brings no credit.
    small = dict(
        savings_interest_income=8_000,
        dividend_income=4_500,
        trading_loss=8_000,
        gift_aid=2_000,
    )
    # Gross dividends £570,000, limits £455,535 and £573,750. The £2,290 loss
    # and the £2,290 blind person's allowance both belong on dividends. The
    # reclaim is £84,750. Withdrawing the allowance taxes £567,710 of dividends
    # with a credit of £56,771, which leaves £27,979.
    large = dict(
        savings_interest_income=2_290,
        dividend_income=513_000,
        trading_loss=2_290,
        gift_aid=339_000,
        is_blind=True,
    )
    neighbour = dict(
        dividend_income=0, gift_aid=0, savings_interest_income=0, trading_loss=0
    )
    homes = [[neighbour, x] if reverse else [x, neighbour] for x in (small, large)]
    due = values(simulate(2015, homes), "income_tax", 2015)
    assert due[1 if reverse else 0 :: 2] == pytest.approx(
        [500.0000, 27_979.0000], abs=0.001
    )


def test_withdrawal_at_the_raised_basic_limit():
    # £25,428 / 4 = 10% of (£31,785 + £25,428 / 0.8).
    # Another penny leaves £0.00125 at the upper rate before credit.
    # At £38,572 the limit reaches all £80,000 of gross dividends.
    # All three gifts there exhaust the allowance, leaving gift/4 - £8,000.
    homes = [
        [dict(dividend_income=cash, gift_aid=gift + change)]
        for cash, gift in [(63_000, 25_428), (72_000, 38_572)]
        for change in (-0.01, 0, 0.01)
    ]
    assert values(simulate(2015, homes), "income_tax", 2015) == pytest.approx(
        [0.0000, 0.0000, 0.0009, 1642.9975, 1643.0000, 1643.0025], abs=0.001
    )
