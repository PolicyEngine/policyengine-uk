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
Annual 2003 precedes SDLT's 1 December commencement and returns zero for
this residential SDLT component. This does not calculate predecessor stamp
duty or establish complete historical UK tax coverage.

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
transitional elections, or distinct corporate, non-resident and short-lease
rules. The Wales liability switch is unchanged.
The program registry's verified-year range is unchanged.

## Lease rent

A lease pays tax on its rent once, in the year it is granted. The bands apply
to the net present value of the rent payable over the term, with each year's
rent discounted at 3.5% a year (`gov.lease_rent_discount_rate`). This holds for
SDLT, LBTT and Land Transaction Tax (LTT). Scotland exempts residential leases
from LBTT, and Wales charges no LTT on their rent.

To charge a lease, enter its term in years for the year of the grant, in
`new_residential_lease_term` or `new_non_residential_lease_term`, with the
rent in `rent` or `non_residential_rent`. The model takes that rent as a whole
year's rent, and as the rent for every year of the term.

If this year's rent covers less than a year, or later years have a different
rent, enter the value itself instead, in
`new_residential_lease_rent_net_present_value_reported` or
`new_non_residential_lease_rent_net_present_value_reported`. To work it out, add
up the rent for each year of the term, divided by 1.035 once for the first year,
twice for the second, and so on. For example, a shop let for six months in
England for £200,000 in all has a value of £200,000 / 1.035 = £193,236.72, and
SDLT is 1% of the part above £150,000, which is £432.37. Entering the £200,000
as `non_residential_rent` with a term of 0.5 would count half of it, because the
model would read it as the rent for a whole year. One household's reported value
doesn't affect any other household.

The bands are those the model reads for that year, as for a purchase. A
household with neither a term nor a value entered pays nothing on its rent. No
survey household has either, because the survey data have no lease terms.

The model doesn't work out LBTT's three-yearly returns, the extra tax when a
tenancy runs on past its term, or the rules for linked leases. In Scotland and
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
[Land and Buildings Transaction Tax (Scotland) Act 2013 schedule 19](https://www.legislation.gov.uk/asp/2013/11/schedule/19)
and [Land Transaction Tax and Anti-avoidance of Devolved Taxes (Wales) Act 2017 Schedule 6](https://www.legislation.gov.uk/anaw/2017/1/schedule/6).
