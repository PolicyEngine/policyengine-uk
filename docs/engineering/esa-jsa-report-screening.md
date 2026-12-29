# Screening reported ESA and JSA claims

Income-related ESA and income-based JSA remain bounded models of reported
awards, rather than complete entitlement calculations. The original claimant
and partner share one reported claim. Each member outside that couple who
reports an award has a separate claim: their own existing work screen applies,
and tariff income is deducted separately. The benefit unit's capital remains
an explicit proxy because capital owned by each outside claimant is not observed.

For example, using ordinary capital of £7,000 and the model's 52-week convention,
tariff income is £208 per claim. A couple reporting £3,000 and two outside people
reporting £1,000 and £500 receive £2,792 + £792 + £292 = £3,876 if every existing
screen passes. The couple's part stays £2,792. A working outside reporter cannot
raise the total; failure of the couple's own screen cannot erase another eligible
person's separate award. These examples presume separate preassessed claims.

When the claimant or partner has reached State Pension age, the model normally
limits the couple's income-related ESA to the gap between their applicable
amount and their income, with a floor of zero. Pension Credit still bars
payment. The limit applies to the couple's award after the tariff deduction
and before the adjustment for part of a year. It leaves separate claims and
the reports of working-age families unchanged
([Welfare Reform Act 2007 section 4](https://www.legislation.gov.uk/ukpga/2007/5/section/4)
and [Schedule 1 paragraph 6](https://www.legislation.gov.uk/ukpga/2007/5/schedule/1/paragraph/6)).

The limit counts each partner's ordinary maintenance support and excludes
children's income ([ESA Regulations 2008, regulation 83](https://www.legislation.gov.uk/uksi/2008/794/regulation/83)).
The model assumes each student reports the maximum loan available, so a
zero report means no loan is available. It assumes no postgraduate loan,
assessed contribution, covenant income or other income used to assess support.
Without a loan, the student deducts the allowances for travel, books and
equipment from the grant spread over its payment period
([regulation 132](https://www.legislation.gov.uk/uksi/2008/794/regulation/132)).
With a loan, the grant counts in full. The model deducts those costs from
the loan and disregards £10 for each of 43 benefit weeks. It assumes a
continuing year with the first benefit week starting on 1 September and
counts complete weeks ending by 30 June
([regulation 137](https://www.legislation.gov.uk/uksi/2008/794/regulation/137)).

A paid claimant with a directly entered work exemption keeps the screened
report less tariff income without the shortfall limit. The model cannot
distinguish councillor earnings from other exempt work. Councillor earnings
share a £20 weekly disregard under [Schedule 7 paragraph 7](https://www.legislation.gov.uk/uksi/2008/794/schedule/7)
because councillor duties fall under [regulation 40(2)(a)](https://www.legislation.gov.uk/uksi/2008/794/regulation/40).

The applicable amount includes the couple allowance, pensioner premium and
any severe disability and carer premiums. The pensioner premium falls by
the amount of the support or work-related activity component, so the total
is the same with either component or neither. The enhanced disability
premium cannot accompany the pensioner premium. The model omits housing
costs and the special cases in regulations 68 to 70
([ESA Regulations 2008 regulation 67](https://www.legislation.gov.uk/uksi/2008/794/regulation/67)
and [Schedule 4](https://www.legislation.gov.uk/uksi/2008/794/schedule/4)).
It has no input for transitional additions preserved by
[SI 2010/1907 Schedule 2 paragraph 4A](https://www.legislation.gov.uk/uksi/2010/1907/schedule/2).
The cap uses each member's own State Pension age, so reaching Pension Credit
age earlier did not by itself bring a man within the cap.

Only the younger member can claim ESA. A blind partner without a qualifying
benefit can be treated as absent for the severe disability premium under
[Schedule 4 paragraph 6(3)](https://www.legislation.gov.uk/uksi/2008/794/schedule/4/paragraph/6).
The same exception cannot make the blind claimant absent.
If either member qualifies only because a hospital stay suspended a disability
benefit, the couple can get one severe disability rate under
[Schedule 4 paragraphs 6(5) and 11(2)](https://www.legislation.gov.uk/uksi/2008/794/schedule/4).

For ESA, a commercial lodger paying the claimant or partner does not block
the premium. The same applies to a resident landlord the couple pays and
to members of either the lodger's or the landlord's household, and to a
qualifying young person in another family. A close relative of the
claimant or partner still counts
([regulation 71(2)(b) and (3)](https://www.legislation.gov.uk/uksi/2008/794/regulation/71)).
The relationship input is to the household head only, so the model counts
a close relative of the head but leaves out a lodger related only to the
other member of the couple. The model uses the benefit unit for each such
household. It assumes a
commercial agreement between unrelated people when a lodging payment
is recorded without more information. The relationship and agreement
inputs can override those assumptions.

`esa_income_mixed_age_limit` counts the couple's pensions, benefits, spousal
maintenance, rent from letting part of their home, other income and ESA
tariff income. It treats positive miscellaneous receipts as countable once,
including annuities, because the inputs do not identify all exempt receipts.
It calculates tax using the contributory ESA and JSA awards it counts and
excludes tax caused by benefits in kind. It deducts tax on counted income
before applying the zero floor
([regulations 104 and 105](https://www.legislation.gov.uk/uksi/2008/794/regulation/104)
and [Schedule 8](https://www.legislation.gov.uk/uksi/2008/794/schedule/8)).

ESA disregards the claimant's permitted earnings and up to £20 a week of
the partner's net earnings, limited by the unused permitted-work allowance
where [Schedule 7 paragraph 6](https://www.legislation.gov.uk/uksi/2008/794/schedule/7)
applies. Where the schemes have the same limit and count the same income,
both awards reach zero at that limit. Pension Credit can count more of
the claimant's earnings, leaving an ESA shortfall when Pension Credit ends.

The Secretary of State appointed 1 July 2026 for the abolition of income-related
ESA to reach every remaining award in Great Britain, and the Department for
Communities appointed 1 October 2026 in Northern Ireland (SI 2025/1148 art. 3A;
SR 2025/176 art. 3A).
An award already due to end at the end of a two-week run-on ends on that
schedule instead: with a migration notice deadline of 22 June 2026 and no claim,
SI 2014/1230 reg 46(1)(a) ends the award on 5 July. The model has no deadline or
claim dates, so it pays each claim for `esa_income_payable_share` of the year, to
the general date: one share for the couple's claim and one for each outside
claim. In 2026–27 that is 86/365 in Great Britain and 178/365 in Northern
Ireland, so for a couple that does not claim Universal Credit the £3,876 above
becomes £913.25 in Great Britain. When the abolition reaches the couple's award,
the family claims Universal Credit if `would_claim_uc_at_legacy_closure`, and
the claim ends the couple's award; outside claims carry on. From 2027–28
`esa_income_report_closed` closes every report and `legacy_benefits_closed`
moves the family, except for a claim saved for an appointee
(`esa_income_appointee_saving`), which a Universal Credit claim still ends.
Contributory ESA carries on as new style ESA.

All formula readers use the same original claim groups. A scope mask selects
reports; it does not change claimant or partner roles. Claimant-or-partner awards
exclude outside claims, including in Income Support and an alternate benefit-cap
couple. Formula provenance compares the complete and scoped screened amounts
using the existing stored precision and half-penny convention. Raw-total and
arbitrary entered or reformed value fallbacks, explicit scoped inputs and
neutralisation stay unchanged. Equal input and formula values remain
indistinguishable by design.

The 16–19 Bursary Fund own-right ESA signal now reads payable-person IR-ESA status
or the person's contributory ESA value. Contributory ESA itself and the unchanged
UC limb retain reported-benefit proxies; an explicit signal input remains
authoritative. This helper does not certify full ESA entitlement or an
institution's bursary decision. Under DfE's 2026–27 guide, section 3.1, students
aged 19 or over cannot enter the defined vulnerable groups, including continuers
and students with an EHC plan. An older student's continuing ESA can test the
helper only, rather than establish a vulnerable-group grant.

The existing annual closure, 52-week and shared-capital approximations remain.
No population estimate or absence of outside survey reports is claimed.

The relevant rules are the ESA Regulations 2008, regulations 110 and 118; JSA
Regulations 1996, regulations 107 and 116; Welfare Reform Act 2007, Schedule 1,
paragraph 6; Jobseekers Act 1995, sections 1 and 3; and the DfE 16–19 Bursary Fund
guide for 2026–27, sections 3.1, 4.3 and 4.4. The existing variable references
link to those provisions.
