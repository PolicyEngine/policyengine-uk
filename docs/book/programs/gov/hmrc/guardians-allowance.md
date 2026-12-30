# Guardian's Allowance

Guardian's Allowance is a tax-free weekly payment for qualifying children or
young people whose parental circumstances meet the statutory conditions. This
model calculates full-rate cash from explicit, source-qualified facts. Verified
enacted rates go back to April 2006, and tax/benefit interactions are verified
for UK tax years 2024–2026. The model also includes the announced 2027–28 rate and projects rates from 2028
using CPI. It does not adjudicate orphan eligibility or infer it from household
relationships.

## Entitlement, exposure and cash

All three variables are annual and attach to a Person:

| Variable | Meaning | Default |
| --- | --- | --- |
| `is_entitled_to_guardians_allowance` | Actual legal entitlement of this individual, independently of cash receipt | `False` |
| `guardians_allowance_full_rate_child_weeks` | Nonnegative full-rate payable child-weeks at the represented tax year's annualised rate | `0` |
| `guardians_allowance` | Cash received by this person, calculated or entered directly | `0` |

Computed cash belongs to an entitled person who is also the cash recipient.
For 2026, a steady one-child 52-week exposure gives £22.95 × 52 = £1,193.40;
two such children give £2,386.80. A 26-week same-rate exposure gives £596.70.
These are annualised references, not a reconstruction of weekly payments
spanning an uprating date.

An ordinary direct cash input overrides calculation for the whole Person array,
including explicit zero. A lawful distinct payee can hold the cash while legal
entitlement remains on another person. Use authoritative direct cash for
prison-adjusted, frozen-abroad, mixed-rate or other exceptional payments. The
model does not subtract an aggregate imprisoned parent's maintenance payment
from a multi-child award. It adds no reported-zero sentinel or sparse mixing
of reported and calculated cells.

## Facts the caller must establish

The entitlement fact asserts a valid claim, Child Benefit entitlement for the
relevant child or qualifying young person, and the applicable parental,
adoption, parental-connection and saved-claim conditions. Child Benefit
entitlement is distinct from its cash payment: a high-income payment opt-out
does not by itself remove Guardian's Allowance entitlement.

These conditions come from [section 77 of the GB Act](https://www.legislation.gov.uk/ukpga/1992/4/section/77),
[section 77 of the Northern Ireland Act](https://www.legislation.gov.uk/ukpga/1992/7/section/77)
and the [Guardian's Allowance (General) Regulations 2003](https://www.legislation.gov.uk/uksi/2003/495).
They include prescribed missing-parent and prison or court-hospital cases,
not just both parents having died. The parental-connection test concerns the
relevant legal parent, not simply the guardian's present country or nationality.

The [2020 amendment](https://www.legislation.gov.uk/uksi/2020/297/regulation/7/made)
changed the domestic prison rule to a sentence of at least two years; the
prescribed overseas route retains its own remaining-sentence rule. The
[2025 amendment](https://www.legislation.gov.uk/uksi/2025/207/regulation/3/made)
removed the unmarried/unestablished-paternity and divorced-parent modifications
for new claims from 7 April 2025, with savings for claims made before that date
and subsequently awarded, including the specified later same-person/same-child
claims. Callers must establish the applicable route rather than infer it from
current relationships. [Claim backdating](https://www.legislation.gov.uk/uksi/2003/492/regulation/6)
and weekly maintenance or living-with conditions are also external facts.

## Verified rates and annual convention

| Tax year | Weekly full rate | Statutory commencement | Source |
| --- | --- | --- | --- |
| 2006 | £12.50 | 10 April 2006 | [SI 2006/957](https://www.legislation.gov.uk/uksi/2006/957/made) |
| 2007 | £12.95 | 9 April 2007 | [SI 2007/1054](https://www.legislation.gov.uk/uksi/2007/1054/made) |
| 2008 | £13.45 | 7 April 2008 | [SI 2008/798](https://www.legislation.gov.uk/uksi/2008/798/made) |
| 2009 | £14.10 | 6 April 2009 | [SI 2009/797](https://www.legislation.gov.uk/uksi/2009/797/made) |
| 2010 | £14.30 | 12 April 2010 | [SI 2010/978](https://www.legislation.gov.uk/uksi/2010/978/made) |
| 2011 | £14.75 | 11 April 2011 | [SI 2011/1029](https://www.legislation.gov.uk/uksi/2011/1029/made) |
| 2012 | £15.55 | 9 April 2012 | [SI 2012/834](https://www.legislation.gov.uk/uksi/2012/834/made) |
| 2013 | £15.90 | 8 April 2013 | [SI 2013/716](https://www.legislation.gov.uk/uksi/2013/716/made) |
| 2014 | £16.35 | 7 April 2014 | [SI 2014/828](https://www.legislation.gov.uk/uksi/2014/828/made) |
| 2015 | £16.55 | 6 April 2015 | [SI 2015/439](https://www.legislation.gov.uk/uksi/2015/439/made) |
| 2016 | £16.55 | No new order | The 2015 order |
| 2017 | £16.70 | 10 April 2017 | [SI 2017/406](https://www.legislation.gov.uk/uksi/2017/406/made) |
| 2018 | £17.20 | 9 April 2018 | [SI 2018/344](https://www.legislation.gov.uk/uksi/2018/344/made) |
| 2019 | £17.60 | 8 April 2019 | [SI 2019/252](https://www.legislation.gov.uk/uksi/2019/252/made) |
| 2020 | £17.90 | 6 April 2020 | [SI 2020/298](https://www.legislation.gov.uk/uksi/2020/298/made) |
| 2021 | £18.00 | 12 April 2021 | [SI 2021/156](https://www.legislation.gov.uk/uksi/2021/156/made) |
| 2022 | £18.55 | 11 April 2022 | [SI 2022/231](https://www.legislation.gov.uk/uksi/2022/231/made) |
| 2023 | £20.40 | 10 April 2023 | [SI 2023/237](https://www.legislation.gov.uk/uksi/2023/237/made) |
| 2024 | £21.75 | 8 April 2024 | [SI 2024/247](https://www.legislation.gov.uk/uksi/2024/247/made) |
| 2025 | £22.10 | 7 April 2025 | [SI 2025/292](https://www.legislation.gov.uk/uksi/2025/292/made) |
| 2026 | £22.95 | 6 April 2026 | [SI 2026/232](https://www.legislation.gov.uk/uksi/2026/232/made) |

The parameter keeps these enacted statutory dates. The existing annual tax-year
processor selects the rate at 30 April and exposes it at the tax year's January
label. Years before 2015 use the rate in force on 1 January. It does not blend weeks at different rates.

[HMRC's Budget 2026 Annex A](https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/annex-a-rates-and-allowances#child-benefit-and-guardians-allowance)
announces £23.75 a week for 2027–28.
[HMRC's deposited rates table](https://data.parliament.uk/DepositedPapers/Files/DEP2026-0642/2026-10-27_HMRC_Benefit_Uprating_-_for_HoC_Library.pdf#page=1)
proposes this weekly rate from 12 April 2027, and
[HMRC's rates and allowances table](https://www.gov.uk/government/publications/rates-and-allowances-tax-credits-child-benefit-and-guardians-allowance/tax-credits-child-benefit-and-guardians-allowance)
labels 2027–28 provisional. The raw parameter records the announced date;
no enacted 2027 uprating order is cited. The annual processor still selects
£23.75 at 30 April 2027 and exposes it at the January 2027 label, so 52
child-weeks give £1,235. Rates from 2028 are projections using
`gov.benefit_uprating_cpi`, which follows the previous September's CPI.
They do not extend verified statutory coverage beyond 2026.

For a year before 2007, enter the cash in `guardians_allowance`: weeks alone
stop the calculation with an error. Direct cash, including zero, remains authoritative in every year. A
historical cash entry alone makes no claim that historical programme
interactions have been validated.

## Tax, benefits and ownership

Guardian's Allowance is [exempt from Income Tax](https://www.legislation.gov.uk/ukpga/2003/1/section/677)
and is not subject to the High Income Child Benefit Charge. It is excluded
from the claimant's own assessable income for UC, Housing Benefit, Pension
Credit, Income Support and income-based JSA/ESA. Cash is included once in each
of the independent household-benefit, HBAI-benefit, HBAI-net-income and
government-spending totals.

Three tests of another kind do count the cash as income:

- the gross income that sets a working non-dependant's deduction from Housing
  Benefit or Council Tax Reduction. The rules list the payments to leave out,
  and Guardian's Allowance is not on the lists for either age group in any
  nation, for example [HB regulation 74(9)](https://www.legislation.gov.uk/uksi/2006/213/regulation/74)
  and [pension-age regulation 55(10)](https://www.legislation.gov.uk/uksi/2006/214/regulation/55).
  The model's working-age schemes for Kingston upon Thames, Merton, Newham,
  Oxford and Westminster work out a non-dependant's income separately and don't
  count it yet;
- the [Childcare Offer for Wales £100,000 limit](https://www.gov.wales/sites/default/files/publications/2023-04/atisn17333doc1.pdf#page=7),
  whose guidance names guardianship allowance;
- [Oxford's Council Tax Reduction](https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/4)
  for applicants on Universal Credit, which ignores Guardian's Allowance only
  for other applicants.

The cap exemptions follow **legal entitlement**, including nil cash:

- [UC regulation 83(1)(k)](https://www.legislation.gov.uk/uksi/2013/376/regulation/83)
  and [the Northern Ireland equivalent](https://www.legislation.gov.uk/nisr/2016/216/regulation/83)
  read an actual claimant. An excluded partner in a single-person claim or an
  unrelated benefit-unit member does not confer this exemption.
- [HB regulation 75F(1)(i)](https://www.legislation.gov.uk/uksi/2006/213/regulation/75F)
  and [NI regulation 73F(1)(ha)](https://www.legislation.gov.uk/nisr/2006/405/regulation/73F)
  read the claimant, partner or a responsible young person. The existing
  model's qualifying-young-person classification supplies that scope; another
  adult or a non-qualifying young person does not exempt the family.

The annual date switch retains false before 7 November 2016, so its first full
annual true value is 2017 under the April convention. This does not reconstruct
the 2016 part-year HB or UC assessment-period transition, or Northern Ireland's
historical UC rollout. Validated NI UC interactions here are 2024–2026.
Up to 2015–16 the allowance counts towards the cap, as Great Britain's Housing
Benefit regulation 75G and UC regulation 79(4) said until 7 November 2016. In
2016–17, the year of the change, the cap stays and the allowance isn't counted.
Northern Ireland's Housing Benefit cap counted it from 31 May to 6 November 2016.

## Data coverage

Cash must be disjoint from `miscellaneous_income` and any other reported
payment. Producers must remove any embedded duplicate before supplying these
facts; the model makes no guessed deduction from unrelated income. Missing
new inputs default to false/zero, which preserves old records but does not
establish that nobody in a dataset is entitled. This implementation adds no
national entitlement imputation, take-up estimate, data-release migration or
claim-date/residence adjudication.
