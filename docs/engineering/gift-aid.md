# Gift Aid and income tax

`gift_aid` is the net eligible donation. Exclude gifts without a declaration
([s. 416](https://www.legislation.gov.uk/ukpga/2007/3/section/416)).
Section 424 applies whether or not the charity claims. [Income Tax Act 2007
s. 414(2)(a)](https://www.legislation.gov.uk/ukpga/2007/3/section/414)
treats the gift as made after deduction of basic-rate income tax, and
[s. 415](https://www.legislation.gov.uk/ukpga/2007/3/section/415) defines its
grossed-up amount. The model calculates `gift_aid_grossed_up` as the net gift
divided by one minus the UK basic rate.

Gift Aid does not belong in `allowances` and does not reduce taxable income.
Under s. 414(2)(b), the gross gift increases both UK rate limits. For Scottish
non-savings income, it also increases the Scottish basic-rate upper limit and
every limit above it; the starter-rate upper limit remains unchanged. Savings
and dividends use the extended UK limits for Scottish taxpayers too.

The Scottish top-rate limit is £125,140 of taxable income in each of
[2024-25](https://www.parliament.scot/chamber-and-committees/votes-and-motions/S6M-12252),
[2025-26](https://www.parliament.scot/chamber-and-committees/votes-and-motions/S6M-16531)
and [2026-27](https://www.parliament.scot/chamber-and-committees/votes-and-motions/S6M-20844).
The personal allowance is fully withdrawn at that income, so £12,570 is not
subtracted from this limit, as the [Scottish Government's explanatory
note](https://www.gov.scot/publications/scottish-rate-resolution-2026-2027-draft-motion-explanatory-note/pages/3/)
explains. Gift Aid extends this taxable-income limit by the gross gift.

The model extends limits where band amounts are calculated. For variables that
use a complete rate scale, `calc_income_tax_with_gift_aid` in
`policyengine_uk/utils/income_tax.py` applies an equivalent correction to the
scale's original calculation. At each extended threshold, it subtracts the
rate increase multiplied by the income between the old and extended limits.
For a stacked slice, subtracting the corrected tax at its bottom from the
corrected tax at its top gives the tax on that slice. This preserves the
original scale calculation when the gift is zero and handles gifts that cross
several thresholds.

Where the tax treated as deducted from the gifts is more than the donor's
income tax and capital gains tax, `gift_aid_charge` holds the difference.
[Section 423](https://www.legislation.gov.uk/ukpga/2007/3/section/423) takes
away the donor's allowances to make up the difference, and
[s. 424](https://www.legislation.gov.uk/ukpga/2007/3/section/424) charges what
is left. The model adds both once in `income_tax`. It leaves allowances
unchanged.

The means tests deduct the tax that s. 423 brings back on income they count.
`tax_from_withdrawn_allowance` in `policyengine_uk/utils/uc_income_tax.py` works
it out: other income uses the Personal Allowance first, the rest covers the
counted income, and without that rest the top of the counted income is taxed at
the rates of the donor's nation. The deduction is never more than the charge.
What s. 424 adds falls on no income, so no test deducts it.

- Pension Credit, Housing Benefit, Income Support and pension-age council tax
  reduction count pensions and taxable benefits, and from pension age wages too:
  they disregard any tax payable on income they take into account (State Pension
  Credit Regulations 2002 reg. 17(10)(a), SI 2006/214 reg. 33(12), SI 2012/2885
  Sch. 1 para. 17(13)). A trade uses the allowance first, because these tests
  deduct notional tax from its profit.
- Below pension age they deduct only the tax taken from pay, so wages use the
  allowance first too.
- Universal Credit counts the profit of a trade, after wages have used the
  allowance (UC Regulations 2013 reg. 57(2), step 3). Working-age council tax
  reduction in Wales also deducts, from pensions, benefits and counted
  miscellaneous income such as royalties, what the trade doesn't bear (WSI
  2013/3029 Sch. 9 para. 4). Scotland counts them gross.

For employment below pension age, enter the actual employment tax in
`employment_income_tax_paid`, excluding the residual s. 424 charge. The annual
estimate cannot establish the month of payment.

Marriage Allowance compares both spouses' tax including the shortfall. The
property allowance comparison adds it to the tax on each route, with the Marriage
Allowance election that goes with that route. Both count a gift entered as its
gross amount in `gift_aid_grossed_up` too.
Both comparisons hold gains before the behavioural response fixed. Measuring
the response inside either comparison would repeat the same choices.
Both comparisons work out the shortfall only for those whose choice it can
change: for couples who would get a Marriage Allowance reduction, and for the
benefit unit of the landlord whose route is being decided. They use the tax that
the comparison already holds, and work a donor's tax out again without relief at
source only where that tax falls short. Where the winter fuel payment charge
decides a landlord's route, they work the shortfall out for every donor there,
because benefits read it. If one donor falls short, the model reads everyone's
CGT and counts only non-negative amounts against each person's own shortfall.
For 2024-25
the annual rate blends disposals before and from 30 October 2024. Supply
`capital_gains_tax` for the actual liability when the dates are known
([Finance Act 2025 s. 7](https://www.legislation.gov.uk/ukpga/2025/8/section/7)).

Under a reform, reading CGT can measure how gains respond. Universal Credit
reads the charge for the tax on trade, so `universal_credit_pre_benefit_cap` and
`pension_credit_earnings_disregard` read the charge before anything else.
Otherwise the measurement can start deep inside the means tests and pass
Python's limit on nested calls.

The comparisons look only at donors. A reform that charges people who give
nothing isn't compared, so enter the choices of such a couple.

In 2015-16 enter qualifying UK dividends gross. The general dividend tax
calculation retains the historical approximation. Only the Gift Aid
comparison adds the 10% credit on taxable UK dividends (ITTOIA 2005 ss. 397–398)
([HMRC 3.5.2](https://www.gov.uk/government/publications/charities-detailed-guidance-notes/chapter-3-gift-aid)).
The credit on dividends that an allowance covers isn't counted, although
s. 423 can bring those dividends back into tax (issue 3831). From 6 April 2016
the dividend allowance carries no credit.

Section 425 excludes maintenance and foreign tax reductions. Section 29(4A)
limits specified investment reliefs together to Step 5 tax less the reclaim.
Other reductions can still leave a shortfall. The basic rate relief that a
pension provider reclaims for a saver with too little tax isn't in household
income (issue 3831). The combined input
`other_tax_credits` cannot distinguish these cases, so excluding it can
understate the charge when it contains investment relief.

`net_income` holds the model's income base before pension relief, personal
allowances and Gift Aid adjustments. Taxable-income calculations and allowance
allocation use this base. When adjusted net income is supplied explicitly,
gross Gift Aid and relieved pension contributions are added back to recover
that base. Ordinary cases calculate it directly to avoid recovering income
from rounded adjusted net income. The marriage-neutral income-tax reform
splits `net_income` before each person's adjustments.

`adjusted_net_income` deducts the gross gift and relieved pension contributions
once, as [ITA 2007 s. 58](https://www.legislation.gov.uk/ukpga/2007/3/section/58)
requires. Statutory net income already excludes net-pay contributions under
[FA 2004 s. 193](https://www.legislation.gov.uk/ukpga/2004/12/section/193) and
relief on claim under [s. 194(1)](https://www.legislation.gov.uk/ukpga/2004/12/section/194);
s. 58 then deducts gross relief-at-source contributions under
[s. 192(1)](https://www.legislation.gov.uk/ukpga/2004/12/section/192).
The model represents employment income gross of employee and personal pension
contributions and deducts their aggregate relief through `allowances`.
Consequently, its ANI calculation deducts that relieved aggregate too. Pension
inputs follow the existing gross contribution convention; do not gross them
up again. The Personal Allowance taper and High Income Child Benefit Charge
see the resulting ANI without making a second adjustment.

Pension relief remains in `allowances`, and the rate-band bases continue to
read `net_income`, so it reduces the ordinary income tax base once. Property,
savings and dividend income retain that same allocation. Capital gains tax
removes relieved personal pension contributions from its deducted allowances
and instead extends its basic-rate band by that amount plus gross Gift Aid.
The annual allowance taper continues to use its separate income base; its
statutory adjusted-income definition is distinct from s. 58 ANI. Contribution
relief follows the earnings/basic-amount limit. Pension input above the annual
allowance attracts the separate annual allowance charge.

Both the baseline and marriage-neutral reform reconstruct `net_income` from
supplied ANI by restoring gross Gift Aid and relieved pension contributions
through the same helper. Supplying the ANI derived by the model therefore
preserves the pre-allowance base, including when an annual allowance is
explicitly supplied. That allowance determines the separate charge rather
than contribution relief.

For example, £150,000 employment income and £60,000 gross personal pension
contributions in London in 2024 give ANI of £90,000 and the full £12,570
Personal Allowance. The ordinary taxable base is £77,430, giving £23,432
income tax (£37,700 at 20% and £39,730 at 40%).

Savings and dividends stack above all non-savings income, property income
included ([ITA 2007 s. 16](https://www.legislation.gov.uk/ukpga/2007/3/section/16);
#2352). Property income, savings and dividends therefore fill the bands in that
order, each against the extended limits. Property income is taxed on top of
`non_savings_income_after_allowances` less property income after allowances,
and savings and dividends on top of `non_savings_taxable_income`
(`earned_taxable_income` plus property income after allowances). Both bases
derive from `net_income`, so the gift raises the limits without also shrinking
the income beneath them. The two bases come to the same amount; the Marriage
Allowance reduces neither, since the model gives it as a tax reduction at Step 6
(`marriage_allowance_tax_reduction`). The Personal Savings Allowance
compares net income less allowances with the UK basic and higher rate limits,
both extended by the gross gift ([s. 12B](https://www.legislation.gov.uk/ukpga/2007/3/section/12B),
including s. 12B(8) for Scottish taxpayers, with s. 414(2)(b)).

## Existing limitations

Several limitations remain relevant when interpreting mixed-income results:

- Adjusted net income does not implement the s. 58 Step 4 add-back of relief
  for trade union or police organisation payments.
- Gifts are assumed to qualify.
- A personal pension contribution gives no relief beyond the saver's own tax,
  though the provider reclaims basic rate tax on all of it (FA 2004 s. 192). The
  charge does not make up for that.

## Relief bounds in tests

For a fixed taxable-income stack and fixed zero-rate allowances, the maximum
band-extension relief is the gross gift multiplied by the sum of positive
rate increases at extended limits. For earned income, that cumulative rate
increase is the top rate minus the basic rate: 25 percentage points for the UK
schedule and 28 for the current Scottish schedule. A bound using only the
largest adjacent rate increase would fail even for the £150,000 UK example,
where both UK limits move.

Restoring Personal Allowance through the adjusted-net-income taper can give
additional relief. Changing tax band can also increase the Personal Savings
Allowance discretely under s. 12B, so its relief cannot be bounded by a constant
times a very small gift. Tests of the continuous band-extension bound must
allow for that allowance change or hold the zero-rate allowance fixed.

## Pension annual allowance charge

The annual allowance charge uses reduced net income after ITA 2007 s. 23
Step 3 ([FA 2004 s. 227(4B)](https://www.legislation.gov.uk/ukpga/2004/12/section/227)).
It starts from `net_income`, before the s. 58 gross Gift Aid deduction, and
subtracts `allowances` after removing relieved relief-at-source pension
contributions. Gift Aid is already excluded from those allowances. The charge
then stacks the excess pension input amount on this base. Gross Gift Aid
extends the rate limits under s. 227(4C), independently of pension relief.
This keeps the Gift Aid adjustment to adjusted net income separate from the
amount charged to tax.

The pension extension is conditional. [FA 2004 s. 192(4)/(4A)](https://www.legislation.gov.uk/ukpga/2004/12/section/192)
requires ordinary income, apart from relief under that section, to attract
higher/additional-rate tax, or a Scottish rate above basic. The charge uses
only limits increased under s. 192; s. 227(5) excludes the pension excess from
income, so that excess cannot satisfy the condition. The model tests ordinary
liability before RAS relief, retaining Gift Aid's extension and the existing
allowance allocation. Scottish liability uses non-savings income, including
property income. The UK condition names the higher and additional rates:
separate dividend rates, savings rates from 2017-18 and property rates from
2027-28 do not satisfy it. [FA 2016 s. 6](https://www.legislation.gov.uk/ukpga/2016/24/section/6/enacted)
introduced savings rates and expressly added them to some other higher-rate
tests, without expanding s. 192(4). [FA 2026 s. 6](https://www.legislation.gov.uk/ukpga/2026/11/section/6/enacted)
and [Schedule 1](https://www.legislation.gov.uk/ukpga/2026/11/schedule/1/enacted)
introduce property rates without expanding s. 192 either. Before those
changes, income charged at ordinary higher/additional rates can qualify.
Scottish property remains subject to Scottish rates under ITA 2007
s. 11CA(4), so it can still meet s. 192(4A).

[HMRC PTM056120](https://www.gov.uk/hmrc-internal-manuals/pensions-tax-manual/ptm056120)
describes the RAS extension for the annual allowance charge without stating
this condition. Its examples do not resolve low-income contributors whose
pension excess crosses a band. The model follows the statutory condition;
the [2018/459 explanatory memorandum, paragraph 7.4](https://www.legislation.gov.uk/uksi/2018/459/pdfs/uksiem_20180459_en.pdf)
also describes an above-basic Scottish liability requirement. Assessment
practice under the broader manual description remains a methodology question.
The charge can exceed relief on the contribution when ordinary income fails
the condition, so contribution and Gift Aid tax-monotonicity comparisons must
hold eligibility for the RAS extension fixed.
