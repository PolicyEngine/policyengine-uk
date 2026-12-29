# Child Maintenance Service weekly rates

PolicyEngine works out optional weekly rates of the GB 2012 Child Maintenance Service scheme for **2026 model snapshots**, from assessed facts that the caller supplies. It covers the nil, flat, reduced and basic rates and the reduction for shared care. It does not decide eligibility or give a full maintenance award.

There are three outputs, each in pounds per week and each with an availability flag:

| Output | What it gives |
| --- | --- |
| `child_maintenance_service_weekly_rate` | The nil, flat, reduced or basic rate, before shared care. |
| `child_maintenance_service_weekly_rate_after_shared_care` | The same rate after the reduction for nights the children stay with the paying parent. |
| `child_maintenance_service_basic_rate_weekly_component` | The basic rate alone. |

## Which rate applies

`child_maintenance_service_assessed_route` says what decides the rate. The default, `UNREPORTED`, gives no rate unless the caller confirms a basic-rate assessment (below). Each of the four routes in the table confirms an assessed GB 2012-scheme case with no variation and no other maintenance arrangement under [paragraph 5A](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/5A). A name that is none of the five values is refused, and a stored number that stands for none of them gives no rate, even with the confirmation. Enter the route by its name: a few impossible numbers, such as 4.5, are changed into the number of a route before the model can check them.

| Route | Gross weekly income | Weekly rate in 2026 |
| --- | --- | --- |
| `NIL_RATE`: a description in [regulation 45(1)](https://www.legislation.gov.uk/uksi/2012/2677/regulation/45), such as a child or a prisoner, or income below £7 even with benefits added | Not needed | £0 |
| `FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS`: the partner is also a non-resident parent with a calculation in force, and either receives a benefit in regulation 44(2) | Not needed | £3.50 |
| `FLAT_RATE_BENEFIT`: neither route above applies, and the paying parent receives a benefit, pension or allowance in [regulation 44(1)](https://www.legislation.gov.uk/uksi/2012/2677/regulation/44), or they or their partner receive one in regulation 44(2) | Not needed | £7 |
| `INCOME`: none of the above | Below £7 | £0 |
| | £7 to £100 | £7 |
| | Above £100 and below £200 | Reduced rate |
| | £200 or more | Basic rate |

Where more than one route describes the case, use the first one in the table. `FLAT_RATE_BENEFIT` applies only where neither the nil rate nor the half rate for a partner who also pays applies ([Schedule 1 paragraph 4(1) and (2)](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/4) and [regulation 44(3)](https://www.legislation.gov.uk/uksi/2012/2677/regulation/44)). A paying parent with two qualifying children who receives a benefit in regulation 44(2), and whose partner is also a paying parent with a calculation in force, pays £3.50, not £7. The model uses the route it is given and does not check this order.

Universal Credit leads to the flat rate only if the award is worked out on the basis that the paying parent has no earned income.

The [reduced rate](https://www.legislation.gov.uk/uksi/2012/2677/regulation/43) is £7 plus this share of gross weekly income above £100:

| Qualifying children | No relevant other children | 1 | 2 | 3 or more |
| --- | --- | --- | --- | --- |
| 1 | 17% | 14.1% | 13.2% | 12.4% |
| 2 | 25% | 21.2% | 19.9% | 18.9% |
| 3 or more | 31% | 26.4% | 24.9% | 23.8% |

These shares already allow for relevant other children, so the income itself is not reduced first. A parent with assessed income of £156, two qualifying children and no other children pays £7 + £56 × 25% = **£21**.

The flat rate, the nil-rate limit and the £7 minimum after shared care were £5 until 24 November 2013. The reduced-rate shares changed on 25 November 2013 too.

## Shared care

`child_maintenance_service_shared_care_nights` is the number of nights a year that each qualifying child stays with the paying parent. The default of -1 means unreported, and zero means none. One number covers every qualifying child: if children stay for numbers of nights in different bands, leave it unreported. It must be a whole number from 0 to 366, or the amount after shared care is unavailable ("Whole numbers" below says how the model checks this). [Regulation 46](https://www.legislation.gov.uk/uksi/2012/2677/regulation/46) lets the assessment use a period shorter than 12 months: enter the same share of a year's nights, rounded down to a whole night. For 26 nights in 183 days, that is 26 × 365 / 183 = 51.9, so enter 51, which is below the first limit of 52. If it assumed one night a week under [regulation 47](https://www.legislation.gov.uk/uksi/2012/2677/regulation/47), enter 52.

[Paragraph 7](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/7) reduces the basic and reduced rates:

| Nights a year | Share taken off |
| --- | --- |
| 52 to 103 | One-seventh |
| 104 to 155 | Two-sevenths |
| 156 to 174 | Three-sevenths |
| 175 or more | One-half, and then £7 for each child |

The result cannot fall below £7 a week. With 104 nights, the £21 above becomes £21 × 5/7 = **£15**.

[Paragraph 8](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/8) covers the flat rate. If a benefit sets it, 52 or more nights reduce it to nil. If income alone sets it, shared care changes nothing.

The amount is the total for everyone who cares for the children. The model does not split it between them.

## Assessed facts and availability of the basic rate

The caller supplies these person-level facts for the assessment year:

| Variable | Meaning |
| --- | --- |
| `child_maintenance_service_basic_rate_assessment_confirmed` | Confirmation of an assessed GB 2012-scheme basic route, with flat/nil overrides and variations resolved, and no paragraph 5A maintenance-arrangement adjustment. |
| `child_maintenance_service_assessed_gross_weekly_income` | CMS-assessed gross income in pounds per week, before the relevant-other-child reduction. |
| `child_maintenance_service_qualifying_children` | The assessed qualifying-child count for the paying parent. |
| `child_maintenance_service_relevant_other_children` | The assessed relevant-other-child count. |

The three numeric inputs default to **-1, meaning unreported**. An explicit zero is distinct: zero other children permits calculation, whereas zero income or zero qualifying children is outside this basic component's domain. The route `INCOME` does the same job as the confirmation, and a flat- or nil-rate route rules the basic rate out even if the confirmation is given. Confirmation alone does not supply missing facts. Inputs apply only in the year supplied: a dataset projected to later years drops them all.

**Whole numbers.** The number of qualifying children must be whole on every route. The number of relevant other children must be whole where the rate depends on income: with the route `INCOME`, or with the confirmation and no route. A number that has to be whole and is not makes the rate unavailable. The model stores these numbers as 32-bit decimals, like its other decimal inputs, and checks what it has stored. A value close enough to a whole number is stored as that whole number: 51.999999 nights are stored as 52, and 366.00001 as 366.

`child_maintenance_service_basic_rate_component_available` is true only for a 2026 snapshot with confirmation or the route `INCOME`, complete supported facts, gross weekly income of at least £200, and an England, Wales or Scotland household. False means unavailable, not zero maintenance liability. When unavailable, `child_maintenance_service_basic_rate_weekly_component` returns a placeholder zero; always read it together with availability.

CMS income has already been assessed under [regulation 34](https://www.legislation.gov.uk/uksi/2012/2677/regulation/34). It is not reconstructed from current salary, annual income divided by 52, household children or private relationships. Qualifying children may live outside the model household.

`child_maintenance_service_weekly_rate_available` needs the same country, year and qualifying children. The `INCOME` route also needs the income and the count of relevant other children. The benefit routes and the nil route use neither. With the confirmation and no route, it needs everything that the basic rate needs. The nil rate is available and zero.

## Calculation of the basic rate

[Child Support Act 1991 Schedule 1 paragraph 10(3)](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/10) first excludes gross weekly income above £3,000. [Paragraph 2](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/2) then reduces that capped income for relevant other children and applies these rates:

| Assessed count | Reduction for relevant other children | First £800 rate for qualifying children | Rate above £800 for qualifying children |
| --- | --- | --- | --- |
| 0 | 0% | Outside supported domain | Outside supported domain |
| 1 | 11% | 12% | 9% |
| 2 | 14% | 16% | 12% |
| 3 or more | 16% | 19% | 15% |

Apply the reduction **after the £3,000 cap and before the £800 band split**. The basic-route £200 boundary uses assessed income before that reduction: £200 with one qualifying child and one relevant other child has a component of £200 × 89% × 12% = **£21.36**, without switching to the reduced-rate calculation.

The output retains intermediate precision. For £800.30 with three qualifying children and no relevant other children, £800 × 19% + £0.30 × 15% = **£152.045 per week**. [Regulation 6](https://www.legislation.gov.uk/uksi/2012/2677/regulation/6) rounds the final maintenance decision, which this component precedes. The [DWP guide](https://www.gov.uk/government/publications/how-we-work-out-child-maintenance/how-we-work-out-child-maintenance) also distinguishes rounded illustrative intermediate figures from the precision retained until the final weekly amount.

The fields use YEAR periods with STOCK semantics to store a **weekly snapshot**. Reading a month preserves that weekly value; it does not divide it by 12. There is no multiplication by 52 or conversion to an annual payment.

## Legal dates and verified model scope

The rate parameters begin on **10 December 2012**, the first phased application to specified new-scheme cases under [SI 2012/3042 articles 2 and 3](https://www.legislation.gov.uk/uksi/2012/3042/article/2/made). That phase covered qualifying applications for at least four children and specified linked cases. [SI 2013/1860](https://www.legislation.gov.uk/uksi/2013/1860/article/3/made) extended the scheme on 29 July 2013. [SI 2013/2947](https://www.legislation.gov.uk/uksi/2013/2947/article/2/made) commenced the remaining new cases on 25 November 2013, with savings for existing cases. These dates did not switch every existing case to the new scheme at once.

The basic percentages and £800 band come from [the 2008 Act, Schedule 4 paragraph 3](https://www.legislation.gov.uk/ukpga/2008/6/schedule/4/paragraph/3/enacted); the £3,000 cap comes from [paragraph 10](https://www.legislation.gov.uk/ukpga/2008/6/schedule/4/paragraph/10/enacted). [SI 2012/2678 regulations 1 and 2](https://www.legislation.gov.uk/uksi/2012/2678/regulation/2/made) set the 11/14/16% reductions immediately after commencement for each case type. Parameter dates do not determine historical scheme eligibility.

**2026 is the initial verified model snapshot year, not statutory commencement.** Availability is false before and after that model year; this does not mean the statute began or expired then.

## Reported payments and remaining scope

The weekly rates do not replace `maintenance_income`, `spousal_maintenance_income` or `maintenance_expenses`. Those reported annual inputs retain their existing meaning. The rates are outside household income, tax/benefit totals and government spending; maintenance transfers are not a new government expenditure.

Income selection and pension adjustments, the check of which route applies, variations, qualifying maintenance arrangements, apportionment between carers, shared care that differs between children, local authority care, the default rate, collection fees, court top-ups, Northern Ireland and legacy schemes remain outside the model. It does not infer inter-household links or establish final amounts paid or received.
