# School-travel statutory eligibility

The model identifies supported eligible-child categories in England under
[Education Act 1996 Schedule 35B](https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B).
It covers a new assessment for a registered pupil attending a single qualifying
school, at an explicitly supplied calendar date in 2026.

The result is nonmonetary. It does not determine final provision under
[section 508B](https://www.legislation.gov.uk/ukpga/1996/56/section/508B),
including the effect of suitable arrangements already made by parents or third
parties. It does not calculate a fare, cash award, service value or government
expenditure.

## Assessment facts and results

Supply school-travel inputs independently of annual age, the model's inferred
date of birth, reported free-school-meal receipts and Working Tax Credit
receipts. Supply the explicit assessment date, a verified date of birth, and
certified compulsory-school-age and qualifying-school facts. The age-eight and
age-eleven boundaries refer to the birthday attained at assessment.

All inputs and outputs use Person YEAR/STOCK storage. The label 2026 is a
container for the assessment, not an annual average or an inferred fiscal date.
Monthly requests preserve native values without division by twelve. Unsupplied
facts reset to missing in a later year; eligibility is not projected.

Read school_travel_eligibility_status first:

| Status | Meaning |
| --- | --- |
| ELIGIBLE_IN_SUPPORTED_COMPONENT | At least one supported statutory category is established. |
| NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT | The supported categories are ruled out by the supplied facts. |
| MISSING_FACTS | Relevant constituent facts have not been supplied. |
| INVALID_FACTS | Relevant facts are inconsistent or invalid. |
| UNSUPPORTED_CONTEXT | Territory or assessment context is unsupported. |
| UNSUPPORTED_DATE | The storage year or explicit assessment date is outside 2026. |

school_travel_eligibility_available is true for either determined result.
school_travel_statutory_eligible is a positive indicator; read a false value
with availability and status. Certified compulsory-school-age NO gives a
negative result within this component, without determining post-16 or
discretionary duties.

YES/NO/UNKNOWN inputs distinguish certified negatives from absent facts.
Distances and the nearer-school count use -1 for missing; zero is known.
Other negative values, nonfinite values and fractional school counts are
invalid when relevant, and so is a number that isn't on an input's list of
values. Malformed dates are input errors; null, NaT and 0001-01-01 are missing.
A verified birth date after assessment is invalid.

The certificate for compulsory school age must fit the verified birth date.
[Section 8](https://www.legislation.gov.uk/ukpga/1996/56/section/8) starts it
at five or on the next 31 August, 31 December or 31 March, and ends it on the
last Friday in June, at 15 for a child who turns 16 that summer and otherwise at
16. So YES is invalid below five and from 17, and NO is invalid from six to 14.
At five, 15 and 16 the answer depends on the date, and the certificate stands,
even if the exact dates rule it out.

A proven category can establish eligibility despite missing or invalid facts
needed only by another category. Negative determinations
require other categories to be ruled out; missing facts are not assumed false.

## Statutory categories and distances

The ordinary category requires more than two walking miles below age eight,
or more than three miles from age eight, with its nearer-school and boarding
conditions. Assessed special educational needs, disability or mobility problems
and an unsafe accompanied route provide separate categories within the
walking-distance limit. A diagnosis, benefit award or EHC plan alone does not
establish inability to walk.

A child who can walk to school if accompanied is not normally eligible under
these two categories, because the parent is generally expected to accompany the
child or make other suitable arrangements. The council must still consider a
parent's good reasons for being unable to do so, such as a disability. Working
patterns, or children at more than one school, are not normally good reasons on
their own. Where the council accepts that the parent cannot reasonably be
expected to do either, record
ABLE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY for a child whose
needs, disability or mobility problems mean they must be accompanied, or
SAFE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY where the route
is the reason. Either establishes its category if the category's other
conditions are met. ABLE_TO_WALK and SAFE_ACCOMPANIED_ROUTE mean that the child
does not need to be accompanied on that ground, or that the council found no good
reason why the parent cannot do so. Read each on its own ground: a blind child
whose parent cannot accompany them along an otherwise safe route is recorded
as ABLE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY for mobility
and SAFE_ACCOMPANIED_ROUTE for the route.

Extended rights use certified targeted free-school-meal status under
[section 512ZB(4)](https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB).
They cover primary rights from eight until the eleventh birthday, the
secondary three-nearest-schools category, and the religion-or-belief category,
with their distinct conditions. Reported meal value, universal infant meals
and expanded meals do not establish targeted status.

Assessed walking-route distance is measured in miles. If any reasonably safe
accompanied route exists, record the shortest one, even if it is over the limit.
Record the unsafe route's length only if there is no safe route. Distance alone
does not certify safety: report safety and absence of a safe alternative
separately. The six- and fifteen-mile extended upper limits use
the separate road-only distance and include the limit itself. All extended
categories require more than two walking miles.

See the [DfE May 2026 statutory guidance](https://assets.publishing.service.gov.uk/media/6a10649929bb11891b1cf096/Travel_to_school_for_children_of_compulsory_school_age.pdf),
paragraphs 9-19, 29-47 and 50-55, and Schedule 35B paragraphs 2, 4, 6, 9, 11,
12, 14 and 15. Parameter histories record first application within this
Schedule in September 2007 or September 2008. The 2026 software-support
boundary is separate from legal commencement.

## Limits

Alternative provision, temporary exclusion, dual registration, conditional EHC
placements, continued or protected provision and discretionary arrangements
are unsupported.

Schedule 35B paragraph 14(3) also gives extended rights to the child of a parent
awarded the maximum Working Tax Credit. That credit
[ended on 5 April 2025](https://www.gov.uk/tax-credits-have-ended), so nobody meets
this test on a 2026 date, and MAX_WTC_ONLY counts as a no. The other categories
can still establish eligibility.

The model does not infer route measurements, school suitability, available
places, accompanied safety, a parent's ability to accompany a child, religion or
belief, or authority assessments from private data. Existing travel grants, meal
receipts, tax credits, household income and budget totals are unchanged.
