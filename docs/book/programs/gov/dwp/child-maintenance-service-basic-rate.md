# Child Maintenance Service basic-rate component

PolicyEngine provides an optional preliminary basic/basic-plus component of the GB 2012 Child Maintenance Service scheme for **2026 model snapshots**. It returns pounds per week before the later adjustments that determine maintenance actually payable. It does not calculate eligibility or a full maintenance award.

## Assessed facts and availability

The caller supplies these person-level facts for the assessment year:

| Variable | Meaning |
| --- | --- |
| `child_maintenance_service_basic_rate_assessment_confirmed` | Confirmation of an assessed GB 2012-scheme basic route, with flat/nil overrides and variations resolved, and no paragraph 5A maintenance-arrangement adjustment. |
| `child_maintenance_service_assessed_gross_weekly_income` | CMS-assessed gross income in pounds per week, before the relevant-other-child reduction. |
| `child_maintenance_service_qualifying_children` | The assessed qualifying-child count for the paying parent. |
| `child_maintenance_service_relevant_other_children` | The assessed relevant-other-child count. |

The three numeric inputs default to **-1, meaning unreported**. An explicit zero is distinct: zero other children permits calculation, whereas zero income or zero qualifying children is outside this basic component's domain. Confirmation alone does not supply missing facts. Inputs apply only in the year supplied.

`child_maintenance_service_basic_rate_component_available` is true only for a 2026 snapshot with confirmation, complete supported facts, gross weekly income of at least £200, and an England, Wales or Scotland household. False means unavailable, not zero maintenance liability. When unavailable, `child_maintenance_service_basic_rate_weekly_component` returns a placeholder zero; always read it together with availability.

CMS income has already been assessed under [regulation 34](https://www.legislation.gov.uk/uksi/2012/2677/regulation/34). It is not reconstructed from current salary, annual income divided by 52, household children or private relationships. Qualifying children may live outside the model household.

## Calculation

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

The weekly component does not replace `maintenance_income`, `spousal_maintenance_income` or `maintenance_expenses`. Those reported annual inputs retain their existing meaning. The component is outside household income, tax/benefit totals and government spending; maintenance transfers are not a new government expenditure.

Income selection and pension adjustments, route eligibility, other rates, qualifying maintenance arrangements, apportionment, shared care, collection fees, court top-ups, Northern Ireland and legacy schemes remain outside this component. It does not infer inter-household links or establish final amounts paid or received.
