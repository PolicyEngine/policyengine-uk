# Healthy Start

Healthy Start puts money on a card for milk, infant formula, fruit, vegetables
and pulses. It covers England, Wales and Northern Ireland. Scotland has Best
Start Foods instead (`best_start_foods`). `healthy_start_vouchers` holds each
person's yearly amount, and household income and government spending count it
once, through `healthy_start_vouchers_in_income`.

## Amounts

| From | Pregnancy, and children aged one to three | Children under one |
|------|------|------|
| April 2021 | £4.25 a week | £8.50 a week |
| April 2026 | £4.65 a week | £9.30 a week |

Regulation 8 sets a minimum of £3.10 a week. Ministers choose the amount above
that and publish it, so the model holds the latest amount flat in later years.
The model covers the scheme from April 2021.

## Who qualifies

| Benefit | Child under four | Pregnancy |
|------|------|------|
| Universal Credit, with earned income of £408 a month or less | Yes | Yes |
| Pension Credit with the amount for a child | Yes | Yes |
| Other Pension Credit | No | Yes |
| Income Support or income-based Jobseeker's Allowance | Yes | Yes |
| Child Tax Credit without Working Tax Credit, with income of £16,190 or less | Yes | Yes |
| Income-related Employment and Support Allowance | No | Yes |

- Pregnancy counts once it has lasted more than ten weeks. Enter those weeks of
  the fiscal year in `healthy_start_pregnancy_paid_weeks`. Surveys do not record
  them. A later year with nothing entered keeps the last number, so enter zero
  for a year with no pregnancy.
- For a child, Income Support and income-based Jobseeker's Allowance also need no
  Working Tax Credit award. Its four-week run-on does not count as an award.
- A pregnant person under 18 needs no qualifying benefit. Once the baby is born,
  the family needs one.
- Earned income is the amount Universal Credit uses, after tax, National
  Insurance and pension contributions, for both members of a couple, and before
  the work allowance. The regulations look at the latest two monthly
  assessment periods. The model uses the year's average month.
- The model prorates the amounts by date of birth.

## Supplied amounts and take-up

- A supplied `healthy_start_vouchers` is used as it is, zero included, and later
  years keep it. In a hand-entered household, an amount entered for one person
  means none for anyone left out, so enter it for each child or for nobody.
- Without a supplied amount, a hand-entered family that qualifies claims. Set
  `would_claim_healthy_start` to false for one that does not.
- Survey data records reported receipt in `healthy_start_vouchers`, so a
  simulation built from data keeps those amounts, and a change to the weekly
  rate or the limits does not move them. To have the model work out the amounts
  instead, a data build leaves that column out and sets
  `would_claim_healthy_start`.
- `gov.dhsc.healthy_start.takeup_rate` is a reference value for such a build. It
  is 72%: 394,348 recipients among 547,719 eligible people in March 2022
  ([written answer 15383](https://questions-statements.parliament.uk/written-questions/detail/2022-06-09/15383)).
  The NHS later published figures from January 2023, then
  [withdrew them because they were wrong](https://www.healthystart.nhs.uk/healthcare-professionals/)
  and has not replaced them.

## Not modelled

- The free vitamins.
- The discretionary extension for families without access to public funds who
  have a British child under four. The model does not hold immigration status.
- The immigration exclusion for pregnant people under 18, and the eight-week
  run-on after earnings rise above £408.

## Sources

- [SI 2005/3262, regulation 3](https://www.legislation.gov.uk/uksi/2005/3262/regulation/3)
  and [regulation 8](https://www.legislation.gov.uk/uksi/2005/3262/regulation/8)
  for England and Wales
- [SR (NI) 2006/478, regulation 4](https://www.legislation.gov.uk/nisr/2006/478/regulation/4)
  for Northern Ireland
- [NHS Healthy Start amounts](https://www.healthystart.nhs.uk/what-youll-get-and-how-to-shop/)
  and [how to apply](https://www.healthystart.nhs.uk/how-to-apply/)
- Written answers on the rises of
  [April 2021](https://questions-statements.parliament.uk/written-questions/detail/2022-05-16/2528)
  and [April 2026](https://questions-statements.parliament.uk/written-questions/detail/2026-06-15/9930)
