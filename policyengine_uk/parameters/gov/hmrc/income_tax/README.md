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
| 2015 | £31,785 | [ITA 2007 s. 10(5), as at 6 April 2015](https://www.legislation.gov.uk/ukpga/2007/3/section/10/2015-04-06) |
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

In 2015–16 the UK basic-rate limit is £31,785 under
[Finance Act 2014 s. 2(1)(a)](https://www.legislation.gov.uk/ukpga/2014/26/section/2/enacted),
and there is no Personal Savings Allowance.
[Finance Act 2016 s. 4(17)](https://www.legislation.gov.uk/ukpga/2016/24/section/4/enacted)
commences that savings nil rate in 2016–17. Annual model years from 2015
read the fiscal-year parameter value sampled at 30 April.

## The dividend tax credit before 2016–17

Until 5 April 2016 a dividend carried a tax credit of one-ninth of the amount
paid ([ITTOIA 2005 s. 397](https://www.legislation.gov.uk/ukpga/2005/5/section/397/2015-04-06)).
The dividend plus the credit counted as income for all income tax purposes
([s. 398](https://www.legislation.gov.uk/ukpga/2005/5/section/398/2015-04-06)),
was taxed at 10%, 32.5% or 37.5%
([ITA 2007 s. 8](https://www.legislation.gov.uk/ukpga/2007/3/section/8/2015-04-06)),
and the credit then came off the tax. There was no dividend allowance.

- `taxable_dividend_income` adds the credit
  (`gov.hmrc.income_tax.rates.dividend_tax_credit`) to `dividend_income`, the
  dividend paid. So it also counts in adjusted net income and in the bands.
- `dividend_income_tax` is the tax after the credit. The credit is 10% of the
  grossed-up dividend, and falls in proportion when allowances are set against
  the dividend (s. 397(3)). So 0%, 22.5% or 27.5% of the part taxed is left to
  pay. Someone with £60,000 of pay and £10,000 of dividends pays
  £11,111.11 × 22.5% = £2,500.
- The credit is never paid out.
- So for 2015–16 `income_tax_pre_charges`, the Step 5 tax, is also after the
  credit. The law takes the credit off after the tax reductions of Step 6. The
  tax left to pay is the same either way.

[Finance Act 2016 s. 5 and Sch. 1](https://www.legislation.gov.uk/ukpga/2016/24/section/5/enacted)
ended the credit from 2016–17, brought in the £5,000 dividend nil-rate amount
and changed the ordinary and additional rates to 7.5% and 38.1%.

The model treats every dividend as one that carries the credit. Some
distributions did not, such as those of some foreign companies.

## What the dividend regressions cover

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
