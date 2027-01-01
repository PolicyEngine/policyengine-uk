# Historical residential Stamp Duty Land Tax

Ordinary, non-relieved residential purchases use a percentage of the whole
purchase price from 1 December 2003 through 3 December 2014. The rate for
the price band applies to the whole consideration. Each upper limit stays in
the lower band: a £250,000 purchase in 2014 owes £2,500, while a £300,000
purchase owes £9,000. From 4 December 2014 the model charges marginal slices;
the same £300,000 purchase then owes £5,000.

The dated ordinary schedule includes the £175,000 nil-rate threshold from
3 September 2008 through 31 December 2009, the 5% band above £1 million
from 6 April 2011, and the 7% band above £2 million from 22 March 2012.
Main and additional purchases use the same ordinary rates before the
additional-dwelling higher rates begin on 1 April 2016. The charges on an
assumed purchase of the main residence, `main_residence_sdlt_if_first_purchase`
and `main_residence_sdlt_if_other_purchase`, follow the same dated rules.

The model accepts annual purchase amounts, not individual transaction dates.
Annual labels before 2015 read the parameters on 1 January. From 2015 onward
the existing fiscal-year conversion samples 30 April. Thus annual 2014 uses
the slab regime; raw dated parameter tests separately cover 3 and 4 December.
The 1 January 2003 snapshot precedes SDLT's start on 1 December 2003.
Total SDLT is therefore zero in all four UK nations for annual 2003 and
earlier years. The model does not calculate predecessor stamp duty or
provide complete historical UK tax coverage.

For ordinary Scottish transactions, SDLT applies from 1 December 2003 through
31 March 2015. Land and Buildings Transaction Tax (LBTT) applies from
1 April 2015 instead. Before LBTT starts, its total returns zero without
reading its inactive purchase or rent schedules. Annual 2014 therefore uses
Scottish SDLT, while annual 2015 samples 30 April and uses LBTT. Raw dated
liability tests separately cover 31 March and 1 April; they do not give an
annual purchase amount an individual effective transaction date.

Some Scottish transactions under contracts entered into on or before
1 May 2012 remain subject to SDLT after the ordinary switch. The model has
no contract-date selector and does not model those exceptions or the related
LBTT transitional charge and credit provisions. It uses the household's
country, derived from its region, as a proxy for the land's location. The
legal jurisdiction follows the land, not the purchaser's residence; the
model has no separate purchased-property-location input.

The model's first-time-buyer relief covers Schedule 6ZA from 22 November
2017 (`first.relief_applies`). A reform that raises only the relief's price limit
gives no relief before then, so annual 2015 to 2017 pay the ordinary charge.
The separate relief for qualifying purchases from 25 March 2010 through
24 March 2012 remains unmodelled. The ordinary historical rates do not cover
that relief, disadvantaged-area relief, linked transactions, contractual
transitional elections, or distinct corporate and short-lease rules.
From 1 April 2021 a residential purchase of £40,000 or more by someone who is
not resident in the UK bears 2 percentage points more on every rate (section
75ZA). Set `residential_property_purchased_by_non_uk_resident` for it. The
model leaves out the same surcharge on rent, and the exception for contracts
made before 11 March 2020. The Wales liability switch is unchanged.
The program registry's verified-year range is unchanged.

## Lease rent

A new lease is assessed in the year it is granted. The bands apply
to the net present value of the rent payable over the term, with each year's
rent discounted at 3.5% a year (`gov.lease_rent_discount_rate`). This holds for
SDLT, LBTT and Land Transaction Tax (LTT). Scotland exempts residential leases
from LBTT, and Wales charges no LTT on their rent.

To charge a lease, enter its term in years for the year of the grant, in
`new_residential_lease_term` or `new_non_residential_lease_term`, with the
rent in `rent` or `non_residential_rent`. The model takes that rent as a whole
year's rent, and as the rent for every year of the term. For a home it uses
`rent_after_contributed_change`, so a reform that raises rents applies once
before discounting. It leaves a reported value unchanged.

If this year's rent covers less than a year, or the rent changes during the
term, enter the value itself instead, in
`new_residential_lease_rent_net_present_value_reported` or
`new_non_residential_lease_rent_net_present_value_reported`. To work it out, add
up the rent the law counts for each year of the term, divided by 1.035 once for
the first year, twice for the second, and so on. One household's reported value
doesn't affect any other household. A reform to the discount rate doesn't change
a reported value.

The rent the law counts isn't always the rent the lease sets:

- **SDLT and LTT** count the rent due for each of the first five years. For every
  later year they count the highest rent due for any 12 months in a row in those
  five years, whatever the lease says (Finance Act 2003 Schedule 17A paragraph
  7(3); LTT Schedule 6 paragraph 10(3)).
- **LBTT** has no such rule. It counts the rent due for every year of the term
  (LBTT schedule 19 paragraph 13).
- Rent belongs to the period it pays for, not to the day it is paid. Rent for the
  sixth year that is paid in advance, in the fifth, counts in the sixth.
- All three disregard an adjustment, up or down, that only follows the retail
  prices index. LBTT (Scotland from 2015) and LTT (Wales from 2018) also disregard
  one that only follows the consumer prices index or a similar index. SDLT counts
  that one, in Wales before 2018 too: a shop let there in 2017 for two years at
  £80,000, rising to £84,000 only with the consumer prices index, has a value of
  £155,709.58 and pays £57.10.
- All three count a reasonable estimate of a rent that isn't known yet, for the
  years whose own rent counts.

For example, a shop is let in 2026 for 10 years, at £40,000 a year for five years
and £80,000 a year after that. SDLT and LTT count £40,000 in every year. LBTT
counts £80,000 in the last five.

| The shop is in | Value | Tax |
|---|---:|---:|
| England or Northern Ireland | £332,664.21 | £1,826.64 |
| Wales | £332,664.21 | £1,076.64 |
| Scotland | £484,726.33 | £3,347.26 |

In England, Northern Ireland and Wales, a `non_residential_rent` of £40,000 with
a term of 10 gives the same tax, because this rent is level for the first five
years. In Scotland the value must be entered.

A lease for less than a year also needs its value entered. A shop let for six
months in England for £200,000 in all has a value of £200,000 / 1.035 =
£193,236.72, and SDLT is 1% of the part above £150,000, which is £432.37.
Entering the £200,000 as `non_residential_rent` with a term of 0.5 would count
half of it, because the model would read it as the rent for a whole year.

Other rules can change the rent that counts, and a value entered should follow
them too. One is the reduction where a new lease replaces an old one of the same
premises before the old one was due to end.

### When a lease runs on

For a fixed term that runs on, extend the term by one year at a time. For an
indefinite lease start at one year. If the tenant leaves during the added year,
extend the term only to that day. If a new lease of the same premises is granted
during it, enter nothing for the old lease. Leave out private assured tenancies
from 1 May 2026: HMRC collects no tax on their rent. To calculate just the extra tax, use a
separate calculation for the **original grant year**. Enter the full extended
term and level annual rent, or the full revised reported value. Enter the
previous net present value, including the part in the nil band, in
`new_residential_lease_rent_net_present_value_already_charged` or
`new_non_residential_lease_rent_net_present_value_already_charged`.
The model applies the same bands to both values and subtracts the earlier tax,
with a minimum of zero. It does not schedule payments or remember earlier returns.
It leaves out the surcharge that a non-resident tenant pays on the added years.
Tax is repaid if a review finds less due, but the model shows zero.

For a Leeds shop let from June 2015 at £60,000 a year, use 2015, a term of
11 and a previous value of £498,996.32 for the first extension after ten years.
The extra tax is 1% of £60,000 divided by 1.035 eleven times, or £410.97.
During an unchanged 25-year term enter nothing again. Without a term or
reported value there is no charge.

### Which bands apply

For SDLT on rent from 2015–16, enter the effective date of the original
grant in `sdlt_lease_grant_date` as an eight-digit number. For example, use
`20211101` in 2021 for a grant on 1 November 2021. The date must fall in
the selected tax year (6 April to 5 April). It selects the bands for both
residential and business rent, including the value already charged on a
continuation. Calculate grants on different dates separately. Leave the date
out if the buyer elected the old rates of March 2016
([Finance Act 2016 section 127](https://www.legislation.gov.uk/ukpga/2016/24/section/127))
or for one of several linked leases. Where the rent is exempt or relieved,
enter no lease: a shared ownership home with first-time buyer relief, a market
value election, a grant under a divorce order.

With a date, a reform of the rent bands counts only if its key is a whole year
or a range of dates. A reform keyed by single days, such as
`{"2023-01-01": 0, "2024-01-01": 0}`, leaves the tax on a dated lease as it is.

With zero or no date, annual calculations use 30 April from 2015 onwards.
Purchases, LBTT and LTT still use annual bands, and so does the premium of a
lease: for a business lease of 17 March to 5 April 2016 the total can be up to
about £5,500 too high. Before 2015 the date input
has no effect and annual calculations use 1 January. The £175,000
residential rent threshold from 3 September 2008 through 31 December 2009
therefore applies to annual 2009 only. By statute it starts on 22 April 2009
([Finance Act 2009 section 10](https://www.legislation.gov.uk/ukpga/2009/10/section/10/enacted)).
Before, SI 2008/2339 exempted most home leases up to that value, but not those
under 21 years. The table compares annual bands with the bands at grant.
The date input covers the London cases from 2020 onwards in this table.

| Grant | Rent value | Annual model | At grant |
|---|---:|---:|---:|
| London home after 17 March 2005 | £120,000 | £600 | £0 |
| London home after 23 March 2006 | £125,000 | £50 | £0 |
| London home from 8 July 2020 | £500,000 | £3,750 | £0 |
| Welsh shop from 22 December 2020 | £225,000 | £750 | £0 |
| London home in November 2021, £600,000 for one year | £579,710.14 | £797.10 | £4,547.10 |
| London home from 23 September 2022 | £250,000 | £1,250 | £0 |

The model doesn't work out LBTT's three-yearly returns or the rules for
linked leases. In Scotland and
Wales a premium paid with a business lease can lose its nil band because of the
rent; the model doesn't apply that rule either.

Sources: [HMRC's historical SDLT tables](https://www.gov.uk/government/publications/rates-and-allowances-stamp-duty-land-tax),
[Finance Act 2003 s. 55 as at 3 December 2014](https://www.legislation.gov.uk/ukpga/2003/14/section/55/2014-12-03),
[Finance Act 2003 Schedule 19](https://www.legislation.gov.uk/ukpga/2003/14/schedule/19/enacted),
[Stamp Duty Land Tax Act 2015 s. 2](https://www.legislation.gov.uk/ukpga/2015/1/section/2/enacted),
[Finance Act 2010 s. 6](https://www.legislation.gov.uk/ukpga/2010/13/section/6/enacted),
[Finance Act 2003 s. 48 as enacted](https://www.legislation.gov.uk/ukpga/2003/14/section/48/enacted),
[Scotland Act 2012 s. 28](https://www.legislation.gov.uk/ukpga/2012/11/section/28),
[Scotland Act 2012 s. 29](https://www.legislation.gov.uk/ukpga/2012/11/section/29),
[SI 2015/637 art. 2](https://www.legislation.gov.uk/uksi/2015/637/article/2/made),
[SSI 2015/108 art. 2](https://www.legislation.gov.uk/ssi/2015/108/article/2/made),
[SSI 2014/377 arts. 3–4](https://www.legislation.gov.uk/ssi/2014/377/made),
[Finance Act 2003 Schedule 5](https://www.legislation.gov.uk/ukpga/2003/14/schedule/5),
[Finance Act 2003 Schedule 17A](https://www.legislation.gov.uk/ukpga/2003/14/schedule/17A),
[Land and Buildings Transaction Tax (Scotland) Act 2013 schedule 19](https://www.legislation.gov.uk/asp/2013/11/schedule/19)
and [Land Transaction Tax and Anti-avoidance of Devolved Taxes (Wales) Act 2017 Schedule 6](https://www.legislation.gov.uk/anaw/2017/1/schedule/6).
