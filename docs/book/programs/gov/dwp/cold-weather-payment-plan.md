# Cold Weather Payment

PolicyEngine UK models the Cold Weather Payment from 2023 in England, Wales
and Northern Ireland. It pays **£25 per triggered seven-day period** to a
qualifying benefit unit. Scotland replaced Cold Weather Payment with Winter
Heating Payment from winter 2022–23. [GOV.UK overview][gov-overview] ·
[nidirect overview][ni-overview] · [Scottish change][scottish-change]

## Weather and payment

Enter the annual number of triggered periods at the household's designated
weather station in `cold_weather_payment_triggered_periods`. Use the official
count of periods in the model year after the rules for overlapping forecasts
and recordings have been applied. A trigger is a recorded or forecast average
temperature of 0°C or below over seven consecutive days between 1 November
and 31 March. The input defaults to zero. The model neither estimates the
number of spells nor assigns households to weather stations. [Great Britain
regulations 1 to 3][gb-regulations] · [Northern Ireland weather
rules][ni-weather] · [Northern Ireland rate][ni-rate]

`cold_weather_payment_eligible` is an annual benefit-unit flag. For an eligible
unit, `cold_weather_payment` multiplies the count by
`gov.dwp.cold_weather_payment.amount`. Household benefits include the award
once per eligible benefit unit. Household gross and net income pick it up
through household benefits. Government spending also includes the award.
The award does not feed other benefit means tests. [GOV.UK
overview][gov-overview] · [nidirect overview][ni-overview]

## Qualifying conditions

- A positive Pension Credit award qualifies without a premium or child
  condition. The accommodation condition still applies.
- A positive Universal Credit award with either disabled child rate qualifies
  regardless of work. For the other routes, neither claimant can be employed
  under a contract of service, hold an office or be gainfully self-employed.
  The family must have a member under five, a claimant with limited capability
  for work or for work and work-related activity, or Child Tax Credit with a
  disability element where applicable.
- Income Support and income-based Jobseeker's Allowance qualify with an
  applicable pensioner, disability, severe or enhanced disability, or disabled
  child premium, a family member under five or Child Tax Credit with a
  disability element. Income-related Employment and Support Allowance
  qualifies with a pensioner, severe or enhanced disability premium, either
  child route, or membership of the work-related activity group or support
  group. A carer premium alone never qualifies.
- The claimant's residence in prescribed accommodation excludes an award
  unless the family has a member under five or Child Tax Credit with a
  disability element. The accommodation rules cover care homes, independent
  hospitals and Abbeyfield establishments, with separate definitions in Northern
  Ireland. In England and Wales they also cover Polish Resettlement Act
  accommodation for awards other than Universal Credit.

[Great Britain regulation 1A][gb-eligibility] · [Northern Ireland regulation
1A as substituted][ni-legacy] · [Northern Ireland Universal Credit
amendment][ni-uc] · [Northern Ireland limited capability amendment][ni-lcw] ·
[Northern Ireland ESA amendment][ni-esa] · [Northern Ireland Child Tax
Credit amendment][ni-weather]

## Annual inputs and limits

The legal test applies to each cold spell. The annual model applies the same
award, family, work and accommodation circumstances to every entered spell.
It covers one claim per benefit unit and cannot distinguish spells before and
after a change in circumstances, or a separate claim by someone coded as a
member of another claimant's benefit unit.

- Set `cold_weather_payment_in_paid_work` for a claimant whose annual employee
  status, employment income or Universal Credit gainful self-employment
  indicator misstates their employment at the relevant time.
- Set `cold_weather_payment_has_qualifying_legacy_premium` to reflect the
  claimant's actual applicable amount when it differs from the existing adult
  disability premiums and age-based pensioner premium estimate. Enter a
  disabled child premium through this flag because the model does not
  calculate it for Income Support or income-based Jobseeker's Allowance.
- Set `cold_weather_payment_esa_in_qualifying_group` for a claimant in the ESA
  work-related activity group or to correct the default from
  `esa_includes_support_component`. That default can treat a reported ESA
  award as including the support component. Set the flag to false for a
  claimant still in the assessment phase.
- Set `cold_weather_payment_in_excluded_accommodation` for a claimant in
  prescribed accommodation. The flag defaults to false because the model
  lacks a matching residence input.

Support for Mortgage Interest is outside scope because the model does not
assess the underlying loan or deemed benefit award. The Scottish Winter
Heating Payment, Scotland's earlier Cold Weather Payment scheme and historical
rates before 2023 are outside this implementation. The separate Scottish
Pension Age Winter Heating Payment is already modelled. [Great Britain
regulation 1A][gb-eligibility] · [Scottish Winter Heating Payment][scottish-whp]

DWP's station-level trigger statistics could support future postcode matching
or regional estimates. The programme is tracked in [issue #435][issue].

[gov-overview]: https://www.gov.uk/cold-weather-payment
[ni-overview]: https://www.nidirect.gov.uk/articles/cold-weather-payment
[gb-regulations]: https://www.legislation.gov.uk/uksi/1988/1724/2026-11-30
[gb-eligibility]: https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A/2026-11-30
[ni-legacy]: https://www.legislation.gov.uk/nisr/2010/344/regulation/2/made
[ni-weather]: https://www.legislation.gov.uk/nisr/2017/55/regulation/2/made
[ni-rate]: https://www.legislation.gov.uk/nisr/2010/351/regulation/2/made
[ni-uc]: https://www.legislation.gov.uk/nisr/2017/116/regulation/3/made
[ni-lcw]: https://www.legislation.gov.uk/nisr/2017/146/schedule/1/paragraph/2/made
[ni-esa]: https://www.legislation.gov.uk/nisr/2017/51/schedule/1/paragraph/2/made
[scottish-change]: https://www.legislation.gov.uk/uksi/2022/1018/article/2/made
[scottish-whp]: https://www.mygov.scot/winter-heating-payment
[issue]: https://github.com/PolicyEngine/policyengine-uk/issues/435
