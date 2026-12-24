# Employers' charges and gambling duties: which file answers what

`INDEX.tsv` names the file for each date. A file name without a date is today's text. "Held elsewhere" means another folder of this pack.

**Employment Allowance (National Insurance Contributions Act 2014, sections 1 to 8)**
- Amount: £2,000 from 6 April 2014, £3,000 from 2016 (`uksi-2016-63@made`), £4,000 from 2020 (`uksi-2020-273@made`), £5,000 from 2022 (`uksi-2022-364@made`), £10,500 from 2025 (2025 c. 11 section 3). The amount by year is in section 1, held in `../national-insurance/ukpga-2014-7-section-1@...`.
- Who can't claim: section 2, held in `../national-insurance/`, all versions. Care and support workers count from April 2015 (`uksi-2015-578@made`). A company whose only paid employee is a director is out from April 2016 (`uksi-2016-344@made`). From April 2020 to April 2025 an employer with £100,000 or more of employer contributions in the *previous* tax year was out, connected companies and charities added in, and state aid limits applied (`uksi-2020-218@made`). Both went on 6 April 2025. Public authorities that aren't charities, and household staff who aren't carers, are out in every year.
- One allowance for connected companies or charities: section 3 and schedule 1 here. How it is deducted: section 4. Start date: section 8. Today's guidance: `eligibility.txt` (the whole GOV.UK guide).

**Apprenticeship levy (Finance Act 2016, sections 98 to 120)**
- Section 99: 0.5% of the pay bill less £15,000, unchanged at each 6 April from 2016 to 2026. Section 100: the pay bill is earnings that carry employer Class 1 contributions, and earnings under the secondary threshold count. Connected companies (101) and charities (102) share one £15,000. Section 109: it can't be taken from pay. `pay-apprenticeship-levy.txt` is HMRC's guidance, with the £3 million pay bill.

**Gambling duties**
- All rates by date in one table: `historical-uk-betting-and-gaming-duty-rates.txt`. Rates today: `../stopped-rates/excise-duty-gambling-duty-rates.txt`.
- Machine Games Duty: Finance Act 2012 schedule 24 paragraph 5 (three types of machine), 6 and 9 (5%, 20%, 25%). The 25% rate began on 1 March 2015 (`ukpga-2014-26-section-124@enacted`). From 1 April 2027 a machine with a charge over £1 or a prize over £100 moves from 20% to 25%: Budget 2026, not yet law (`machine-games-duty-increasing-the-rate-...txt`). Who pays may change later: `machine-games-duty-changing-who-is-liable-for-the-duty.txt`, a consultation.
- Remote gaming duty: Finance Act 2014 section 155. 15%, then 21% from 1 April 2019, then 40% for accounting periods from 1 April 2026 (`ukpga-2026-11-section-86@enacted`). Free plays: sections 159, 159A and 160, changed in 2017 (`ukpga-2017-32-section-46@enacted`) and again planned in Budget 2026 (`remote-gaming-duty-tax-treatment-...txt`).
- General betting duty: section 127, 15%. Spread bets 3% (129) and 10% (130), horse and dog pools 15% (135), exchange commission 15% (141). Remote bets 25% from 1 April 2027: section 127A and `ukpga-2026-11-section-87@enacted`. Not for bets wholly on UK horse racing, bets at self-service terminals in betting premises, spread bets, on-course bets or pools.
- Pool betting duty 15% (section 144). Lottery duty 12% (1993 Act, section 25). Bingo duty 10%, abolished on 1 April 2026 (`ukpga-2026-11-section-88@enacted`).
- Gaming duty on casinos: 1997 Act section 11, bands for a six-month period. They changed on 1 April 2015, 2016, 2017, 2020, 2021 and 2022, and have stayed since. Budget 2026 keeps them to 31 March 2028.
- Budget 2025 changes with their yield: `gambling-duty-changes.txt`. All Budget 2025 tax changes: `budget-2025-overview-...txt`.

**Traps**
- Sections 126 and 127A show the 25% remote rate in the version of 6 April 2026, a year before it starts. Read the note under the text, or section 87(7) of the 2026 Act.
- Section 11 of the 1997 Act at 6 April 2016 and 2017 shows the bands of the year before. Use `ukpga-2016-24-section-152@enacted` and `ukpga-2017-32-section-45@enacted`.
- HMRC's table gives the 2013 gaming duty bands again for April 2014 (£2,242,500). The Act says £2,302,000 (`ukpga-2014-26-section-121@enacted`).

**The model.** Its gambling rates match these texts. The Employment Allowance and the apprenticeship levy have no parameter or variable there: only a note and a line that matches the forecast.

**Missing.** Budget costings (PDF). The rules for collecting the levy (the payroll regulations) weren't fetched.
