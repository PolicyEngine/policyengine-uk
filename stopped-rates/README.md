# Rates that stop in the model (issue 3284): which file answers what

`INDEX.tsv` names the file for each date. A file name without a date is today's text. DWP's yearly rates pages are `benefit-and-pension-rates-YEAR.txt`, and `proposed-...` for some years. "Annex A" is `budget-2026-annex-a-rates-and-allowances.txt`.

First table of the issue: all five have an official figure
- **Alcohol duty.** In force: schedule 7 (full rates) and schedule 8 (draught) of `ukpga-2023-30`, one file each for 1 August 2023, 1 February 2025 and 1 February 2026. Next: `alcohol-duty-uprating-and-small-producer-relief-changes.txt` and Annex A, from 1 February 2027. Under 3.5% £10.41, cider £10.86, beer £23.61, wine and spirits under 8.5% £27.82, 8.5% to 22% £32.01, over 22% £35.54. Draught: £8.97, £9.36, £20.34. Announced, for the next Finance Bill.
- **Student loans.** The rule is in `uksi-2009-470-schedule-1A.txt` and `...-regulation-8B@2023-04-06.txt`. Plans 1 and 5 rise by the RPI rise between the two Marches before the start of the *previous* tax year, rounded up to £5. So the April 2027 rise uses March 2025 to March 2026, which was 4.1%. The postgraduate (Plan 3) threshold is a fixed £21,000 with no rise at all.
  - From 6 April 2027: Plan 1 £28,005 (`student-loans-interest-rates-...--7.txt`), Plan 2 £29,385, Plan 3 £21,000, Plan 5 £26,025 (`student-loans-repayment-threshold-announcement.txt`).
  - Plan 2 stays at £29,385 to 5 April 2030, now in law: `uksi-2026-1175@made`. It goes back to RPI for the year ending April 2031. The upper interest threshold is held at £52,885 for the same years.
  - Plan 4: `ssi-2000-110-regulation-2...txt` has the same RPI rule. I found no published April 2027 figure.
  - Past thresholds: `previous-annual-repayment-thresholds.txt`. 9% and 6% rates, and which income counts: regulation 29 (tax return) and 44 (payroll). A 6% interest cap for September 2026 to August 2027: `uksi-2026-743@made`.
- **Contributory Jobseeker's Allowance.** Regulation 79 of `uksi-1996-207` and regulation 49 of `uksi-2013-378` give the weekly amounts, one file a year; the up-rating articles are the `uksi-YEAR-N-article-N@made` files. In April 2026: £75.65 under 25, £95.55 from 25. Proposed for April 2027: £78.30 and £98.90 (`proposed-benefit-and-pension-rates-2027-to-2028.txt`).

Second table
- **Housing Benefit meals.** Schedule 1 paragraph 2 of `uksi-2006-213` and `uksi-2006-214`, one file a year. Proposed for April 2027 (same DWP page): three or more meals £38.60, under 16 £19.60; fewer meals £25.75, under 16 £12.90; breakfast only £4.65.
- **Carer Support Payment earnings limit (Scotland).** `ssi-2023-302-regulation-14`: £139, £151, £196, £204. The Carer's Allowance limit in `uksi-1976-409-regulation-8` has matched it in each year, and DWP proposes £212 for April 2027. I found no Scottish figure for 2027.
- **Tobacco duty.** `ukpga-1979-7-schedule-1`, one file for each change to 1 October 2026. Budget 2025 set a path of RPI plus 2 points (`budget-2025-html.txt`). The Budget 2026 papers here give no rates after 1 October 2026.
- **Vehicle Excise Duty.** Annex A has all 2027-28 rates: cars registered from April 2017 £210 standard, the £40,000-plus supplement £460, small and large engines before March 2001 £240 and £390. The law is in the vehicle-excise-duty folder.
- **TV licence.** `uksi-2004-692-schedule-1`, one file a change: £180 from 1 April 2026 (`uksi-2026-104@made`). The 2022 settlement raises it with prices to 31 March 2028 (`tv-licence-fee-frozen-for-two-years.txt`). No April 2027 fee was published that I could find.
- **Maintenance loans.** `student-finance-how-youre-assessed-and-paid-2025-to-2026.txt` and `...-2026-to-2027.txt`. Nothing for 2027 to 2028.
- **War pensions.** `uksi-2006-606-schedule-1`, 2025 and 2026, and `uksi-2026-101-schedule-1@made`. The DWP page for 2027-28 doesn't list these rates.

Other checks in the issue
- Childcare Grant (£199.62 and £342.24 a week) and Adult Dependants' Grant (£3,796) have the same amounts on 1 September 2025 and 2026: `uksi-2011-1986-regulation-45` and `-44`. Parents' Learning Allowance: `-46`; disabled students: `-41`.
- Gaming duty bands: `excise-duty-gambling-duty-rates.txt`.

Missing: gov.uk has no web page for benefit rates in 2016-17, 2017-18 and 2018-19 at the usual address, and 2015-16 is a PDF only; the regulations cover those years. The two Student Loans Company threshold pages that the model cites (2024 to 2025 and 2025 to 2026) are gone from gov.uk. Many student loan regulations start in 2017, 2021 or 2023, so earlier dates have no text.
