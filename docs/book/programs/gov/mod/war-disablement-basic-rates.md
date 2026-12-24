# War Disablement Pension basic rates

The optional basic rate component returns the scheduled pension rate in
[Article 6 and Schedule 1 Part II of the Service Pensions Order 2006](https://www.legislation.gov.uk/uksi/2006/606/article/6).
It supports fiscal model year 2026, meaning 6 April 2026 to 5 April 2027.
It requires supplied certified facts and does not determine medical eligibility
or a final payable award.

## Supplied facts

All three inputs belong to the person and are annual stocks. Each defaults to
`-1`, meaning unknown. Their numeric type preserves fractional values for
validation; it does not silently truncate them to integers.

| Input | Meaning |
| --- | --- |
| `war_disablement_pension_article6_route` | `1` confirms an adjudicated Article 6 route, `0` explicitly identifies an outside route, and `-1` means unknown. |
| `war_disablement_pension_assessed_rank_group` | The statutory rank group, from 1 to 15, already determined under Article 3 and Schedule 1 Part I. |
| `war_disablement_pension_certified_disablement_percent` | The certified composite assessment under Article 42. Supported pension bands are 20, 30, 40, 50, 60, 70, 80, 90 and 100 percent. |

A route confirmation supplies the adjudicated service and other Article 5 and
Article 6 conditions. The component does not infer those conditions from age,
earnings, another disability benefit or present employment. It does not
reconstruct the historical rank rules in Article 3.

## Native rate units

[SI 2026/101, Schedule 1](https://www.legislation.gov.uk/uksi/2026/101/schedule/1/made)
provides two separate columns:

| Certified assessment (%) | Groups 10–15, £ per week | Groups 1–9, £ per year |
| ---: | ---: | ---: |
| 20 | 49.62 | 2,589 |
| 30 | 74.43 | 3,884 |
| 40 | 99.24 | 5,178 |
| 50 | 124.05 | 6,473 |
| 60 | 148.86 | 7,768 |
| 70 | 173.67 | 9,062 |
| 80 | 198.48 | 10,357 |
| 90 | 223.29 | 11,651 |
| 100 | 248.10 | 12,946 |

`war_disablement_pension_basic_weekly_rate` returns the weekly column for
statutory groups 10–15. `war_disablement_pension_basic_yearly_rate` returns the
yearly column for groups 1–9. Both are YEAR/STOCK rate snapshots: requesting a
month retains the native rate. The weekly rate is never annualised, and the
yearly column is not derived from the weekly column or a continuous percentage.

Read each rate with its corresponding `_available` flag and
`war_disablement_pension_basic_rate_support_status`. The other unit, unknown
facts and unsupported facts produce an unavailable calculation with a zero
placeholder. That placeholder does not establish a zero pension entitlement.

## Support status

Status distinguishes an unsupported model year, an unknown or invalid route,
an explicit outside route, an unknown or invalid statutory rank group, an
unknown or invalid certified assessment, and the supported weekly or yearly
unit. Known integer assessments below the supported pension bands have
`BELOW_PENSION_ASSESSMENT` status. That status does not determine whether a
gratuity is payable. Fractional facts, non-finite facts and unlisted pension
assessments such as 25 percent cannot enable a rate.

The numeric parameter records retain the legal date of 6 April 2026, when
[SI 2026/101 comes into force](https://www.legislation.gov.uk/uksi/2026/101/article/1/made).
The UK fiscal converter takes the 30 April snapshot for model year 2026.
The model support boundary is separate from the scheme's statutory history.
Other model years are unsupported by this component.

## Relationship to payments and other benefits

This component calculates scheduled basic rates before age or attendance
allowances, other supplements, compensation adjustments, abatements and other
reductions or suspensions. It does not calculate gratuities or death benefits.
Article 47(7) applies a weekly payday rule to actual rate changes; the fiscal
snapshot does not calculate cash payment dates or arrears.

The new rates do not replace or add to `afcs_reported`, `afcs`,
`war_widows_pension_reported` or `war_widows_pension`. Existing reported
receipts, means tests, household income and government spending retain their
existing calculation routes. A scheduled rate is not counted as an additional
annual receipt or budget expenditure.
