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
| Other Pension Credit | No | The claimant and partner only |
| Income Support or income-based Jobseeker's Allowance | Yes | Yes |
| Child Tax Credit without Working Tax Credit, with income of £16,190 or less | Yes | Yes |
| Income-related Employment and Support Allowance | No | Yes |

- Each benefit's own rules decide which children it covers. None covers a foster
  child: flag one with `is_looked_after_by_local_authority`. The regulations have
  one other route for such a child, which is not modelled (below). A child placed for
  adoption (`is_placed_for_adoption`) counts for Universal Credit and Pension
  Credit but not for the older benefits.
- In pregnancy a benefit covers the claimant, their partner, and a young person
  they are responsible for, such as a daughter of 18 who is still at school. It
  does not cover a grown-up daughter, who needs an award of her own. The model
  reads her own Income Support, income-based Jobseeker's Allowance and
  income-related Employment and Support Allowance. A partner who cannot be a
  joint claimant for Universal Credit is not covered by it.
- Pregnancy counts once it has lasted more than ten weeks. Enter those weeks of
  the fiscal year in `healthy_start_pregnancy_paid_weeks`. Surveys do not record
  them. A later year with nothing entered keeps the last number, so enter zero
  for a year with no pregnancy.
- For a child, Income Support and income-based Jobseeker's Allowance also need no
  Working Tax Credit award. Its four-week run-on does not count as an award.
- A pregnant person under 18 needs no qualifying benefit. Once the baby is born,
  the family needs one. The model reads age on 6 October and applies it to all
  the weeks entered. If the 18th birthday falls during the pregnancy and no
  benefit qualifies, enter the amount for the weeks before it in
  `healthy_start_vouchers` instead.
- Child Tax Credit's income limit applies to the income the award was based on.
  The model has only this year's income and uses that.
- Earned income is the amount Universal Credit uses, after tax, National
  Insurance and pension contributions, for both members of a couple, and before
  the work allowance. The regulations look at the latest two monthly
  assessment periods. The model uses the year's average month. Where one member
  of a couple claims as a single person, the regulations count only that
  person's earnings, but the model counts both members'.
- The model prorates the amounts by date of birth. It counts a year as 52 weeks
  and each month as a twelfth of them, so an amount can differ by a few pence to
  a pound or so from a count of whole weeks.

## The first year

The regulations give a child under one a weekly amount, and give the child's
mother a second one. If she does not have parental responsibility, the child
gets hers too. The NHS describes this as double the amount from birth to one.

- The mother must be 16 or over and covered by a qualifying benefit. The model
  does not know who a child's mother is, so it pays the second amount for every
  eligible child under one. By the letter of the regulations that is too much if
  no qualifying benefit covers the mother, as with some lone fathers, or a
  mother who cannot be a joint claimant for her partner's Universal Credit.
- Where a parent under 16 is flagged with `is_parent`, the model pays the second
  amount only from that parent's 16th birthday, for every child under one in the
  benefit unit. The baby still gets the first amount through the grandparents'
  benefit.
- On Income Support, income-based Jobseeker's Allowance or Child Tax Credit, the
  second amount for a baby born early runs to the first anniversary of the due
  date. Enter that date in `healthy_start_estimated_delivery_date`. Universal
  Credit and Pension Credit have no such rule.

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
  `would_claim_healthy_start` for each year it needs. A projection of the
  dataset copies the flag to the years it creates. In a year with no flag, the
  family doesn't claim.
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
- The weeks after a birth and before the family reports it. A mother whose
  family got one of the older benefits just before the birth can get a weekly
  amount in those weeks, up to four months after the due date. The model pays
  for the child from birth if the family's benefit qualifies then, and nothing
  if it does not.
- The separate route for a baby whose parent is under 16 (regulation
  3(3)(f)(iii)). The regulations cover such a baby through the benefit that
  covers the young parent, even if it doesn't cover the baby. The model pays only
  where the benefit covers the baby too. So it leaves out a baby in another
  benefit unit, and a baby in the same one who is looked after by a local
  authority. Enter the amount in `healthy_start_vouchers` instead.
- Awards that someone other than the claimant and partner gets in their own
  right. The exception is a pregnant person's own Income Support, income-based
  Jobseeker's Allowance or income-related Employment and Support Allowance. A
  grown-up daughter's own award does not cover her baby in the model.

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
