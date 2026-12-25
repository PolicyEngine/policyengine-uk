# Blind Person's Allowance and Married Couple's Allowance

The model gives each allowance to people who are entered as claiming it. Both
claims are off unless entered.

| Input | For | Meaning |
| --- | --- | --- |
| `claims_blind_persons_allowance` | Person | The person claims Blind Person's Allowance. The model also needs `is_blind`. |
| `claims_married_couples_allowance` | Benefit unit | The couple claims Married Couple's Allowance. |
| `married_couples_allowance_goes_to_husband` | Benefit unit | True (the default) for a marriage before 5 December 2005 under the older rules. |
| `blind_persons_allowance`, `married_couples_allowance` | Person | The amount, where the model does not work it out. |

## Blind Person's Allowance

It comes off income before tax ([s. 38][s38]). In 2026–27 it is £3,250.
`is_blind` records only a consultant's certificate. In England and Wales the
person must also be registered with the council as severely sight impaired for
some of the year, or register the next year on a certificate dated this year. In
Scotland and Northern Ireland they must be unable to do any work for which
eyesight is essential. Enter a claim only for someone who meets this.

## Married Couple's Allowance

One spouse or civil partner must have been born before 6 April 1935. In 2026–27
the allowance is £11,700. It falls by half of the adjusted net income above
£39,200, but not below £4,530. Tax falls by 10% of what is left, or by the tax
that remains after earlier tax reductions if that is less. A couple can transfer
relief that one spouse has no tax to use against. The model does not work that
out: see [below](#not-worked-out).

For a household entered by hand, the model takes a whole age as half a year past
a birthday on 6 October. So from ages alone, one of the couple must be 92 or older
in 2026–27 (91 in 2025–26, and so on). Someone a year younger may also have been
born before 6 April 1935: enter their `date_of_birth`.

- For a marriage before 5 December 2005, the husband gets it ([s. 45][s45]).
- For a later marriage, a civil partnership, or a couple that has chosen the
  newer rules, the one with the higher net income gets it ([s. 46][s46]). Set
  `married_couples_allowance_goes_to_husband` to false.
- A civil partnership that a marriage from before that date was converted into
  keeps the older rules, unless the couple has elected for the newer rules
  ([s. 45(2A)][s45]). Leave the input true, or set it to false for a couple that
  has made that election.
- Under the newer rules, a couple with the same net income gets nothing until
  both sign an election that names one of them. Enter the amount for that person.

Net income is income after the reliefs in [s. 24][s24]. The model takes off
employee pension contributions under a net pay arrangement, trading losses,
`charitable_investment_gifts` and `other_deductions`. Adjusted net income
([s. 58][s58]) is also after gross Gift Aid and pension contributions with relief
at source. An entered `net_income` is before pension relief and the last two
reliefs, as in the rest of the model. An entered `adjusted_net_income` is used as
it is.

The model takes `covenanted_payments` off taxable income, but they do not count
here. Payments to a charity under a deed of covenant get relief only as
[Gift Aid][gift-aid]: enter them in `gift_aid`.

The comparison is to the penny, from the amounts entered. The model cannot store
every penny of an amount of £131,072 or more: it can be a penny out there, and
further out the larger the amount is. If that leaves it unclear which income is
higher, the two count as equal.

If one spouse is 20 or more years younger than the other, set
`is_claimant_or_partner` to true for both. Otherwise the model takes the younger
for a son or daughter.

A couple that claims Married Couple's Allowance cannot also use Marriage
Allowance, even if the claim gives nothing ([s. 55B(2)(d)][s55B]). The model
makes no Marriage Allowance election for such a couple, and gives an error if one
is entered beside the claim, in `makes_marriage_allowance_election`,
`marriage_allowance_relinquished`, `marriage_allowance` or
`marriage_allowance_tax_reduction`. It does not check an amount typed into
`married_couples_allowance`: beside an entered election, both count.

## Claims and years

A claim counts only for the tax year it is entered for. The same goes for
`married_couples_allowance_goes_to_husband`. Enter them again for each later
year. The model refuses an entry for several years at once, and one that starts in
another month than January. In a dataset that the model projects to later years,
each projected year has the claims of the first. Years after the projection have
none.

An amount other than nil in `blind_persons_allowance` or
`married_couples_allowance` is used instead of the claim. An entered nil is not,
so to have no allowance leave the claim out. Unlike a claim, an amount carries
forward to later years, until anyone in the simulation enters an amount for a
later year.

## Example

A couple aged 92 and 73 is under the newer rules in 2026–27. He has a pension of
£44,000 and gives shares worth £6,000 to charity. She has a pension of £40,000.

- His net income is £44,000 − £6,000 = £38,000, so she gets the allowance.
- It is £11,700 − (£40,000 − £39,200) ÷ 2 = £11,300.
- Her tax is (£40,000 − £12,570) × 20% − £1,130 = £4,356.
- His is (£44,000 − £6,000 − £12,570) × 20% = £5,086.

Both figures are before the charge that takes back winter fuel payments from
people with income above £35,000.

## Not worked out

The model does not work out transfers of either allowance between spouses,
including relief that one has no tax to use against, or the smaller Married
Couple's Allowance in the year of a marriage. Enter the amounts by hand. It does
not check residence.

From 2027–28 the amounts are projected with the model's forecast of September
CPI, rounded up each year as [s. 57][s57] says.

[gift-aid]: https://www.gov.uk/government/publications/charities-detailed-guidance-notes/chapter-3-gift-aid
[s24]: https://www.legislation.gov.uk/ukpga/2007/3/section/24
[s38]: https://www.legislation.gov.uk/ukpga/2007/3/section/38
[s45]: https://www.legislation.gov.uk/ukpga/2007/3/section/45
[s46]: https://www.legislation.gov.uk/ukpga/2007/3/section/46
[s55B]: https://www.legislation.gov.uk/ukpga/2007/3/section/55B
[s57]: https://www.legislation.gov.uk/ukpga/2007/3/section/57
[s58]: https://www.legislation.gov.uk/ukpga/2007/3/section/58
