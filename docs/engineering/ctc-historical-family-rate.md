# Historical Child Tax Credit family maximum rate

`CTC_family_element` feeds `CTC_maximum_rate`, which the existing annual
Child Tax Credit calculation consumes. For model years 2003–2014 it now
returns an **annualised nominal maximum-rate contribution** for the fiscal
year `[6 April Y, 6 April Y+1)`. It does not return a certified historical
paid award. Years 2015 onward retain the existing annual-status calculation,
including the family birth-date condition from 2017. In 2015 and 2016 a first
child born during the year therefore brings the full £545, just as the child
element counts the full year. That boundary preserves the established model
contract; it is not a new statutory rule in 2015.

The existing family-condition activation and birth-date cutoff remain
reformable in historical years. When enabled, at least one assessed
responsible child or young person must be born strictly before the selected
cutoff. This qualifies the whole family: a later baby's eligible interval
still contributes to the baby rate. Use explicit dated entries for a
historical-year parameter reform; these controls do not claim that the
hypothetical cutoff was the actual law in that year.

## Rates and exposure

The ordinary annual family rate is £545 from 6 April 2003. Until 5 April 2011,
the single family rate was £1,090 while any responsible child was under one.
Several babies do not multiply the family rate. These are
[SI 2002/2007 regulation 7 as made](https://www.legislation.gov.uk/uksi/2002/2007/regulation/7/made),
with commencement under [regulation 1](https://www.legislation.gov.uk/uksi/2002/2007/regulation/1/made)
and [SI 2011/1035 regulations 1–2](https://www.legislation.gov.uk/uksi/2011/1035/regulation/2/made).
Neither rate is uprated. The separate `baby_addition` parameter represents
the computational £545 difference, not another statutory element.

Let `E` be the union of days after the birth of any assessed qualifying
child or young person, and `B` the union of their under-one intervals while
the baby rate applies. Clip both to the fiscal year. The unrounded nominal
contribution is `(545 * |E| + 545 * |B|) / days_in_fiscal_year`.
The denominator is 365 or 366. A first child born halfway through the year
provides neither base nor baby exposure before birth. An older qualifying
child present throughout the year provides the full-year base.

The existing annual child-responsibility/qualification and claim assessment
is held constant while each represented child exists. Changes in custody,
claim dates, education or other responsibility during the year are not
new inputs here. Excluded children and babies in another benefit unit
provide no exposure. Sorted interval unions avoid double counting and use
memory proportional to people and units rather than people times days.

Under-one intervals are `[DOB, first birthday)`. A 29 February birthday
anniversary is 1 March in a non-leap year, following
[HMRC's general age guidance](https://www.gov.uk/hmrc-internal-manuals/residence-domicile-and-remittance-basis/rdrm22020)
and [the Scottish age provision](https://www.legislation.gov.uk/ukpga/1991/50/section/6).
[HMRC's CTC guidance](https://www.gov.uk/hmrc-internal-manuals/tax-credits-manual/tcm0284260)
requires a first birthday within an award period to be taken into account.
The shared month-addition helper's 28 February convention is unchanged.

## Periods and assessment inputs

Only this historical component selects rates at 6 April of its named fiscal
year. The shared converter keeps raw pre-2015 dates; a 1 January lookup would
miss the 2003 commencement or misread the 2011 abolition. Shared parameter
conversion and general historical thresholds are unchanged.

DOB uses the existing validated `birth_day` contract: supplied dates and
ages must agree at 6 October, and omitted dates use age plus months since
last birthday. A directed cohort containing a birth after that reference
has a negative reference age until birth; this is not population birth
imputation. Annual dates remain year-local inputs.

Historical component tests may supply qualifying-child and continuing-claim
assessment facts because the model's complete eligibility/threshold
histories do not all extend before 2015. A 2014 zero-reduction plumbing control
supplies only non-family assessment facts and calculates the family
contribution, maximum and final-credit chain. It proves consumption of the
new component, not independent legal certification of the resulting cash. The
same control for 2015 shows that year keeps the full £545.

## What the contribution does not calculate

[SI 2002/2008 regulation 8 as made](https://www.legislation.gov.uk/uksi/2002/2008/regulation/8/made)
calculates monetary entitlement over relevant periods and applies the
historical protected-family taper. Its daily money is rounded upward to
a penny after selecting the **combined** £545 or £1,090 family rate. In a 365-day
year, those daily rates round to £1.50 and £2.99; rounding two £545 pieces would
incorrectly give £3.00. This nominal component applies no penny rounding and
does not implement that historical taper, other historical rates or actual
claim-day finalisation. It does not extend programme verified-year metadata
or activate a complete pre-2015 tax-credit programme. The existing later
scheme closure and supplied-value override contracts remain.
