# Severe disability premium joint occupier input

`severe_disability_premium_joint_occupier_exclusion_applies` is a yearly
benefit-unit boolean input with a default of `false`. It supplies a statutory
assertion for the shared legacy severe disability premium non-dependant test.
Existing datasets and household inputs retain their previous treatment unless
they explicitly supply this new fact.

For a benefit unit to supply `true`, every other modelled rent-liable claimant
or partner must meet the applicable joint-occupier or separate-landlord-liability
exclusion relative to that benefit unit and year, for every applicable programme
using the shared test. The assertion covers every person selected by
`is_liable_for_household_rent`, including both partners where the model treats
both as liable. Each benefit unit supplies its own assertion for the relevant
year; another family's assertion is never inherited.

The legal conditions differ. Housing Benefit regulations 3(2)(d) and 3(3)
include the regulation 9(1) treated-as-not-liable exception. Income Support
regulations 3(2B) and 3(2C) include the close-relative and liability-acquisition/
first-occupation history conditions. Regulation 3(4) addresses separately
landlord-liable occupiers. The input requires the caller to establish the
applicable conditions; the model does not derive them from rent, age, family
roles or `liable_for_share_of_household_rent`.

Leave the input `false` when facts are unknown, any selected person fails the
conditions, or only a subset is known to qualify. A single boolean cannot
represent a mixed eligible and ineligible subset. `false` means the full
assertion is unestablished, rather than establishing that anyone is a
non-dependant.

The assertion affects the gate only when the target benefit unit itself has a
claimant or partner selected by `is_liable_for_household_rent`. The gate removes
other countable liable claimants and partners consistently from the household
count and the own-family subtraction. An adult non-family member of the same
benefit unit and a non-paying third adult remain countable unless an existing
independent exemption applies. Qualifying-benefit, blindness, age, own-family
and carer conditions retain their existing definitions.

This bounded interface addresses [issue #2181](https://github.com/PolicyEngine/policyengine-uk/issues/2181).
Primitive relationship, personal liability and history facts, automatic
inference and mixed-subset treatment remain unmodelled. Co-ownership and
engaged charity-carer facts are not inferred. The shared test counts commercial
lodgers and resident landlords; Income Support and Housing Benefit leave them
out, as the next section describes.
The independent Scottish working-age CTR, CTR head-applies-alone, Pension Credit,
bedroom and non-dependant deduction predicates remain unchanged. The
references below do not certify every downstream CTR or DfE regime or Northern
Ireland legal coverage. No full issue closure, national accuracy, rate or
verified-year coverage claim follows from this input.

## Commercial lodgers and resident landlords

`income_support_severe_disability_premium` and
`housing_benefit_severe_disability_premium_before_hospital_rules` start from the
shared `severe_disability_premium` and leave out a commercial lodger or a
resident landlord who isn't a close relative.

Who owes rent to the household head is settled person by person:

- A value entered for `pays_rent_to_householder` stands for that person. An
  entry of `false` therefore keeps a paying single lodger as a resident who
  counts.
- For everybody else the model works it out from their own payments, also when a
  situation enters the input for someone in the same home or in another one.
- A claimant or partner then shares the other's liability (Housing Benefit
  Regulations 2006, regulation 8(1)(b)), whether it was entered or worked out,
  and even if `false` was entered for them.

For Housing Benefit, set `housing_benefit_regulation_9_exclusion` on the
payer if regulation 9(1) treats them as not liable. For example, they may
pay a former partner for the home they occupied together before separation.
The input defaults to false. When set, it keeps both the payer and their
partner in the resident test. It does not affect the Local Housing Allowance
test in `housing_benefit_severe_disability_premium_applies`, which can still
return true for the same home. The model still checks close relatives,
non-commercial agreements and responsibility for the landlord's child.

For Income Support in Great Britain, when the claimant or partner owes the
head rent, another payer separately liable to the same landlord does not
count (regulation 3(4)). This applies even if either agreement is
non-commercial or either payer is a close relative. The claimant still
needs qualifying terms to leave out the landlord and their household.

What an entered amount does:

- `severe_disability_premium` and `pension_age_severe_disability_premium` are
  amounts before the lodger is left out. Leaving the lodger out can raise them
  and never lowers them. If both are entered, pension-age Housing Benefit
  applies the resident test to the pension-age amount independently.
- `housing_benefit_severe_disability_premium_before_hospital_rules` and
  `income_support_severe_disability_premium` stand, whoever lives in the home.
- The hospital rules for a couple put the statutory amount in place of an
  entry for `housing_benefit_severe_disability_premium_before_hospital_rules`
  where they change what is due, and in place of an entered shared or
  pension-age premium where they would do so if the lodger counted.
  Example for 2025-26: a couple, one of them on PIP and the other in hospital
  with PIP stopped, enter £5,000 for `severe_disability_premium`. Alone they get
  one rate, 52 × £82.90 = £4,310.80. With a commercial lodger they keep £5,000,
  because the hospital rules matter only once the lodger is left out.
- An entered total, `working_age_benefits_premiums` or
  `pension_age_benefits_premiums`, stands. Leaving a lodger out adds nothing
  to that total and cannot by itself trigger the £20 earnings disregard.
  A positive ordinary disability premium still qualifies independently.

A reform that neutralises the shared premium, the pension-age premium or one of
those totals also takes the amount away from a home with a lodger. One that
neutralises `income_support_severe_disability_premium` or
`housing_benefit_severe_disability_premium_before_hospital_rules` does so for
that benefit only. In Housing Benefit the hospital rules for a couple can still
give the statutory amount.

Limits:

- At working age Housing Benefit leaves lodgers and landlords out only where the
  household's country is known. With `UNKNOWN` it keeps the shared premium.
- Income Support does not yet treat a partner whose PIP stopped in hospital
  as receiving it for the couple condition in Schedule 2 paragraph 13(3A).
- Northern Ireland Income Support keeps the shared premium because the
  current text of regulation 3 could not be verified.
- Both benefits use the benefit unit to identify the landlord’s household.
  A landlord’s adult son in a separate benefit unit can therefore block a
  lodger’s premium even when he belongs to the landlord’s household.

## References

- [Housing Benefit Regulations 2006, regulation 3](https://www.legislation.gov.uk/uksi/2006/213/regulation/3).
- [Housing Benefit (Persons who have attained the qualifying age for state pension credit) Regulations 2006, regulation 3](https://www.legislation.gov.uk/uksi/2006/214/regulation/3).
- [Income Support (General) Regulations 1987, regulation 3](https://www.legislation.gov.uk/uksi/1987/1967/regulation/3).
- [Housing Benefit Regulations 2006, regulation 8](https://www.legislation.gov.uk/uksi/2006/213/regulation/8).
