# Housing Benefit

The default `housing_benefit_applicable_amount` calculation includes an adult
personal allowance, selected adult premiums, child disability premiums and the
protected family premium. It omits ordinary child personal allowances,
including in periods when no two-child restriction applied.

See [historical child personal allowances and the deferred implementation](../../../../../docs/book/assumptions/housing-benefit-child-allowances.md)
for the Great Britain and Northern Ireland rules, individual-child protection,
Child Tax Credit assessment requirements and the missing historical facts.
The documentation adds no model input or calculation.

The uprated 2026–27 allowances and premiums in this directory start on
6 April 2026 for rent due weekly or in multiples of a week. The [Great Britain Order](https://www.legislation.gov.uk/uksi/2026/148/article/1/made)
and the [Northern Ireland Order](https://www.legislation.gov.uk/nisr/2026/59/article/1/made)
start the same rates on 1 April for other rent intervals. The dated parameters
follow the weekly rent rule. Annual calculations use the rates on 30 April.
