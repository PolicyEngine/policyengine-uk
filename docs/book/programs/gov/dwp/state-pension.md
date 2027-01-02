# State Pension

The State Pension is modelled in PolicyEngine UK as six composable
person-level variables, summed into the `state_pension` aggregate that
flows into household benefits. This page describes the current model
and the residual aggregate gap against OBR outturn tracked under
[#1632](https://github.com/PolicyEngine/policyengine-uk/issues/1632).

## Components

Six variables under `gov/dwp/`:

- **`basic_state_pension`** — the pre-2016 flat-rate State Pension paid
  to people who reached State Pension age before 6 April 2016
  (`state_pension_type == BASIC`). Pro-rated by `state_pension_reported`
  against the data-year maximum so partial NI records get the right
  partial rate.
- **`new_state_pension`** — the post-2016 flat-rate State Pension paid
  to people who reached State Pension age on or after 6 April 2016
  (`state_pension_type == NEW`). Same pro-rating logic.
- **`additional_state_pension`** — the earnings-related top-up:
  - For `BASIC` recipients, this is SERPS / S2P (the pre-2016 State
    Earnings-Related / State Second Pension).
  - For `NEW` recipients, this is the **Protected Payment** — pre-2016
    accrual that exceeds the new flat rate, folded into NSP under
    current law but tracked separately in PolicyEngine so the reform
    surface stays clean.
  - By default, both are the reported weekly amount above the type's full
    rate in the data year, `max(reported - flat_max_for_type, 0)`, uprated by
    September CPI as described below and multiplied by `WEEKS_IN_YEAR`. A
    supplied split of the person's own type can put part of the report below
    that rate on the add-on.
- **`state_pension_age_addition`** — the age addition: 25p a week
  (`gov.dwp.state_pension.age_addition.amount`) for a person over the age of
  80 (`age_addition.age`) who is entitled to a retirement pension under the
  Social Security Contributions and Benefits Act 1992
  ([s.79](https://www.legislation.gov.uk/ukpga/1992/4/section/79) and
  [Sch 4 Part III para 8](https://www.legislation.gov.uk/ukpga/1992/4/schedule/4)),
  read as a `BASIC` type with a State Pension reported in the data year. It
  is never uprated: each Up-rating Order excludes it (for example
  [SI 2026/148 art 3(2)(a)](https://www.legislation.gov.uk/uksi/2026/148/article/3/made)).
  A new State Pension gets none, because s.79(1) covers only a retirement
  pension "under this Act", words the Pensions Act 2014 inserted
  ([Sch 12 para 85](https://www.legislation.gov.uk/ukpga/2014/19/schedule/12/paragraph/85)).
  A person is over an age once they have attained it (SSCBA 1992 s.173).
  The model reads age on 6 October, the middle of the fiscal year, as it
  does for State Pension age, so a person who turns 80 by then gets the
  year's £13 in full and one who turns 80 later in the year gets none until
  the next.

- **`category_d_state_pension`** — the separate D balance from the opt-in
  financial assessment below; zero as an unidentified component in reported mode.
- **`state_pension_deferral_increase`** — the annual increase for claiming late.

## Claiming a State Pension late

What to enter depends on what you know about the pension:

| You know | `state_pension_reported` | `state_pension_weeks_deferred` |
|---|---|---|
| The total in payment, as in a survey, or an amount whose parts you don't know | The total | 0, or nothing |
| The pension before the increase, made up only of basic, additional or new State Pension | That amount for the year, with any age addition | The qualifying weeks at claim |
| A pension with graduated retirement benefit or a Category D balance in it | The total in payment | 0 |
| A pension whose rate changed during deferral other than by annual uprating | The total in payment | 0 |
| A pension put off partly before 6 April 2005 and calculated for a later year | The total in payment | 0 |

Enter each person's total for the year it was observed. For example, £11,973
in 2025-26 represents the full new pension of £230.25 a week. In 2026-27
the same share pays £241.30 × 52, or £12,547.60. A later report replaces
that person's earlier amount, even when the replacement is zero. A partner's
entry leaves it alone. Enter any included annual late-claim increase as
`state_pension_increase_in_payment` so that it follows prices separately.

In a household entered by hand, a birth date in the report year identifies
the pension type in later years and dates the 25p age addition in the report.
A birth date entered for the calculation year takes precedence for the type.
If the earlier birth date conflicts with an age entered for the calculation
year, the model keeps that age and infers the type from it. The calculation
year still needs an age high enough for a pension. The default age is 40.
An earlier age stays fixed unless updated. Without a report-year age or
birth date, the model dates the report from the calculation year when an
age is entered there.

The pension age timetable starts on 19 July 1995. Annual reports before
that date count as basic pensions. For reports before 2002 the model uses
the first available full rate (£75.50 a week in 2002) to estimate the share.

With zero weeks the model adds no further increase. With weeks it
adds an increase on the whole reported amount apart from the age addition, so
weeks entered beside a total that already includes the increase count it
twice. Entering `state_pension` directly overrides the whole calculation.
Pension Credit and Universal Credit include the increase through the same
State Pension total.

For a new pension, count qualifying weeks after excluding days of Pension
Credit, Income Support, income-related ESA, income-based JSA, Universal Credit,
Carer's Allowance, Carer Support Payment, unemployability supplement, Severe
Disablement Allowance, Widow's Pension, Widowed Mother's Allowance or Incapacity
Benefit. Also exclude days when a spouse, civil partner or someone living with
the claimant received an increase in one of these benefits for them, and days
when imprisonment prevented payment. Count a remaining part week as a whole
week under [regulations 11 and 12](https://www.legislation.gov.uk/uksi/2015/173/regulation/11).
The model takes this count as given.

[Section 17](https://www.legislation.gov.uk/ukpga/2014/19/section/17) and
[regulation 10](https://www.legislation.gov.uk/uksi/2015/173/regulation/10)
give 1/9 of 1% per week on the pension at the end of deferral, including
protected payments. Below 1% nothing is due. For 52 weeks at £241.30,
£241.30 × 52 ÷ 900 gives £13.94 a week, or £724.88 over 52 weeks. Rounding
the weekly increase to the nearest penny, with half pennies rounded up, is
a modelling choice for the new State Pension.

For a Category A or B pension, enter one week per six qualifying days.
[Sundays are excluded](https://www.legislation.gov.uk/uksi/1979/642/regulation/4),
so a full qualifying week gives one increment. Apply that regulation's
benefit and custody exclusions, including the partner's Income Support,
income-based JSA, Pension Credit, income-related ESA or Universal Credit.
[Schedule 5](https://www.legislation.gov.uk/ukpga/1992/4/schedule/5)
gives 1/5 of 1% per increment on the basic and additional pension, excluding
the age addition. Before 6 April 2005 it gave
[1/7 of 1%](https://www.legislation.gov.uk/ukpga/1992/4/schedule/5/enacted).
The model uses the rate of the year for all the weeks entered, though weeks
before that date keep 1/7 in a later award. Round each increment to pennies, half up, then check
that the sum reaches 1%. After at least 12 months, enter weeks only if
the claimant chose the increase. The model omits the alternative lump sum,
arrears, changes of entitlement during deferral and graduated benefit
calculations. Assessed Category D cases remain outside this calculation.

The result is a full year's award at claim. Later increases follow prices
under [section 150](https://www.legislation.gov.uk/ukpga/1992/5/section/150).
The model has no claim date or separate history of awards. **Weeks carry
forward until you enter 0 for a later year.** With the original pension
report and weeks carried forward, the model applies September price growth
to the increase at claim. It rounds the new pension's weekly award to
pennies. For the basic pension it raises the sum of rounded increments.
Entering weeks
again, even the same number, calculates a fresh award on that year's rate.
In a year in which you enter weeks for one person, enter them for everybody:
a person left out has zero weeks.

For example, enter 52 weeks and £12,547.60 for 2026. With no new inputs in
2027, the weekly award rises to £14.43, giving (£250.70 + £14.43) × 52
= £13,786.76. A declared annual increase follows prices without weekly
rounding, giving £13,036.40 + £724.88 × 1.035 = £13,786.65. If you report
that total in 2027, enter 0 for `state_pension_weeks_deferred` or declare
the included increase. Otherwise the model adds £15.32 × 52 = £796.64
and pays £14,583.29.

## Assessed Category D awards (from 2026–27)

An optional household route calculates the financial Category D balance for
complete assessed facts. It supports ordinary cases in Great Britain and
Northern Ireland with no other retirement pension or a Category A or B pension,
with stable facts for all 52 modelled weeks of the fiscal year, from 2026–27
onward. It does not infer entitlement from survey receipts.

Set `state_pension_use_assessed_category_d` to true only when the pension
components are known, including known zeros. Supply annual amounts for
`category_d_state_pension_assessed_basic` (unincremented A/B basic pension) and
`category_d_state_pension_assessed_additional` (additional pension and graduated
retirement benefit). Both exclude D and the age addition. Supply them for each
year: an amount carried into a later year is not uprated, while the D rate is,
which would overstate the D balance. A reform to the full basic rate does not
change them either.

One limit comes from how the model stores inputs, not from this route: don't
supply `basic_state_pension`, `additional_state_pension` or
`state_pension_age_addition` directly in a household that also has an assessed
person. An input given for some people is stored as zero for the others, so the
assessed person's own amount becomes zero and the total is too low.

The separate `category_d_state_pension_assessed_conditions_met` input records an
external assessment of prescribed residence, an effective claim or claim waiver,
payment commencement, survival and stable full-year facts. Residence means at
least 10 years in Great Britain within the prescribed continuous 20-year window
and the ordinary-residence condition
([SI 1979/642 reg 10](https://www.legislation.gov.uk/uksi/1979/642/regulation/10)).
The claim requirement is waived for someone ordinarily resident there on their
80th birthday who is currently receiving another retirement pension; that receipt
need not have begun by their birthday
([SI 1987/1968 reg 3(1)(b)](https://www.legislation.gov.uk/uksi/1987/1968/regulation/3)).
An intention to claim does not establish payment.

Northern Ireland has its own Act with the same test
([SSCB(NI)A 1992 s78](https://www.legislation.gov.uk/ukpga/1992/7/section/78))
and the same rates
([SR (NI) 2026/59, Schedule 1](https://www.legislation.gov.uk/nisr/2026/59/schedule/1/made)).
Its residence condition is in
[SR (NI) 1979/243 reg 10](https://www.legislation.gov.uk/nisr/1979/243/contents/made).
The model does not test residence, so the assessment must apply the rule for
the place of claim.

The model independently checks age 80 and State Pension age before 6 April 2016
([SSCBA 1992 s78](https://www.legislation.gov.uk/ukpga/1992/4/section/78)).
It reads annual age on 6 October, so the full-year external assessment must
additionally confirm that the person was already 80 before the first payable
week. A birthday, commencement, death or component change during the year is
outside this route.

The weekly D amount is £110.75 from 6 April 2026
([SI 2026/148, Schedule 1](https://www.legislation.gov.uk/uksi/2026/148/schedule/1/made)).
For later years, the model projects the weekly rate from the previous year's
rate by the triple lock, rounded to the nearest 5p using the same projection as
the basic State Pension. For 2027–28, £110.75 × 1.039 = £115.06925 rounds to
£115.05, or £5,982.60 for 52 weeks. This matches DWP's
[proposed 2027–28 rate](https://www.gov.uk/government/publications/benefit-and-pension-rates-2027-to-2028/proposed-benefit-and-pension-rates-2027-to-2028#state-pension).
The model treats this as a projection until the Up-rating Order is enacted.
[SSAA 1992 s150A(1)(b), (2), (4) and (8)](https://www.legislation.gov.uk/ukpga/1992/5/section/150A)
subjects the Category D amount to the earnings review and rounding discretion.

The annual D balance is the positive difference between that year's weekly D
rate × 52 and the known annual A/B basic pension. Additional pension and
graduated retirement benefit do not reduce that balance within the supported overlap scope
([SI 1979/597 reg 4](https://www.legislation.gov.uk/uksi/1979/597/regulation/4)).
The assessed components replace the reported allocation for that person.
A reported total may already contain D and supplies no extra money in this mode.
The model neither checks nor uses that person's report or supplied State Pension
split; other people in the same simulation keep theirs.
New State Pension is zero in this source contract.

D stays separate as `category_d_state_pension`; `state_pension` includes it once
alongside A/B basic, additional/GRB and a single age addition. A D-only recipient
gets the £13 annual age addition even without a reported pension. The existing
canonical pension then enters taxable income, Pension Credit income and the
household budget. A directly supplied final `state_pension` retains the engine's
input precedence over the calculated components.

Selecting this mode before model year 2026 raises an error, which may occur
during simulation construction when an initial calculation reads the pension.
The assessment capability starts at model year 2026. Category D existed earlier;
this route does not assess historical entitlement. Later years use projected
rates after the last enacted rate. The route excludes Category C
elections, GMP-linked or deferral increments, international residence provisions,
other overlapping personal-benefit cases and partial-year calculations. These
remain part of [#2339](https://github.com/PolicyEngine/policyengine-uk/issues/2339).
With the mode off, D is not separately identified and the reported route remains
available for all its existing years.

## Reported receipts

The default reported route uses the State Pension in payment. For Family Resources
Survey respondents, `state_pension_reported` is the benefits table's weekly
State Pension amount (benefit code 5) times 52, and policyengine-uk-data maps
no separate code for the age addition (`datasets/frs.py`), so the model
assumes the reported amount of a basic State Pension recipient over 80
includes it. `state_pension_reported_excluding_age_addition` takes the data
year's addition off, at the legislated 25p from 80, and the other three
components split what is left. The addition is part of `state_pension`, so
it is taxed and means-tested as the pension is. It is an increase of the
pension (s.79(1)), so the model taxes it with the pension it increases:
[ITEPA 2003 s.577](https://www.legislation.gov.uk/ukpga/2003/1/section/577)
charges the retirement pensions under SSCBA 1992 ss.44, 48A to 48BB, 51 and
78 as pension income, without naming s.79, and s.677 does not exempt the age
addition (the pre-2003 charge in ICTA 1988 s.617(1) reached every benefit
under Parts II to IV of the 1992 Act not excepted, and the age addition was
not excepted). Pension Credit counts it as retirement pension income
([State Pension Credit Act 2002 s.16(1)(e)](https://www.legislation.gov.uk/ukpga/2002/16/section/16)),
as do Universal Credit (Universal Credit Regulations 2013 regs 66(1)(a) and 67) and
pension-age Housing Benefit (Housing Benefit (State Pension Credit)
Regulations 2006 reg 29(1)(c)). It never reduces Carer's Allowance: an age
addition is adjusted only by reference to another age addition
([Overlapping Benefits Regulations 1979 reg 4(3)](https://www.legislation.gov.uk/uksi/1979/597/regulation/4)
and Sch 1 row 4), so `overlapping_state_pension` leaves it out. It does
reduce Scotland's Carer Support Payment: that payment overlaps with a
Retirement Pension, defined as "a pension payable under Part II and Part III
of the 1992 Act, excluding any additional pension or graduated retirement
benefit"
([SSI 2023/302 reg 16(3)(a) and (6)](https://www.legislation.gov.uk/ssi/2023/302/regulation/16)),
and the age addition is in Part III. So
`carer_support_payment_overlapping_state_pension` keeps it in.

Two edges. A basic State Pension recipient over 80 whose reported amount is
below the addition (under 25p a week) has a reported amount of nil once the
addition is taken off, and is paid the £13 a year, which is more than they
reported. And the contributed `gov.contrib.cec.state_pension_increase`
reform scales `state_pension` as a whole, age addition included, although no
Up-rating Order raises the age addition.

By default, basic, new and additional State Pension split the amount a person
reported in the data year (the dataset's first year), less any age addition,
by the person's `state_pension_type` in the year simulated, for anyone over
State Pension age:

- The part up to that type's full rate in the data year is basic or new
  State Pension. It is uprated by the type's full rate: the year's over the
  data year's.
- The part above it is additional State Pension. It is uprated by September
  CPI: `gov.economic_assumptions.indices.september_cpi_uprating` in the year
  over the data year.

That follows the law. Each year's Up-rating Order applies the triple lock to
the full rates; the statutory minimum is earnings growth
([Social Security Administration Act 1992 s.150A](https://www.legislation.gov.uk/ukpga/1992/5/section/150A)). The Order raises
additional pensions (s.150(1)(c)), increments for deferring the pension and
the amounts of new State Pension above the full rate (protected payments,
s.151A) by the September CPI of the year before. In April 2026 the full
rates rose 4.8% and the rest 3.8%
([Social Security Benefits Up-rating Order 2026](https://www.legislation.gov.uk/uksi/2026/148/made),
articles 4(2), 4(3), 6(1) and 6(3)); in April 2025, 4.1% and 1.7%
([2025 Order](https://www.legislation.gov.uk/uksi/2025/295/made), the same
articles). Graduated retirement benefit, paid with the pension, also rose by
September CPI (article 11 of each Order). Until the fix for
[#1941](https://github.com/PolicyEngine/policyengine-uk/issues/1941) the
model uprated the part above the full rate by the full rate too.

For the years the Up-rating Orders cover (to April 2026), the model
uses each Order's percentage. Rounding the price index to five decimal
places can shift the annual amount by a few pence. For later years the Act sets a
floor, not a rate: the Order must raise additional pensions "by a percentage
not less than" the rise in prices (s.150(2)), and protected payments by no
less (s.151A(3)). The model uses September CPI for that floor.
A reform that raises the part above the full rate by
more has no parameter to set; it needs a reform to this variable.

To separate additional pension below the full rate, supply
`state_pension_flat_share`, `state_pension_addon_weekly_base` and
`state_pension_split_type` (BASIC, NEW or NONE) for the person's report year
or the dataset's first year. A small basic pension combined with a larger
additional pension also needs this split. For £50 a week of additional pension alone, enter a share
of 0, a weekly add-on of 50 and type BASIC. Without the split the model
treats the £50 as a partial basic pension and raises it with the basic rate.
The share times that year's legislated weekly rate plus the weekly add-on
must match the weekly report less any age addition, allowing for rounding.
The person must have reached State Pension age by the end of that year (5
April) and have the fitted BASIC or NEW type both then and in the simulated
year. In a household,
whole ages alone can leave the scheme uncertain for men born around 6 April
1951 and women born around 6 April 1953. A complete split that matches the
report resolves that uncertainty. A birth date, a fractional age or the months
since the last birthday, entered for the simulated year or the report year,
takes precedence. A birth date from 6 April on, entered for any year, rules a
BASIC split out.
If the checks fail, the model uses the default split for that person.
It warns about mismatched
types and amounts on positive reports. Use NOT_SUPPLIED with two zeros for
someone without a split. Invalid amounts raise an error. In a household
entered by hand, the report and the type settle the other half of a split
from an earlier year. Without a matching type, half a split is ignored with a
warning.
Entering only one of the two amounts stops the calculation in the report
year itself and in a dataset. A stored, redefined or abolished component
takes precedence and disables the split for that period, so half a split
then stops nothing. After raw holder edits or deletions,
call `simulation.reset_calculations()` before calculating again.

So a reform to the full rates, or to the triple lock, moves only basic and
new State Pension. A reform that sets a full rate to zero leaves additional
pensions and protected payments in place; `gov.contrib.abolish_state_pension`
removes all State Pension. The September CPI index is read from the
simulation's own parameters, so a scenario applied before the data load that
changes September CPI, or the calendar-year CPI growth its forecast follows,
moves the part above the full rate.

Survey ages are held fixed in the years a dataset is projected to, so a
record's birth cohort moves one year later for each year projected, and its
type can change: a man aged 75 in the 2024-25 data reached State Pension age
in 2014, on the basic State Pension, but a man aged 75 in 2030-31 reached it
in 2021, on the new State Pension. Until the fix for
[#1921](https://github.com/PolicyEngine/policyengine-uk/issues/1921),
`additional_state_pension` used the data year's type while the other two
used the year's, so for records like his the part of the reported amount
between the basic and new flat rates was paid twice. The records keep their
reported amounts: a record that moves to a new State Pension cohort is not
given a new State Pension award. That is one reason the model's State
Pension per recipient grows more slowly than DWP's (see Known aggregate gap
below).

The flag-up split (`state_pension_type`) is settled by [PR #1618](https://github.com/PolicyEngine/policyengine-uk/pull/1618):
classification is based on whether the person reaches State Pension age
before or on/after 6 April 2016. A computed `state_pension_type` is `NONE`
below State Pension age, so no component is paid there.

## State Pension age

State Pension age depends on date of birth. Pensions Act 1995 Schedule 4
paragraph 1 sets it for each birth period, either as an age or as the day
on which it is attained, and the Pensions Act 2014 s.26 raises it from 66
to 67 for people born on or after 6 April 1960: 66 years and 1 to 11
months for births from 6 April 1960 to 5 March 1961, and 67 from 6 March
1961. The parameters under `gov/dwp/state_pension/age/` encode that
timetable row by row:

- `age_by_birth_date` — the age, in months, by date of birth (women, and
  men born on or after 6 December 1953);
- `day_by_birth_date` — the day, where the statute sets a day instead;
- `male/age` and `male/born_before` — rule (1): men born before 6
  December 1953 attain it at 65.

A person attains State Pension age on the later of the two. The model
places each person's date of birth with `age` and
`months_since_last_birthday`, which counts months since their last
birthday on 6 October, the middle of the fiscal year. `date_of_birth` holds
the resulting day (as a YYYYMMDD number), which other date-of-birth rules
also read, such as the 6 April 2017 cutoffs in Universal Credit, Child Tax
Credit and Pension Credit:

- `state_pension_age` is the person's own State Pension age;
- `months_since_state_pension_age` is how long before 6 October they
  attained it (negative if later);
- `is_SP_age` is whether they have attained it by 6 October, so are over
  it for most of the year.

Simulations of a household situation take a whole age to be the middle of
the year of age (six months since the birthday); a fractional age is read as
the exact age on 6 October, overriding `months_since_last_birthday` even
when another person supplies birthday months. The default implies a birth
date of 6 April: an entered age of 66 is above State Pension age at the
6 October check in 2026-27 and below it in 2027-28. Set a fractional age
or `months_since_last_birthday` to specify a different inferred birth date,
or set `date_of_birth` directly (a YYYYMMDD number, with `age` as the age on
6 October): `state_pension_age`, `months_since_state_pension_age`,
`is_SP_age`, the State Pension Credit qualifying age and its attainment, and
the Savings Credit age test then all follow that day. A value that is not a
calendar date, or that gives a different age, raises an error.
Survey microdata records whole years only, so in
simulations built from data, including a region or constituency filtered
from it, each single year of age and sex is spread evenly over the year by
weight, and `filter_dataset` carries each person's place into a household it
extracts. The weighted share of each age over State Pension age then matches
the statute: three quarters of 66-year-olds in 2026-27, a quarter in 2027-28
and none from 2028-29.

Other programmes test State Pension age in two ways:

- **The qualifying age for State Pension Credit** (State Pension Credit Act
  2002 s.1(6)) is a woman's State Pension age, and for a man the State
  Pension age of a woman born on the same day. `state_pension_credit_qualifying_age`
  applies the timetable without rule (1), and
  `has_attained_state_pension_credit_qualifying_age` is whether it is reached
  by 6 October. Pension Credit, Universal Credit (Welfare Reform Act 2012
  s.4(1)(b)), Housing Benefit (Housing Benefit Regulations 2006 reg 5 in both
  sets), Council Tax Reduction's pension-age schemes, Income Support
  (SSCBA 1992 s.124(1)(aa)), the benefit cap (which reaches only
  working-age Housing Benefit and Universal Credit) and Winter Fuel Payment
  (to September 2024) use it. It differs from
  `is_SP_age` only for men born before 6 December 1953, so only in 2018-19
  and earlier: a man born on 6 April 1952 reached it on 6 May 2014, nearly
  three years before his State Pension age of 65.
- **Class 4 National Insurance** stops from the first tax year that begins on
  or after the day State Pension age is reached: a person over it at the
  beginning of the tax year (6 April) is excepted (Social Security
  (Contributions) Regulations 2001 reg 91(a)), so `ni_class_4_liable` needs
  `months_since_state_pension_age` below 6. Someone who reaches it on 6 April
  itself is read as over it at the beginning of that year. With default
  whole-number ages in a household situation, the inferred birthday is
  6 April. Entering an integer State Pension age therefore makes this
  boundary reading determine the Class 4 result; fractional ages, explicit
  birthday-month inputs and a `date_of_birth` input can place the birthday on
  another day. Class 1 employee
  contributions stop at State Pension age itself (SSCBA 1992 s.6(3)), which
  the annual model reads as `is_SP_age`.

A person attains an age at the start of the anniversary of their birth
(Family Law Reform Act 1969 s.9(1)), and an age of "N years and M months" on
the same day of the month, or the month's last day where that day does not
exist; that also gives the three days rule (7A) sets. A reform can change the
age or day of any row, or where a row starts; a new phase-in that needs extra
rows, such as bringing forward the rise to 68, needs new rows in the
parameter files.

The removed scalar parameters `gov.dwp.state_pension.age.male` and `.female`
remain discoverable in metadata as migration nodes: explicit root `get_child`
lookups, updates, and scalar value-history reads for saved API policies raise
an error naming the birth-date
scales above. The `male.age` and `male.born_before` children remain available
for the earlier male cohorts. For example, reform
`gov.dwp.state_pension.age.age_by_birth_date[14].amount` to change the age
in months for births from 6 March 1961 until the next bracket; read individual
eligibility from `is_SP_age` or the individual threshold from `state_pension_age`.

## Uprating

State Pension flat-rate parameters live in
`gov/dwp/state_pension/basic_state_pension/amount.yaml`,
`gov/dwp/state_pension/new_state_pension/amount.yaml` and
`gov/dwp/state_pension/category_d/amount.yaml`. Enacted rates run
to 2026-27. Each later April, `create_rate_projection.py` raises the
previous year's rate by that year's growth in
`gov.economic_assumptions.indices.triple_lock`, built from the yearly rates
in `gov.economic_assumptions.yoy_growth.triple_lock`, and rounds the result
to the nearest 5p (`gov.dwp.state_pension.weekly_rate_rounding`). The
Up-rating Orders round the full rates the same way
([Explanatory Memorandum to SI 2020/234](https://www.legislation.gov.uk/uksi/2020/234/pdfs/uksiem_20200234_en.pdf),
paragraph 7.17), and the previous published rate, uprated and rounded to
the nearest 5p, gives every published basic rate from April 2011 and every
full new rate from April 2017
(`policyengine_uk/tests/test_triple_lock_outturn.py`).

The part of a reported State Pension above the full rate is uprated by
`gov.economic_assumptions.indices.september_cpi_uprating` instead (see
Components). Its yearly rises,
`gov.economic_assumptions.yoy_growth.september_cpi_uprating`, are the
September CPI of the year before from `statutory_uprating_inputs.cpi_september`
(below), rounded to the 0.1 percentage points the ONS publishes, and zero
when prices fall (`create_september_cpi_uprating.py`). They equal the rise
each Up-rating Order gave additional pensions from April 2011 to April 2026,
including none in April 2016, when September 2015 CPI was -0.1%
(`policyengine_uk/tests/test_state_pension_components.py`). The index is
rounded to five decimal places each year, so it differs from the exact
product of the rises by less than 0.001%.

### The triple lock

The rise each April to 2029 is the highest of:

- **earnings growth**: average weekly earnings, total pay, whole economy, in
  May to July of the previous year on a year earlier (ONS KAC3);
- **CPI inflation**: the 12-month rate in September of the previous year
  (ONS D7G7);
- **2.5%**: `triple_lock/minimum_rate.yaml`.

From April 2030 the model uses the adjusted triple lock announced at
[Budget 2026](https://www.gov.uk/government/publications/budget-2026-document/budget-2026-html)
(paragraph 5.23 and Box 5A). CPI inflation and 2.5% stay. In place of the
year's earnings growth comes the rise needed to keep the pension's value
relative to earnings as reached in April 2029. If prices or 2.5% have lifted
the pension faster than earnings since then, a later year of faster earnings
growth first uses up that lead. In the parameters, `include_earnings` is false
and `earnings_path_guarantee` true from April 2030. This is announced policy:
Parliament has yet to change section 150A of the Social Security
Administration Act 1992, which requires a rise of at least earnings growth
each year. The model includes it, as it does
[other announced changes](../../../policy/future-date-announcements.md).

`create_triple_lock.py` computes each element from these statutory inputs,
rounded to the one decimal place the ONS publishes. From them it reproduces
every published rise from April 2012 to April 2026. April 2011 is the one
override (`triple_lock/outturn.yaml`): the basic State Pension rose by
September 2010 RPI (4.6%) during the switch to CPI. The April 2022
suspension of the earnings element is `include_earnings` set to false for
that year.

The yearly rates run from April 2011 to one year past the end of the
economic-assumption series.

### The statutory inputs

`gov.economic_assumptions.statutory_uprating_inputs` holds:

- `cpi_september`: September CPI, keyed to 1 September;
- `awe_total_pay_may_july`: May-July earnings growth, keyed to 1 July, as
  used in the uprating review.

Each holds published figures and then a null. From the null onwards,
`create_statutory_uprating_inputs.py` fills in a forecast: calendar-year
growth in the matching OBR series (`yoy_growth.obr.consumer_price_index` or
`yoy_growth.obr.average_earnings`) plus `forecast_gap`. The gap is the OBR's
statutory-basis forecast minus the calendar-year growth stored in
`yoy_growth.yaml`, so that in the baseline the input equals the OBR's figure:

- September CPI: the OBR's September CPI forecast (receipts Table 4.19 in
  the October 2026 EFO, the CPI used to uprate tax thresholds), or Q3 CPI
  (economy Table 1.7) in years that table does not cover;
- May-July earnings: Q2 average earnings growth (economy Table 1.6). The
  OBR does not forecast the ONS AWE series; its measure is wages and
  salaries per employee, and Q2 is the quarter nearest May to July.

The State Pension triple lock consumes both statutory inputs. The shared
`indices.earnings_uprating` series also projects the Pension Credit standard
minimum guarantee, with a zero floor on earnings growth. See
[Pension Credit uprating](./pension-credit.ipynb#uprating) for its Savings Credit
and pension-age Housing Benefit projections and reform behaviour.

With the October 2026 EFO the baseline rises are 3.9% in April 2027 (the
published May-July 2026 earnings), 3.4% in April 2028 (September 2027 CPI),
2.5% in April 2029 to 2032, 2.8% in April 2033 and 3.1% in April 2034. The
full triple lock would give 2.6% in April 2032, as in the OBR's triple lock row
(EFO Table A.3, which still takes the highest of earnings, CPI and 2.5%), and
2.9% in April 2033. Every other year is the same under both, so the full new
State Pension is 25p a week lower in 2032-33, 55p a week lower in 2033-34 and
about 0.2% lower after that than under the full triple lock. After the EFO
horizon the gap is zero, so the inputs follow calendar-year growth. In smooth
forecasts September CPI and May-July earnings do not take turns to spike, so
they show little of what the full triple lock would cost over time, or of what
the adjusted one saves. For the full triple lock, the OBR's long-run
projections add 0.56 percentage points a year over earnings (Fiscal risks and
sustainability, July 2026). To capture it, supply simulated paths of the
statutory inputs, as below.

`policyengine_uk/utils/import_obr_forecasts.py` regenerates the gaps with the
calendar-year series, from the EFO economy and receipts tables
(`--receipts-file` or `--receipts-url`). After editing `yoy_growth.yaml` by
hand, run it with `--gaps-only`.

### Scenarios

A macro scenario that edits calendar-year growth moves the forecast inputs
one for one, and so the triple lock. Calendar-year series are keyed to
1 January, and a bare year (or `year:YYYY-01-01:1`) names that calendar
year: 5% earnings growth in 2027 sets the May to July 2027 input and so the
April 2028 rise. Apply it before the data load to project the data's
incomes with it too.

```python
from policyengine_uk.model_api import Scenario

scenario = Scenario(
    parameter_changes={
        "gov.economic_assumptions.yoy_growth.obr.average_earnings": {
            "2027": 0.05,
        },
    },
    applied_before_data_load=True,
)
```

A scenario can also set the statutory inputs directly, for example from a
model of the monthly series, since the triple lock pays out on how September
CPI and May-July earnings differ from each other. A value replaces the
forecast for that year only; a bare year names the fiscal year from 6 April,
which contains both observation dates:

```python
Scenario(
    parameter_changes={
        "gov.economic_assumptions.statutory_uprating_inputs.cpi_september": {
            "2027": 0.031,
        },
        "gov.economic_assumptions.statutory_uprating_inputs.awe_total_pay_may_july": {
            "2027": 0.024,
        },
    },
    applied_before_data_load=True,
)
```

These changes, and the reform levers below, work through
`Scenario(parameter_changes=...)` or a `reform=` dictionary alike: both are
written onto the parameters before the rates are built. A rate can also be
set directly, as `gov.economic_assumptions.yoy_growth.triple_lock` or the
statutory override `triple_lock/outturn.yaml`; either uprates the pension
from that April. A rate set on the generated series changes no other year's
percentage. A rate set through `outturn` can, while the earnings path guarantee
below applies: it then counts towards the comparison with earnings.

### Reform levers

A lever in `triple_lock/` acts on the April rise of each year for which it is
set. A statutory input set for one year acts on the next April's rise. What each
does depends on whether the triple lock is on for that rise:

| Lever | Triple lock on (`active` true) | Triple lock off (`active` false) |
|---|---|---|
| `minimum_rate` | the lowest rise | no effect |
| `include_earnings` | adds the year's earnings growth to the comparison | no effect |
| `include_inflation` | adds September CPI to the comparison | no effect |
| `earnings_path_guarantee` | adds the rise needed to reach the earnings path to the comparison | no effect |
| `outturn` | paid in place of the highest of these | paid in place of earnings growth |
| `awe_total_pay_may_july` | read by `include_earnings` and `earnings_path_guarantee` | is the rise, or 0 if earnings fall |
| `cpi_september` | read by `include_inflation` | no effect on the full rates |

The first five are in `triple_lock/` and the last two are the statutory inputs
above. While the guarantee applies, a higher or lower rise from any of them also
changes the pension's lead over earnings, and so can change later rises.

- `triple_lock/minimum_rate.yaml` sets the floor. A double lock, the higher
  of earnings and CPI, is the floor set to 0 (or below 0 to allow cash
  cuts), with the full triple lock kept from April 2030 (below).
- `triple_lock/include_earnings.yaml` and
  `triple_lock/include_inflation.yaml` drop an element but keep the floor.
  A CPI link is `include_earnings` false with the floor at or below 0, and
  `earnings_path_guarantee` false from April 2030.
- `triple_lock/active.yaml` switches the triple lock off. The pension then
  rises by the statutory minimum from the review under the Social Security
  Administration Act 1992, section 150A: earnings growth, and nothing when
  earnings fall. The floor and the include flags no longer apply, and
  neither do the one-year changes to section 150A for April 2021 and April
  2022. The earnings path guarantee is part of the triple lock, so it doesn't
  apply either, even after a year in which `outturn` held the pension below
  earnings.
- `triple_lock/earnings_path_guarantee.yaml` (on from April 2030) raises
  the pension at least to an earnings path started from its level in the
  year before the guarantee first applies. Turning it on earlier starts the
  path earlier. A year with a rate in `outturn` gets that rate and no
  top-up; the path goes on, so the next year can make up the difference.
  After a year with the guarantee or the triple lock off, the path starts
  again from the pension's level in the last such year. A lead over earnings
  from before then is kept, and a shortfall is not made up: with the triple
  lock off for April 2031 only, the baseline forecasts give 2.6% in April 2032
  and 2.9% in April 2033, not 2.5% and 2.8%. To keep the full triple lock from
  April 2030:

```python
Scenario(
    parameter_changes={
        "gov.dwp.state_pension.triple_lock.include_earnings": {
            "year:2030-01-01:100": True,
        },
        "gov.dwp.state_pension.triple_lock.earnings_path_guarantee": {
            "year:2030-01-01:100": False,
        },
    },
    applied_before_data_load=True,
)
```

The settings for other reforms that start in April 2030 are below. Each names
all the levers it needs, because the baseline changes two of them in 2030.

| Reform from April 2030 | `include_earnings` | `include_inflation` | `minimum_rate` | `earnings_path_guarantee` |
|---|---|---|---|---|
| Full triple lock | true | true | 0.025 | false |
| Double lock (earnings or CPI) | true | true | 0 | false |
| CPI link | false | true | 0 | false |
| Freeze | false | false | 0 | false |
| Earnings link | set `active` to false; these four then have no effect | | | |

A reform written before the adjusted triple lock entered the baseline may leave
out `earnings_path_guarantee`. The guarantee then still applies: a freeze, for
example, would still rise to the earnings path.

A reform changes the rates, not the way the model reads a pension reported for a
household. The model splits a reported State Pension into the flat-rate part and
an additional part at the baseline's full rate in the year of the report. Someone
who reports £14,892.80 for 2032-33, the full new State Pension under the full
triple lock, has £13.00 more than the baseline's £14,879.80. The model treats
that £13.00 as additional pension, and pays it on top of the higher rate under
the reform above. A pension reported for a year before 2032-33 isn't affected,
because the full rates are the same under both. The year of the report is a
dataset's first year. For a household entered by hand, it is each person's
latest report year up to and including the simulated year.

In each year that the guarantee applies and `outturn` sets no rate, the rise is
the highest of the triple lock elements still included and the rise needed to
reach the earnings path. The model compounds both paths as exact fractions
and rounds the required rise up to the next 0.1 percentage point only if it
falls between steps. This rounding convention is a modelling choice. Budget
2026 specifies the guarantee without prescribing how to round the percentage.

## Known aggregate gap (#1632)

The model's State Pension covers UK private households: the Family
Resources Survey covers private households only, not nursing homes and
other communal establishments. DWP's State Pension spending covers Great
Britain and UK State Pensions paid to people living abroad, but not
Northern Ireland, whose State Pension the Department for Communities pays.
DWP's Spring Forecast 2026 is consistent with the OBR's March 2026 forecast.
From 2026-27 the two differ by about £2m a year. The OBR's figures are
£1.4bn higher in 2024-25, which the OBR records as outturn, and £0.1bn
higher in 2025-26.

The table compares full microsimulation runs on the enhanced FRS 2024-25
(policyengine-uk-data-private 1.57.4) with DWP's spending less its payments
abroad.

| £bn | 2024-25 | 2025-26 | 2026-27 | 2027-28 | 2028-29 | 2029-30 | 2030-31 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Model State Pension | 119.0 | 124.8 | 129.6 | 131.6 | 133.6 | 137.5 | 141.6 |
| OBR March 2026 EFO, State Pension | 138.0 | 146.2 | 154.2 | 158.9 | 164.0 | 172.2 | 180.7 |
| DWP Spring Forecast 2026, State Pension | 136.6 | 146.1 | 154.2 | 158.9 | 164.0 | 172.2 | 180.7 |
| of which paid abroad | 5.3 | 5.6 | 5.9 | 6.1 | 6.2 | 6.4 | 6.6 |
| Model minus DWP less paid abroad | -12.2 | -15.6 | -18.6 | -21.3 | -24.2 | -28.3 | -32.5 |

The model also includes Northern Ireland, which DWP's figures do not, so the
like-for-like gap is larger by Northern Ireland's State Pension.

These runs predate the fix for
[#1941](https://github.com/PolicyEngine/policyengine-uk/issues/1941), which
uprates additional pensions and protected payments by September CPI instead of
the triple lock. The fix leaves the data year unchanged. In projected years,
when the full rates rise faster than prices, it lowers the model's State
Pension and widens the gap to the forecasts in this table.

**The data year.** In 2024-25 the model has 11.36m State Pension recipients
averaging £201.6 a week, for the UK. The FRS's own grossed figures for Great
Britain are 11.53m recipients averaging £212 a week, and DWP's administrative
figures are 11.88m and £212 (FRS methodology tables M.6a and M.6b, which
cover Great Britain). The FRS's grossed estimate for the
UK, with benefit amounts linked to DWP records, is £130.6bn, against
£135.1bn from administrative data. So most of the model's £16bn shortfall
against administrative data for the UK arises in building the enhanced FRS,
not in the survey. For FRS respondents, `state_pension_reported` is the
FRS benefits table's weekly State Pension amount times 52
(policyengine-uk-data's `datasets/frs.py`). On the rows the enhanced FRS
adds from the Survey of Personal Incomes, it is imputed
(`datasets/imputations/frs_only.py`). The shortfall is tracked in
[policyengine-uk-data#493](https://github.com/PolicyEngine/policyengine-uk-data/issues/493).

**Projected years.** The gap widens after the data year for two reasons,
tracked in [#1929](https://github.com/PolicyEngine/policyengine-uk/issues/1929):

- **Caseload.** Survey ages are held fixed in projected years and household
  weights grow with total population
  (`policyengine_uk/data/uprating_indices.yaml`), so the pension-age
  population keeps the data year's age structure. From 2025-26 to 2030-31
  the model's State Pension recipients fall 3.0%, as State Pension age rises
  to 67, while DWP's caseload less those paid abroad rises 4.8%.
- **Awards.** Each record keeps its reported amount, the part up to the
  full rate uprated by the flat rate and the part above it by September CPI,
  including records whose cohort moves from basic to new State
  Pension. In the runs behind the table above, which predate the fix for
  #1941 and uprated the part above the full rate by the flat rate too, the
  model's State Pension per recipient grew 17.0% over those years; uprating
  that part by September CPI makes it grow more slowly. DWP's spending per
  recipient, less those paid abroad, grows 18.3%,
  as its new State Pension spending grows from £56.1bn to £102.4bn and its
  basic State Pension spending falls from £66.7bn to £57.8bn.

Until the fix for [#1921](https://github.com/PolicyEngine/policyengine-uk/issues/1921),
`additional_state_pension` paid the band between the flat rates twice for
records moving from basic to new State Pension cohorts (see Components
above): £0.8bn in 2025-26, rising to £6.8bn in 2030-31. That made the
model's State Pension per recipient grow 21.8%, faster than DWP's, and hid
part of the widening.

### What's been fixed

| Issue | Status | Where |
|-------|--------|-------|
| BASIC vs NEW classification used `is_SP_age` heuristic | Fixed | #1618 |
| `new_state_pension` returned flat max for every NEW retiree, ignoring partial NI records | Fixed | #1634 |
| Protected Payment only computed for BASIC-type recipients | Fixed | #1634 (ASP now extends to NEW) |
| `additional_state_pension` split the reported amount by the data year's State Pension type, paying part of it twice for records moving from basic to new cohorts | Fixed | #1921 |
| `additional_state_pension` uprated additional pensions and protected payments by the full rate (the triple lock), not September CPI | Fixed | #1941 |
| The 25p age addition at 80 was not modelled: in the reported amount it was uprated as additional pension, and no one who turned 80 later got it | Fixed | #2139 |

### What's still open

- Category D entitlement beyond the bounded household financial assessment,
  including population entitlement, historical rates and the excluded cases
  listed above: [#2339](https://github.com/PolicyEngine/policyengine-uk/issues/2339).

- The data year's shortfall in the enhanced FRS:
  [policyengine-uk-data#493](https://github.com/PolicyEngine/policyengine-uk-data/issues/493).
- The pension-age population and new-cohort awards in projected years:
  [#1929](https://github.com/PolicyEngine/policyengine-uk/issues/1929).

Both are part of [#1632](https://github.com/PolicyEngine/policyengine-uk/issues/1632)
and the broader UK pipeline-alignment tracker
[#1621](https://github.com/PolicyEngine/policyengine-uk/issues/1621).

## References

- DWP, [New State Pension](https://www.gov.uk/new-state-pension) and [Basic State Pension](https://www.gov.uk/state-pension) user-facing pages.
- GOV.UK, [Check your State Pension forecast](https://www.gov.uk/check-state-pension).
- [Pensions Act 2014](https://www.legislation.gov.uk/ukpga/2014/19/contents) — introduces the New State Pension and the BASIC / NEW boundary.
- [Social Security Contributions and Benefits Act 1992, Part 2](https://www.legislation.gov.uk/ukpga/1992/4/part/II) — primary statute for the basic scheme.
- OBR, [Economic and fiscal outlook, March 2026: detailed forecast tables, expenditure](https://obr.uk/download/march-2026-economic-and-fiscal-outlook-detailed-forecast-tables-expenditure/), table 4.9, "State pension".
- DWP, [Benefit expenditure and caseload tables 2026: outturn and forecast, Spring Forecast 2026](https://assets.publishing.service.gov.uk/media/69dcdc8c6b695d635c34dcc4/outturn-and-forecast-tables-spring-forecast-2026.xlsx), "State Pension" sheet: total, paid outside the UK, components and caseload.
- DWP, [Family Resources Survey, integrating administrative data for benefits: tables](https://assets.publishing.service.gov.uk/media/69c416acb66ff902f45441f0/family-resources-survey-transformation-benefits.xlsx), sheet 16, State Pension: admin-linked survey and administrative estimates, 2024-25.
- DWP, [Family Resources Survey 2024-25: methodology and standard error tables](https://assets.publishing.service.gov.uk/media/69c3c0d2471d520038d0f571/ch1_methodology_and_standard_errors.xlsx), tables M.6a and M.6b: State Pension recipients and weekly amounts, FRS against administrative data.
- DWP, [Family Resources Survey 2024-25: background information and methodology](https://www.gov.uk/government/statistics/family-resources-survey-financial-year-2024-to-2025/family-resources-survey-background-information-and-methodology), section 4.1, for the survey's coverage of private households.
- House of Commons Library, [State Pension triple lock](https://commonslibrary.parliament.uk/research-briefings/cbp-7812/) — context for the triple-lock parameters.
