# Student loan repayments: which file answers what

The rules are SI 2009/470, for all plans that HMRC collects. `INDEX.tsv` names the file for each date. A file name without a date is today's text.

**Held in `../stopped-rates/`, not here:** regulations 3 (definitions), 8B (how thresholds rise), 21 to 21C (interest), 29 (tax returns), 44 (payroll) and schedule 1A (thresholds); `ssi-2000-110-regulation-2` (Plan 4 threshold); all thresholds by year in `previous-annual-repayment-thresholds.txt`. Regulations 3, 29 and 44 have no file there for three years. The text of 6 April 2017 is that of 2015, 2020 is that of 2019, and 2022 is that of 2021, except regulation 29 for 2022, which is here.

**Which plan:** regulations 3A to 3E. Plan 1: courses begun to 31 August 2012. Plan 2: England 1 September 2012 to 31 July 2023; Wales from 1 September 2012 with no end date, so Wales has no Plan 5. Plan 3: postgraduate loans of England and Wales. Plan 4: Scottish loans. Plan 5: England from 1 August 2023.

**How much**
- 9% of income over the threshold for Plans 1, 2, 4 and 5, and 6% over £21,000 for Plan 3: regulation 29(3) by tax return, 44(1) by payroll.
- *Several plans.* With two or more of Plans 1, 2, 4 and 5 a person pays 9% once, over the lowest of the thresholds: 29(5A). Regulation 18A shares the money between the loans. A postgraduate loan comes on top at the same time: 29(3A), 44(2A), so 15% in all above both thresholds.
- *Payroll.* Earnings are those on which the employer pays Class 1 contributions (41). Each pay period stands alone (46), each job has its own threshold (`cslm17070.txt`), pence are dropped (44(3)). Pensions and dividends aren't earnings (`cslm17055.txt`).
- *Tax return.* Total income less pension contributions and losses. Left out: benefits in kind, Employment and Support Allowance, incapacity benefit. Repayments already taken from pay are deducted (31).
- *Unearned income* counts only for people who get a tax return, and only if it is over £2,000 in the year; then all of it counts: 29(4)(c), `cslm16035.txt` with examples. Pay, pensions, trading profit and furnished holiday lets aren't "unearned"; Jobseeker's Allowance is: 29(5).

**When.** From the 6 April after the course ends (regulation 15). Nothing on Plan 5 before 6 April 2026: 15(2BA). Part-time courses: at the latest the 6 April after four years. First repayments of Plan 2 were in 2016-17, of postgraduate loans in 2019-20 (threshold page).

**Written off** (regulation 19): Plan 1 at age 65, or 25 years for loans first taken from September 2006; Plans 2 and 3 after 30 years; Plan 5 after 40. Scotland: 30 years, or age 65 if earlier for loans before August 2007 (`ssi-2000-110-regulation-8@2020-04-06.txt`); until 4 December 2018 it was 35 years, and age 65 for the older loans (`ssi-2018-307@made.txt`). Northern Ireland: 25 years, or age 65 for older loans (`nisr-2009-128-regulation-14@...`).

**Scotland.** Payroll and tax return rules are those of SI 2009/470. To 5 April 2021 the threshold was Plan 1's; from 6 April 2021 £25,000, then up with RPI (`ssi-2021-8@made.txt`, `uksi-2021-191@made.txt`).

**Northern Ireland.** Its own regulations, SR 2009/128: 24 (tax return), 39 (payroll), 11 (when). 9% over the Plan 1 threshold, the same £2,000 rule. They have no 6% rate.

**People abroad.** Regulations 71 to 77 with 8A, 74A and 75A: the same rates over a threshold for each country's price level.

**What changed when** (the `@made` files): 2012/1309 regulation 10 (Plan 2, in `../stopped-rates/`), 2017/831 (6% loans), 2018/284 (Plan 2 threshold £25,000), 2018/599 (doctoral loans), 2021/191 (Plan 4), 2022/1335 (Plan 5 and a new layout from 6 April 2023, in `../stopped-rates/`), 2026/857 (lifelong learning loans, September 2026). 2023/129, 2023/898 and 2023/1184 are about interest.

**Guidance.** `special-rules-for-student-loans.txt` (employers, thresholds by week and month), `tell-hmrc-about-a-student-loan-in-your-tax-return.txt`, twelve sections of HMRC's manual (`cslm...`), two guides to terms.

**The model, to test.** It gives each person one plan, so nobody pays a postgraduate loan with another. It takes all net income, where the law leaves out unearned income up to £2,000, and all of it for people without a tax return. Its note on Plan 2 ends Welsh loans in August 2023. Thresholds to 2026-27 match.

**Missing.** The weekly and monthly deduction tables (SL3, a PDF). Welsh regulations that set up the loans weren't fetched.
