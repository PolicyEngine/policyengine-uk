# Pension annual allowance taper

[FA 2004 s. 228ZA](https://www.legislation.gov.uk/ukpga/2004/12/section/228ZA)
requires both adjusted income and threshold income to exceed their limits.
The threshold-income limit is the adjusted-income limit minus the standard
annual allowance. The reduction rounds down to a whole pound before it is
subtracted from the standard allowance, subject to the tapered minimum.

| Tax years | Adjusted-income limit | Threshold-income limit | Minimum allowance |
| --- | ---: | ---: | ---: |
| 2016–17 to 2019–20 | £150,000 | £110,000 | £10,000 |
| 2020–21 to 2022–23 | £240,000 | £200,000 | £4,000 |
| From 2023–24 | £260,000 | £200,000 | £10,000 |

The taper starts in 2016–17 under [Finance (No. 2) Act 2015, Schedule 4,
paragraph 10](https://www.legislation.gov.uk/ukpga/2015/33/schedule/4/paragraph/10).
[Finance Act 2020 s. 22](https://www.legislation.gov.uk/ukpga/2020/14/section/22)
and [Finance (No. 2) Act 2023 s. 22](https://www.legislation.gov.uk/ukpga/2023/30/section/22)
set the later limits. The original reduction multiplier is the standard
allowance less £10,000, divided by £60,000: one half with the statutory
£40,000 standard. From 2020–21 the multiplier is expressly one half.

## Money purchase annual allowance

Someone who has flexibly accessed a pension (`has_flexibly_accessed_pension`,
an input that defaults to no) has a second limit on money purchase input:
£10,000 in 2016–17, £4,000 from 2017–18 to 2022–23 and £10,000 from 2023–24.
Above it the chargeable amount is the larger of the default amount and the
alternative one ([FA 2004 s. 227B](https://www.legislation.gov.uk/ukpga/2004/12/section/227B)):
money purchase input over the limit, plus defined-benefit input over the annual
allowance less the limit. Unused allowance brought forward raises the annual
allowance, so it covers only the defined-benefit part.

The model counts the whole year's money purchase input, although in the year of
first access only later contributions count. It estimates unused allowance from
earlier years as it does for everyone else, without the s. 228A(8) change for
years when the alternative amount applied. It leaves out hybrid arrangements
(s. 227D) and 2015–16, when the limit applied to two parts of the year (s. 228C).

## Model income conventions

The model's `net_income` includes income before pension relief; that relief
is deducted separately through `allowances`. Employee contributions represent
net pay and personal contributions represent gross relief at source (RAS).
Both annual-allowance income tests use
[`annual_allowance_net_income`](../../policyengine_uk/utils/pensions.py).
This shared helper retains the model's net-income convention before separately
modeled pension relief and applies net-pay/trading-loss ordering to actual
income and member payments. The NICs-only excess never enters these amounts;
a positive supplied legacy ordinary return is actual pay/member payment.
Accordingly:

- `pension_annual_allowance_adjusted_income` adds the total pension input
  amount to that reconstructed income, then subtracts the individual's actual
  own contributions. The helper retains the s. 228ZA(4)(c) net-pay relief
  add-back after limiting trading losses to income remaining after net pay.
  Employer contributions and salary sacrifice are included. Relievable RAS
  contributions made before age 75 do not
  reduce adjusted income.
- `pension_annual_allowance_threshold_income` starts from the same
  reconstructed income, deducts pension relief recomputed on actual earnings
  and contributions, then adds back relevant salary sacrifice. The relief
  deduction combines the net-pay employment-income deduction under
  [FA 2004 s. 193(2)](https://www.legislation.gov.uk/ukpga/2004/12/section/193)
  and the gross RAS deduction
  under s. 228ZA(5)(c).
- Both measures exclude `pension_annual_allowance_taxable_lump_sum_death_benefits`.
  This input must already be included in income elsewhere, such as private
  pension income; it does not itself add income to the taxable base.

Current-year trading-loss relief is income-dependent: the helper rebuilds
adjusted total income and the [ITA 2007 s. 24A relief
cap](https://www.legislation.gov.uk/ukpga/2007/3/section/24A) from actual earnings
and member contributions, including the add-back for trading losses brought
forward. Pension relief in this rebuilt cap uses the same RAS-aware helper
as the income tests: [FA 2004 ss. 190(3) and
191(7)](https://www.legislation.gov.uk/ukpga/2004/12/section/191) reserve the
basic-amount uplift above earnings for RAS contributions. Pure net-pay
payments receive relief only up to earnings, and no member relief applies
from age 75. It then limits [s. 64 loss
relief](https://www.legislation.gov.uk/ukpga/2007/3/section/64) to that cap and
the actual income available after relievable net-pay contributions, within
the earnings relief limit and before age 75. Section 193(2) takes net-pay
contributions out of employment income itself; only the excess under
s. 193(4) or (6) is a Step 2 deduction.
[ITA 2007 s. 25(4)](https://www.legislation.gov.uk/ukpga/2007/3/section/25)
prevents Step 2 relief from exceeding the remaining income. This limit
applies in every model year, including before the NICs cap begins in 2029.
It can therefore change pre-2029 allowances for people whose trading-loss
relief is limited by income and who make relievable net-pay contributions.
The helper replaces the original loss with the loss allowed after relievable
net pay. Threshold income deducts [FA 2004 ss. 188–191 pension
relief](https://www.legislation.gov.uk/ukpga/2004/12/section/188) on actual
earnings and contributions.

Ordinary pension relief, the ordinary `adjusted_total_income` and both income
tests take relevant UK earnings
([s. 189(2)](https://www.legislation.gov.uk/ukpga/2004/12/section/189)) from
one helper, `relevant_uk_earnings`: employment income chargeable to income
tax, which is net taxable earnings ([ITEPA 2003 ss. 9(2) and
11](https://www.legislation.gov.uk/ukpga/2003/1/section/11)), so pay and
employer-paid taxable statutory pay less allowable expenses; and trading
profits after capital allowances and the trading allowance but before losses
brought forward. The pension deductions that s. 327(5) also lists are the
relief these earnings limit, so they are not taken off.

An explicitly supplied `adjusted_net_income` is authoritative. For this input
path, the helper restores gross Gift Aid and pension relief recomputed on
actual contributions and earnings. It does not remove an actual supplied
ordinary return or reconstruct trading-loss relief: the supplied ANI already
determines the income after those losses. The annual-allowance base is
independent of the NICs cap on this path too.

Other modeled deductions retain their existing treatment: brought-forward
trade losses, capital allowances and the trading allowance depend on trading
profits. Property finance-cost relief is a downstream tax reducer. Gift Aid's
adjusted-net-income deduction and rate-limit extension do not reduce either
annual-allowance income measure. When ANI is supplied, the helper restores
those ANI deductions, including the separate ITA 2007 s. 58 pension
deduction. Charitable investment gifts and
`other_deductions` remain in `allowances`; their statutory Step 2 treatment is
an existing gap shared with adjusted net income.

## Inputs and data limits

Arrangements made on or after **9 July 2015** are relevant salary sacrifice
under s. 228ZA(6). The default treats actual salary sacrifice as relevant
because the survey does not record arrangement dates. Supply
`pension_contributions_via_salary_sacrifice_pre_2015` for the part attributable
to earlier arrangements. Its exclusion is limited to full salary sacrifice
before the NICs exemption cap: that cap does not limit the s. 228ZA add-back.
Bonus sacrifice (`pension_contributions_via_bonus_sacrifice`) is a relevant
flexible remuneration arrangement under the same subsection and is added back
with salary sacrifice; the pre-2015 input is a share of their sum.
Flexible remuneration not
represented by these contribution inputs needs an explicit threshold-income
override.

`pension_contributions_for_annual_allowance` is the shared pension input amount
used by both the taper and the charge. The default DC input includes member
contributions made before age 75, employer contributions and full actual
salary sacrifice. Under [s. 233](https://www.legislation.gov.uk/ukpga/2004/12/section/233)
and [s. 188(3)(a)](https://www.legislation.gov.uk/ukpga/2004/12/section/188),
member contributions made at 75 or over are excluded; employer contributions
still count. The model reads age on **6 October** for the whole year. In the
year of a 75th birthday, member payments are therefore included or excluded
for the whole year according to age on that date; payments are not split at
the birthday. Contributions before 75 that exceed the earnings relief limit
still count. Adjusted income subtracts all actual member contributions under
s. 228ZA(4)(d)(ii), including those excluded from the post-75 DC input.
Defined-benefit
arrangements are counted separately; see the last section. Supplying
`pension_contributions_for_annual_allowance` itself overrides the whole total.
The model does not reconstruct overseas adjustments or anti-avoidance
arrangements under s. 228ZB.

[The NICs Act 2026](https://www.legislation.gov.uk/ukpga/2026/15/enacted)
changes NICs treatment without changing s. 228ZA. From 2029, the model includes
sacrifice above the NICs exemption cap only in Class 1 earnings through
`salary_sacrifice_pension_ni_excess`. It does not create ordinary pay or member
contributions. The legacy `salary_sacrifice_returned_to_income` defaults to
zero; a positive explicit input represents actual ordinary pay/member payment
and is retained in the AA calculations. Pension relief preserves the
basic RAS amount even when cash earnings are below £3,600 and gives no member
relief from age 75. The DC input keeps the full employer sacrifice at every
age. The threshold-income add-back uses the full
sacrifice before the NICs cap. The separate employer-cost wage
response can still change income; it is held fixed when testing the cap's
statutory effect.

With the separate wage response held fixed, the cap does not change ordinary
pay, member payments, ANI or the personal allowance. Cap-invariance checks
cover those paths alongside the two taper incomes, pension input, allowance
and charge. Actual NI liability changes through the existing Class 1 curves.

The taxable death-benefit and grandfathered-sacrifice inputs default to zero.
Pension relief retains the model's aggregate earnings cap and allocation
conventions. Historical years use calendar-year proxies for the named tax
years.

**2015–16.** [FA 2004 s. 228C](https://www.legislation.gov.uk/ukpga/2004/12/section/228C)
splits that year in two. The allowance is £80,000 for input to 8 July 2015, then
nil plus up to £40,000 of what was left, with one charge on the two chargeable
amounts together. `pension_annual_allowance_chargeable_amount` applies this to
the year's input, divided by `pension_input_share_before_9_july_2015` (94 of 366
days by default). `pension_annual_allowance` still reports £40,000 for the year, and both
parts follow it: the first part has twice that amount, and the most that
carries over is once that amount. So a reform to the standard allowance
changes both.
The model does not adjust for pension input periods that began before 6 April
2015, or for the unused 2015–16 allowance used in later years.

## Survey data: defined benefits and carry forward

Surveys record contributions paid this year. Two statutory amounts need more:
the pension input amount of a defined-benefit arrangement, and unused
allowance carried forward from earlier years.

**Defined benefits.** A defined-benefit arrangement's pension input amount is
the increase in the value of the member's rights over the year
([s. 234](https://www.legislation.gov.uk/ukpga/2004/12/section/234)): 16 times
the annual pension, plus any separate lump sum, at the end less the same at the
start, with the start raised by CPI
([s. 235](https://www.legislation.gov.uk/ukpga/2004/12/section/235)). It is not
the cash paid in.

- `defined_benefit_pension_share` (an input from 0 to 1, default nil) is the
  share of the person's workplace contributions (employer, net pay and salary
  sacrifice) paid into defined-benefit arrangements. Personal (relief at
  source) contributions are money purchase.
- `defined_benefit_pension_input_amount` replaces those contributions in
  `pension_contributions_for_annual_allowance`. Supply it where it is known,
  as on a pension savings statement, with the share of the contributions that
  fund it: contributions outside the share also count as money purchase
  input. Otherwise it is the contributions times
  `gov.simulation.pensions.defined_benefit_input_per_contribution`, which is
  1. In the four largest public service schemes in 2024-25 the input of an
  active member with ten years' service is 0.8 to 1.2 times employer and
  member contributions together (the parameter file gives the figures), and
  survey employer contributions drawn from regular contribution rates leave
  out deficit repair payments.
- With the default share of nil, every contribution is counted as money
  purchase input, as before. With the ratio at 1, a supplied share alone
  changes the input only for net-pay contributions to a defined-benefit
  scheme from age 75, which now count, since the defined-benefit input has
  no age limit. Results move only once data supplies a valued input amount.

**Carry forward.** [s. 228A](https://www.legislation.gov.uk/ukpga/2004/12/section/228A)
adds the allowance left unused in each of the three previous tax years in
which the person was a scheme member, earliest first. `unused_pension_annual_allowance`
can be supplied for a year. A supplied or stored value applies to that year
only: the window of years moves on, so dataset projection does not copy it
into later years (`YEAR_SPECIFIC_INPUTS` in `data/economic_assumptions.py`),
which use the estimate. From 2020-21 it otherwise defaults to an estimate:

- In each of the five previous years, the pension input amount was this
  year's times `gov.simulation.pensions.prior_year_input_ratio` (1), and the
  incomes tested for that year's taper were this year's, each deflated by
  average earnings growth.
- Each year's allowance follows that year's parameters, tapered on those
  incomes. Each year's excess uses the unused allowance of the three years
  before it, earliest first (s. 228A(7)), and the unused allowance of the
  three years before this one is carried forward.
- A person with pension input this year is taken to have been a scheme member
  in each of those years; with none, nothing is carried forward.

With a ratio of 1 the estimate matters mainly where the allowance has risen,
as it did to £60,000 in 2023-24, or where pay has grown. A ratio of 0, no input
in earlier years, gives the most there could be. The ratio of 1 is a
convention, since HMRC publishes no statistics on carry forward. Real
excesses are often lumpy (a defined-benefit promotion, a one-off
contribution), so a steady history probably understates carry forward.

**Against HMRC.** HMRC's Private pension statistics (July 2026) count 30,440
individuals reporting contributions above their allowance through Self
Assessment in 2024-25 (provisional, Table 7), after carry forward, and
estimate annual allowance charges of £0.3bn (Table 6). On the certified
Enhanced FRS the model's 2024 count and charge are several times these,
because the dataset imputes employer contributions as three times employee
contributions ([policyengine-uk-data#606](https://github.com/PolicyEngine/policyengine-uk-data/issues/606)).
With employer contributions at a third of their stored values, the count,
the charge and the chargeable amount (against Table 7's £672m of excess) all
fall within half to one and a half times HMRC's figures.
`tests/microsimulation/test_annual_allowance_against_hmrc.py` checks all three
against that band, as a strict expected failure until the data is fixed.
