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
facts reset to missing in a later year, and a projected dataset drops them from
the years it adds. The storage year takes precedence over missing facts.
For example, a 2026 assessment queried in 2027 gives `UNSUPPORTED_DATE`.
A missing assessment in 2026 gives `MISSING_FACTS`.

Read school_travel_eligibility_status first:

| Status | Meaning |
| --- | --- |
| ELIGIBLE_IN_SUPPORTED_COMPONENT | At least one supported statutory category is established. |
| NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT | The supported categories are ruled out by the supplied facts. |
| MISSING_FACTS | Relevant constituent facts have not been supplied. |
| INVALID_FACTS | Relevant facts are inconsistent or invalid. |
| UNSUPPORTED_CONTEXT | Territory, assessment context or relevant financial basis is unsupported. |
| UNSUPPORTED_DATE | The storage year or explicit assessment date is outside 2026. |

school_travel_eligibility_available is true for either determined result.
school_travel_statutory_eligible is a positive indicator; read a false value
with availability and status. A compulsory-school-age NO that fits the birth
date gives a negative result within this component, without determining post-16
or discretionary duties.

YES/NO/UNKNOWN inputs distinguish certified negatives from absent facts.
Distances and the nearer-school count use -1 for missing; zero is known.
Other negative values, nonfinite values and fractional school counts get no
firm answer when relevant, and neither does a whole number that isn't on an
input's list of values. A data frame or saved dataset that holds such a number is
refused when it is loaded. A verified birth date after assessment is invalid.

The following checks apply to the values received from a household dictionary,
`set_input`, a data frame or a dataset. Supply plain Python or NumPy scalars.
Masked arrays, arrays inside lists, complex numbers, time spans and extended
precision numbers raise an error that names the input. If a caller has already
converted a mixed column to numbers, the original types cannot be checked.

| Input | What it takes | What is an input error |
| --- | --- | --- |
| A choice, such as YES | The value's name, spelled as listed, or its position on the list, counted from 0, as a whole number | Any other text, a fraction, True or False |
| A date | The year, month and day, as `2026-06-15` or a date value | A year or a month alone, a day that doesn't exist, another way of writing it, a time zone, any time after midnight (even one nanosecond), a number |
| A distance or the count | A finite real number or numeric text | True or False, a date, text that isn't a number |

Household dictionaries also accept infinity as an invalid measurement. It
gives `INVALID_FACTS` when relevant. Other entry points reject nonfinite
measurements.

A data frame can't refuse a month given as a NumPy date: pandas turns
`np.datetime64("2026-06")` into 1 June 2026 when it makes the column, before the
model sees it. Give the full day there. As text, `2026-06` is refused.

For a date, null, NaT, empty text and 0001-01-01 mean missing. In a household's
dictionary, null leaves any input missing. Elsewhere a null choice, distance or
count is an error: give UNKNOWN or -1. Outside a dictionary, give positions as
ordinary integers: a column of decimals is refused even if each is whole,
and so is one of pandas' nullable integers. An axis can't run over a date.

The certificate for compulsory school age must fit the verified birth date on the
assessment date, and is invalid if it doesn't.
[Section 8](https://www.legislation.gov.uk/ukpga/1996/56/section/8) starts it on
the fifth birthday if that is 31 March, 31 August or 31 December
([S.I. 1998/1607](https://www.legislation.gov.uk/uksi/1998/1607/article/2/made)),
and otherwise on the next of those days. It ends with the last Friday in June
([S.I. 1997/1970](https://www.legislation.gov.uk/uksi/1997/1970/made)): the one
before the sixteenth birthday if the child turns 16 before the next school year
begins, and otherwise the first one on or after the birthday. A school year
begins with the school's first term after July
([section 579](https://www.legislation.gov.uk/ukpga/1996/56/section/579)). The
model doesn't know the school's term dates, so for a child who turns 16 in August
or September it accepts either answer between the two dates.

A proven category can establish eligibility despite missing, invalid or
unsupported facts needed only by another category. Negative determinations
require other categories to be ruled out; missing facts are not assumed false.
Walking distance isn't needed where every distance gives the same positive
answer. For example, a child whose mobility needs qualify within the walking
limit, and who has no nearer place and no boarding arranged, is eligible beyond
it too.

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
are unsupported. A current maximum-WTC-only financial basis is unsupported in
this 2026 component, rather than a negative financial fact. An independently
established ordinary, mobility, unsafe-route or targeted-FSM category can
still establish eligibility.

The model does not infer route measurements, school suitability, available
places, accompanied safety, a parent's ability to accompany a child, religion or
belief, or authority assessments from private data. Existing travel grants, meal
receipts, tax credits, household income and budget totals are unchanged.
