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
    assert values(sim, "income_tax", 2015) == pytest.approx(due + [500.0000], abs=0.01)
