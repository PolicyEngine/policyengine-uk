# Pension Credit

After the last published rates, the standard minimum guarantee rises each
April with the previous May-July total-pay average weekly earnings increase,
using the same statutory input and published precision as the State Pension
triple lock. This models the earnings minimum in
[SSAA 1992 s150A(2)](https://www.legislation.gov.uk/ukpga/1992/5/section/150A),
with no decrease when earnings fall. There is no CPI or 2.5% floor in this
projection. The shared index is
`gov.economic_assumptions.indices.earnings_uprating`. The three lower Housing
Benefit pension-age personal allowances (`aged_from_cutoff`), for those who
reached the qualifying age on or after 1 April 2021, follow the same increase.

The Savings Credit maximum rises with September CPI, following
[HCWS1101](https://questions-statements.parliament.uk/written-statements/detail/2025-11-26/hcws1101).
The maximum has a non-negative CPI floor. Projected thresholds are
derived from the component indices before general uprating:
`threshold = max(0, standard minimum guarantee - maximum / phase_in)`.
At the 60% phase-in rate, this ensures that the formula's maximum award
follows prices even when the guarantee follows earnings. Published
thresholds are retained, including their rounding. If the live phase-in
rate is zero, the projection retains the previous threshold rather than
dividing by zero.

The three higher Housing Benefit pension-age personal allowances, for those
who reached the qualifying age before 1 April 2021, are based on the guarantee
plus maximum Savings Credit
([DWP HB A3/2021, paragraphs 3–5](https://www.gov.uk/government/publications/housing-benefit-adjudication-circulars-2021/a32021-housing-benefit-person-who-have-attained-the-qualifying-age-for-state-pension-credit-amendment-regulations-2021)).
Published allowances are retained exactly, including their rounding. In the
forecast with an unreformed own base, each higher allowance equals the projected guarantee plus
the projected maximum, so its guarantee part follows earnings and its maximum
part follows September CPI.

## Projection base and reforms

The projection base comes from the YAML as loaded: the last year with explicit enacted values for both
guarantees, both Savings Credit thresholds and the three higher Housing
Benefit allowances. All seven parameters must reach the same year. If they
do not, parameter loading raises an error listing each parameter and its last
enacted year. Reform dates do not move this base.

A reform to the Pension Credit guarantee moves the forecast Savings Credit
threshold and protected Housing Benefit allowances, as on main. Each index
reads the guarantee and maximum as general uprating projects their reformed
paths, including reforms from the base year or any later year and reforms to
their uprating indices. Threshold forecasts also read the live phase-in rate;
at zero they keep the preceding threshold, as on main, and pay no Savings
Credit. The enacted base-year amounts retain their own rounding. A threshold or
allowance whose own base-year value is reformed projects its own reformed gap
instead. Explicit threshold and allowance reforms remain anchors for their
own later projections. Each higher allowance has its own index, including the
lone-parent allowance. A base-year allowance at or below its guarantee follows
earnings, so reducing an allowance below the guarantee or setting it to zero
does not prevent the tree building. Projected thresholds and higher allowances
are floored at zero.

DWP proposes 2027–28 rates for the standard minimum guarantee, Savings
Credit thresholds and maxima, and both cohorts of pension-age Housing Benefit
allowances. The raw timelines record 12 April 2027 as the proposed earliest
start. Annual calculations sample 30 April. The forecast reconciles the
announced thresholds and higher Housing Benefit allowances against their
inputs at that annual observation. The published guarantees and maxima
anchor later earnings and CPI projections. The last enacted year remains
the common projection base.

The Council Tax Reduction model uses the shared allowance series as a
forecast where scheme rates are unavailable. Scotland sets its allowances
under [Schedule 1 of the Council Tax Reduction (State Pension Credit)
(Scotland) Regulations 2012](https://www.legislation.gov.uk/ssi/2012/319/schedule/1).

Savings Credit calculates the weekly award on the basis of 52 equal weeks and
applies the penny rule to amounts A and B. Couples whose members reached
State Pension age on opposite sides of the 2016 cutoff provide the required
award history through `has_continuous_savings_credit_entitlement`.

The capital disregard timeline records the 2 November 2009 commencement.
The annual 2009 deemed-income calculation uses the preceding disregard
throughout the year.

[DWP's proposed 2027–28 rates](https://www.gov.uk/government/publications/benefit-and-pension-rates-2027-to-2028/proposed-benefit-and-pension-rates-2027-to-2028#pension-credit)
