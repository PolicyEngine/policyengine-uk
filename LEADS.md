# Leads from collecting the texts

Differences that a first reading found between the texts here and the model on 24 December 2026. Each is a lead to test, not a finding: read the text and run the model before you file or fix anything.

**Council tax, Northern Ireland, property taxes**
- Scottish homes with no resident: s. 79(2)(a) of the 1992 Act went in 2005 and a 50% default discount replaced it; the model gives none. From April 2026 second and long-empty homes default to a 100% increase.
- Homes where every resident is disregarded still get 50% in Scotland, and in Wales from 2026.
- The benefits that count for the carer disregard differ by nation.
- Northern Ireland's benefit cap began on 31 May 2016 at £350 and £500 a week; the model starts on 7 November 2016.
- No start date of 27 September 2017 for Northern Ireland's Universal Credit was found in the model.
- LBTT first-time buyer relief (£175,000) began on 30 June 2018; the model has it from 1 April 2015.

**Rates that stop (issue #3284)**
- Alcohol from 1 February 2027: beer £23.61, spirits £35.54. Student loan thresholds from 6 April 2027: Plan 1 £28,005, Plan 2 £29,385 (to April 2030, SI 2026/1175), Plan 5 £26,025. The postgraduate threshold is fixed at £21,000 in law; the model raises it.
- Contributory Jobseeker's Allowance from April 2027 is only proposed: £78.30 and £98.90. Housing Benefit meals and vehicle duty for 2027-28 exist: see the folder.

**Capital gains and pensions**
- Business Asset Disposal Relief: a £500,000 limit from 6 April 2027 and a new 10% founders' relief are announced; the model keeps £1m.
- Carried interest is charged to income tax from 2026-27; the model keeps 32% Capital Gains Tax, and its notes say so.
- 2015-16 annual allowance: £80,000 to 8 July 2015, then nil plus what carries over; the model has £40,000.
- The payment to low earners under net pay (rewritten by SI 2026/671) wasn't found in the model.

**Children and childcare**
- Working parents' childcare: from nine months from 1 September 2024 (the model starts those hours on 1 January 2025), from age two from 1 April 2024 (model: 1 January 2024), 30 hours from 1 September 2017 (model: 2015).
- The Child Benefit charge is ITEPA ss. 681B to 681H; s. 681I is the winter fuel charge.

**Scotland and support payments**
- Scottish Child Payment: tax credits qualified until 23 June 2025 (SSI 2025/195); the model stops on 1 April 2024.
- Best Start Grant and Foods: the model's amounts start in April 2024; the law pays from December 2018 and August 2019.
- £150 disability payment: the model's list lacks constant attendance allowance and war pension mobility supplement.
- Not found in the model: Young Carer Grant, Carer's Allowance Supplement, Carer Additional Person Payment (£10 a week from 15 March 2026).

**Exact limits (issue #3292)**
- Rows 5 and 6: the student grants stop only when income exceeds the limit. Above £14,910 and £8,746 they also taper by half, where the model pays in full.
- Row 11: regulation 80C has no £43,835; the 2026/27 loan runs to £43,857.27, and is nil if under £50.
- Row 14: not £15,400 a year, but £1,283.34 for one Universal Credit period, £2,566.67 for two, £3,850 for three.
- The minimum maintenance loan is a sum of money (£4,013 at home in 2026/27); the model uses 44% of the maximum.
- Lifetime ISA: the charge is 20% for some first homes over the price cap since 29 October 2026.

**Traps in the dates.** Weekly benefit rates start after 6 April. Vehicle duty at 1 April 2016 and 2017, statutory maternity pay at 6 April 2019 and 2024, severe disability premium amounts at 6 April 2025, and tobacco duty at 17 November 2020 show the earlier rates. Section 6 on fuel duty never shows the 5p cut (SI 2022/365). SI 2006/606 Schedule 1 Part IV prints 2025 allowances for 2026: use SI 2026/101.

**Not in the collection.** PDFs, sites other than legislation.gov.uk and GOV.UK, benefit rate pages for 2015 to 2019, Northern Ireland's district rates, Scottish Water's charges, Welsh childcare guidance, and SR 1987/30.

## Income tax (folder `income-tax`)
Read from the model's code, not run. Test each first.
- From 2031-32 the model indexes the personal allowance and the basic rate limit but holds the additional rate threshold at £125,140. ITA 2007 s. 10(5A) makes it twice the allowance plus £100,000. The dividend scale's limits (£37,700, £125,140) aren't indexed either.
- 2015-16: no £10,660 allowance for people born before 6 April 1938 was found.
- Wales, 2027-28: the Senedd now sets property rates (SI 2026/1023). The model's 24%, 44% and 49% hold only if it sets 10%.
- Not a conflict: 24%, 44% and 49%, and the £3,000 trading allowance, are announced only. The Acts still say 22%, 42%, 47% and £1,000.

## Universal Credit (folder `universal-credit`)
- Higher disabled child addition, 2017-18: law £372.30, model £372.11.
- Childcare: the law pays 70% until 10 April 2016, the model 85% from 2015.
- Childcare maximum: £950.92 and £1,630.15 only from 28 June 2023; the model has £951 and £1,630 from April 2023.
- 2015-16 work allowances (£111 to £734) and the £126.11 limited capability for work element aren't in the model.

## Housing Benefit (folder `housing-and-legacy`)
- The model has no child allowance (£66.90 a week in 2015, £87.88 in 2026) and still pays working-age Housing Benefit after 1 July 2026. Its own notes admit both.

## State Pension, Pension Credit, carers (folders `state-pension-and-credit`, `carers-and-pip`)
- Savings credit: regulation 7A bars a couple in which one partner reached pension age before 6 April 2016 and the other didn't, unless savings credit has run unbroken since before then. `is_savings_credit_eligible.py` passes any such couple.
- Pension Credit has no addition for housing costs (Schedule II: service charges, ground rent).
- The carer addition starts only in April 2018 (law: £34.60 in 2015 and 2016, £34.95 in 2017), and Category D only in 2026 (law: £69.50 in 2015).
- Maternity Allowance and contributory ESA are reported amounts raised by CPI, with no statutory rates. Deferral increments aren't modelled.

## Student loans, stamp duty, employers (folders `student-loan-repayments`, `stamp-duty`, `employers-and-gambling`)
- Student loans: one plan for each person, but the law adds 6% postgraduate on top of 9%. The model uses all net income; the law leaves out unearned income up to £2,000 (all of it without a tax return) and ESA. Its Plan 2 note ends Welsh loans in August 2023; the law has no end date.
- Stamp duty: HMRC has collected nothing on assured tenancy rent since 1 May 2026, and the model still charges it. It has no 2-point surcharge for non-residents, no 15% or 17% company rate and no annual tax on enveloped dwellings.
- The Employment Allowance and the apprenticeship levy aren't modelled.
