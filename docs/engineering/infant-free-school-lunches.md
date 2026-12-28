# Infant free school lunches in England

`free_school_meals_infant_route_eligible` records eligibility through the
enumerated infant-year-group route in the Education Act 1996. It returns a
person-level boolean for the first day of each calendar month. This component
starts on 1 September 2014.

## School facts

All five inputs must describe the same school and the school year relevant to
the assessed month. The model does not infer these facts from a pupil's age,
household location or reported meal value.

| Input | Observed fact |
| --- | --- |
| `school_meals_registered_pupil` | The person is a registered pupil at the assessed school. |
| `school_meals_provider_type` | The school's legal provider category. `MAINTAINED_SCHOOL` covers community, foundation and voluntary schools, including community and foundation special schools. Maintained nursery schools have a separate category. |
| `school_meals_school_in_england` | The school is in England, independently of the pupil's residence. |
| `school_meals_year_group_majority_age` | The age that most children in the pupil's statutory school year group will attain **during the relevant school year**. This records the year group rather than an individual pupil's age or the composition of a classroom. |
| `school_meals_free_lunch_requested` | The pupil, or someone acting on the pupil's behalf, has requested school lunches free of charge from the responsible body. |

Missing facts default to `false`, `UNKNOWN` or zero. These defaults cannot
establish eligibility through this route. A false result can also describe
someone whose route falls outside this component.

## Covered route and dates

Section 512ZB(4A) and (4C) covers registered pupils at qualifying maintained
schools and pupil referral units in England whose year-group majority attain
ages 5, 6 or 7 during the school year. Section 512ZB(2) also requires the
free-provision request. For example, a registered four-year-old whose year-group
majority will attain age 5 during the school year can satisfy this component
when the school and request conditions also hold.

Section 512B applies equivalent obligations to Academy schools and alternative
provision Academies. The Children and Families Act 2014, section 106, and
SI 2014/889, article 7(d), commenced these provisions on 1 September 2014.

The Children's Wellbeing and Schools Act 2026 added section 512B(4) for city
technology college and city college for the technology of the arts agreements
from 29 June 2026. A monthly result first observes that bridge on 1 July 2026.
The provider parameters preserve their calendar dates. This component does not
assess earlier contractual meal rights at those colleges.

## Scope

The output does not establish that a pupil receives a meal, count meals, assign
a monetary value or add a cash payment to household income. The existing annual
`free_school_meals` reported-value input remains separate.

This component excludes the means-tested route, the expanded Universal Credit
route, other prescribed year groups, nursery extensions, local schemes and
routes in Scotland, Wales and Northern Ireland. The broad free-school-meals
issue therefore remains open.

Two of these routes started on 17 August 2026 for families on Universal
Credit. Section 512ZB(4D) covers a registered pupil of any age at a maintained
school or pupil referral unit in England. SI 2026/706 treats a registered pupil
at a maintained nursery school in England as within section 512ZB(4A) when
their parent receives Universal Credit. A false result here says nothing about
either.

## Sources

- [Education Act 1996, section 512ZB(2), (4A)-(4C)](https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB).
- [Education Act 1996, section 512B](https://www.legislation.gov.uk/ukpga/1996/56/section/512B).
- [Children and Families Act 2014, section 106](https://www.legislation.gov.uk/ukpga/2014/6/section/106/enacted).
- [SI 2014/889, article 7(d)](https://www.legislation.gov.uk/uksi/2014/889/article/7).
- [Children's Wellbeing and Schools Act 2026, section 31(1)](https://www.legislation.gov.uk/ukpga/2026/21/section/31).
- [Children's Wellbeing and Schools Act 2026, section 78(2)(c)](https://www.legislation.gov.uk/ukpga/2026/21/section/78).
- [Children's Wellbeing and Schools Act 2026, section 32](https://www.legislation.gov.uk/ukpga/2026/21/section/32), started by [SI 2026/803, regulation 4](https://www.legislation.gov.uk/uksi/2026/803/regulation/4).
- [SI 2026/706, article 3](https://www.legislation.gov.uk/uksi/2026/706/article/3/made).
