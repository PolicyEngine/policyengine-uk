# Income Tax

## Dividend bands

[Income Tax Act 2007 s. 13](https://www.legislation.gov.uk/ukpga/2007/3/section/13)
ties the dividend rates to the corresponding UK taxable-income bands, including
when determining the dividend bands for a Scottish taxpayer.
[Section 16](https://www.legislation.gov.uk/ukpga/2007/3/section/16) places
dividends above other income. The dividend nil-rate amount uses band capacity;
it does not reduce income when determining the remaining capacity in each band.

The dated dividend scale records these basic-rate limits:

| Tax year beginning 6 April | Basic-rate limit | Authority |
| --- | ---: | --- |
| 2016 | £32,000 | [Finance (No. 2) Act 2015 s. 6](https://www.legislation.gov.uk/ukpga/2015/33/section/6/enacted) |
| 2017 | £33,500 | [Finance Act 2016 s. 2](https://www.legislation.gov.uk/ukpga/2016/24/section/2/enacted) |
| 2018 | £34,500 | [SI 2017/1184 art 2](https://www.legislation.gov.uk/uksi/2017/1184/article/2/made) |
| 2019 and 2020 | £37,500 | [Finance Act 2019 s. 5](https://www.legislation.gov.uk/ukpga/2019/1/section/5/enacted) |
| From 2021 | £37,700 | [SI 2021/111 art 2](https://www.legislation.gov.uk/uksi/2021/111/article/2/made) |

The additional-rate threshold falls from £150,000 to £125,140 from 6 April 2023
under [Finance Act 2023 s. 6](https://www.legislation.gov.uk/ukpga/2023/1/section/6/enacted).
These limits apply after allowances. For example, in 2025, £49,000 of pay uses
£36,430 of taxable band capacity after the £12,570 Personal Allowance. Of a
further £2,000 of dividends, £1,270 fits in the basic band, including the £500
dividend nil-rate amount. The charge is £770 × 8.75% + £730 × 33.75% = £313.75.

The 2015–16 non-dividend correction sets the UK basic-rate limit to £31,785
under [Finance Act 2014 s. 2(1)(a)](https://www.legislation.gov.uk/ukpga/2014/26/section/2/enacted)
and keeps the Personal Savings Allowance at zero before 2016–17.
[Finance Act 2016 s. 4(17)](https://www.legislation.gov.uk/ukpga/2016/24/section/4/enacted)
commences that savings nil rate in 2016–17. Annual model years from 2015
read the fiscal-year parameter value sampled at 30 April.

The 2015 dividend parameter backfill remains held pending support for the
historical tax credit and gross-up. The model retains its inherited 2015
dividend rates of 7.5%, 32.5% and 38.1%, a £37,500 higher-rate threshold and
a processed £5,000 dividend allowance. These values preserve the existing
approximation; they do not encode the statutory 2015 dividend regime.
The raw allowance file first states £5,000 on 6 April 2016. Parameter
processing backdates that earliest value for earlier calculations, which
does not establish that the allowance legally applied before that date.

Qualifying distributions before 6 April 2016 carried a tax credit and
gross-up under [ITTOIA 2005 ss. 397–398](https://www.gov.uk/hmrc-internal-manuals/savings-and-investment-manual/saim5100).
The model does not determine that qualification, gross up distributions or
automatically apply the historical credit. The historical dividend controls
assert recorded model behavior and do not certify complete pre-2016
cash-dividend liability. [Finance Act 2016 s. 5(3), (5) and (10)](https://www.legislation.gov.uk/ukpga/2016/24/section/5/enacted)
introduces the £5,000 dividend nil-rate amount and changes the ordinary and
additional dividend rates to 7.5% and 38.1% from 2016–17. The 2016 and later
dividend parameters retain their prior values.

The inherited 2016 Personal Allowance
is a separate issue tracked in [#2359](https://github.com/PolicyEngine/policyengine-uk/issues/2359):
the inherited amount was £10,600 while the statutory amount is £11,000. The 2016 regression
uses £160,000 of dividends, which naturally withdraws the full allowance under
either amount. It exercises the dividend bands without selecting an allowance
through an intermediate input. Dividend rates, allowance allocation, Gift Aid
extensions and the optional extra dividend bracket retain their existing
interfaces.

The existing fixed-order allowance allocation does not always implement the
most-beneficial allocation required by ITA 2007 s. 25(2) for mixed wages and
dividends. The 2017, 2021 and 2026 threshold regressions also use dividend-only
income with a naturally zero Personal Allowance. The selected 2018, 2019 and
2025 mixed-income cases have independently checked allowance allocations;
they do not certify the allocation formula for other situations.

## Payments from discretionary trusts

A payment that UK resident trustees choose to make to a beneficiary is treated
as made after tax at the trust rate, 45%
([ITA 2007 ss. 493 and 494](https://www.legislation.gov.uk/ukpga/2007/3/section/494)).
The beneficiary is taxed on the payment plus that tax, and is treated as having
paid the tax.

- `discretionary_trust_payments` is the input: the amount paid.
  `discretionary_trust_payments_received` is the same with a negative entry
  counted as nil. The rules below and the means tests read that one.
- `discretionary_trust_tax_credit` is the tax treated as paid, 45/55 of the
  payment. A payment of £5,500 carries £4,500.
- `discretionary_trust_income` is the two together, £10,000. It is non-savings
  income, because it is none of the income that
  [s. 18](https://www.legislation.gov.uk/ukpga/2007/3/section/18) calls savings
  income. It counts in total income and adjusted net income.
- `income_tax` is the whole liability, with nothing taken off for the credit, as
  nothing is taken off for PAYE. Household income counts
  `discretionary_trust_income` and takes off `income_tax`. So someone who owes
  less tax than the credit gets the difference, as HMRC repays it.
- `discretionary_trust_income_tax` is the part of `earned_income_tax` on this
  income.
