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
  child: flag one with `is_looked_after_by_local_authority`. A child who is
  looked after but lives with a parent still counts for Universal Credit, and in
  Great Britain for Pension Credit, so leave the flag off there. A child placed
  for adoption (`is_placed_for_adoption`) counts for Universal Credit and Pension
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
  and each month as a twelfth of them, so a part year's amount can differ by a
  few pounds from the one the NHS pays.

## The first year

The regulations give a child under one a weekly amount, and give the child's
mother a second one. The NHS describes this as double the amount from birth to
one. The two have separate conditions, and the model works them out separately:

| | Child's amount | Mother's amount |
|------|------|------|
| Age | The child is under four | The child is under one and the mother is 16 or over |
| Benefit | It covers the child | It covers the mother |
| Regulation 3(3) | (e), (f)(i) and (f)(ii) | (d), (da) and (db) |

The table of benefits for a child under four applies to both amounts. If the
mother does not have parental responsibility, the child gets her amount
(paragraph (5)). So the total does not depend on parental responsibility, and the
model holds both amounts on the child.

`healthy_start_mother_location`, entered on the child, says whether the mother is
in the child's benefit unit:

| Value | Meaning |
|------|------|
| `UNKNOWN` (nothing entered) | She is there if a benefit covers the child, and is not if none does |
| `IN_BENEFIT_UNIT` | She is there, even if no benefit covers the child |
| `ELSEWHERE` | She is not there, as with a lone father, so there is no second amount |

So a foster child with an unrelated carer gets nothing unless something is
entered. `IN_BENEFIT_UNIT` is for a baby no benefit covers whose mother is in the
benefit unit. A looked-after baby who lives with the mother shows the difference:

- On Universal Credit the baby counts as hers ([regulation
  4A(1)(b)](https://www.legislation.gov.uk/uksi/2013/376/regulation/4A)). Leave
  the looked-after flag off, and both amounts are paid: 52 × £9.30 = £483.60 in
  2026-27 for a baby born on 6 April 2026.
- On Income Support a baby whom a local authority in England places with her is
  not in her family ([regulation
  16(4)(a)](https://www.legislation.gov.uk/uksi/1987/1967/regulation/16)). Flag
  the baby as looked after and enter `IN_BENEFIT_UNIT`, and only her amount is
  paid: 52 × £4.25 = £221 in 2024-25 for a baby born on 6 April 2024. The flag's
  own text advises leaving it off for any child placed with a parent, because one
  flag cannot follow both kinds of benefit. Setting it also changes what the
  family's other benefits count for the baby.

If both are entered for a family on Universal Credit, the model pays only her
amount there too.

- The model takes the mother to be someone flagged with `is_parent` who is not the
  claimant or partner, such as a daughter at school. If there is no such person,
  she is the claimant or partner flagged with `is_parent`, or either of them if
  neither is flagged. If several of these people qualify, she is the youngest, and
  only her own age and benefit count. If two of them were born at the same time,
  one on Income Support, income-based Jobseeker's Allowance or Child Tax Credit
  is taken first. The same person is taken as the mother of every baby in the
  benefit unit. So if a claimant has a newborn, and her daughter of 15 has a child
  who is already one, leave the daughter's `is_parent` off. If it is entered, the
  newborn gets no second amount.
- With two people flagged with `is_parent`, the model can take the wrong one for a
  looked-after baby. Say a daughter of 23 with no benefit has the baby, and her
  sister of 17, whom the parents' Income Support covers, is flagged too.
  `IN_BENEFIT_UNIT` then brings the sister's amount (£221 in 2024-25), where the
  law pays nothing. Enter `ELSEWHERE` on the baby, although the mother lives
  there, or enter 0 in the baby's `healthy_start_vouchers`. This and three other
  cases where the model pays too much, with a way round each, are in issue
  [#3522](https://github.com/PolicyEngine/policyengine-uk/issues/3522).
- Her amount starts on her 16th birthday. Before that, a baby covered by the
  grandparents' benefit still gets the child's amount.
- A benefit covers the claimant, their partner and a young person they are
  responsible for. It does not cover a grown-up daughter, or a partner who cannot
  be a joint claimant for Universal Credit. Flag only that partner with
  `is_parent` if she is the mother. If both are flagged, or neither, the model
  pays the second amount through the claimant.
- On Income Support, income-based Jobseeker's Allowance or Child Tax Credit, the
  mother's amount for a baby born early runs to the first anniversary of the due
  date. Enter that date in `healthy_start_estimated_delivery_date`. Universal
  Credit and Pension Credit have no such rule, even if someone else in the benefit
  unit is on one of the older benefits.
- Her amount has its own limits, so a reform that lowers `child_age_limit` doesn't
  shorten it.

## Supplied amounts and take-up

- A supplied `healthy_start_vouchers` is used as it is, zero included, and later
  years keep it. In a hand-entered situation, an amount entered for one person
  means none for anyone left out, so enter it for each child or for nobody.
- Without a supplied amount, a hand-entered family that qualifies claims. Set
  `would_claim_healthy_start` to false for one that does not. If you enter it for
  one family, enter it for every family in the situation, because a family left
  out then counts as not claiming.
- Pull request [#3387](https://github.com/PolicyEngine/policyengine-uk/pull/3387)
  limits both of these effects to the household that has the entry. Until it is
  merged, they reach every household in the situation. The same goes for
  `is_claimant_or_partner`: enter it for everyone or for nobody. Someone left out
  counts as neither, so a family left out has no claimant and gets no mother's
  amount and none for the claimant's pregnancy.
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
  covers the young parent, even if it doesn't cover the baby. The model pays the
  child's amount only where the benefit covers the baby too. So it leaves out a
  baby in another benefit unit, such as one in foster care, and a baby in the same
  one who is flagged as looked after, until the mother is 16. Enter the amount in
  `healthy_start_vouchers` instead.
- The mother's amount where she and her baby are in different benefit units, for
  example because the baby is in foster care. Enter it in her
  `healthy_start_vouchers`.
- Awards that someone other than the claimant and partner gets in their own
  right. The exception is a pregnant person's own Income Support, income-based
  Jobseeker's Allowance or income-related Employment and Support Allowance. A
  grown-up daughter's own award does not bring the child's amount for her baby.
  Her own Income Support or income-based Jobseeker's Allowance brings the
  mother's amount if `IN_BENEFIT_UNIT` is entered on the baby.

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
