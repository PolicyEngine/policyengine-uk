# VAT on identified spending

The model estimates VAT from shares of total spending. It scales those
estimates to receipts. A household can replace part of the estimate with
known spending. Charging that VAT directly is a modelling convention. The
grossing factor compensates for under-recorded spending and the household
share of receipts. Applying it to a known liability would scale the tax on
the bill too. Historical receipts have not been reconciled for this change.

## Meals, accommodation and admissions

Enter amounts **before VAT** for one UK tax year (6 April to 5 April).
Keep the same net amounts in their parent spending categories. The model
caps each entry at its parent and the combined amount at total consumption.
It removes that fraction of estimated VAT before grossing. These entries
have no effect outside the tax years containing temporary relief.

* `qualifying_hospitality_spending` is part of
  `restaurants_and_hotels_consumption`. For 2020–21 and 2021–22 count
  taxable food and drink consumed on the premises, hot takeaways and
  qualifying holiday accommodation. Exclude alcohol. For 2026–27 count
  only taxable meals sold exclusively as children's meals and eaten in.
* `qualifying_admissions_spending` is part of `recreation_consumption`.
  In the earlier years use taxable Group 16 admissions. For 2026–27 use
  Group 18. Shows, exhibitions, theatres, concerts and cinemas require
  tickets sold only for children or families including a child. The other
  listed attractions, including zoos and museums, have no such ticket
  restriction. Exclude exempt admissions, sport, physical education and
  recreation. Leave unclassified spending in the parent alone.

By default the model spreads the annual amounts evenly by day. The reduced
rate applies from 15 July 2020 through 30 September 2021 and from 25 June
through 1 September 2026. The intermediate rate of 12.5% applies from
1 October 2021 through 31 March 2022. Other days use the standard rate.

When timing is known, enter the combined net portions of both annual
amounts as `reduced_hospitality_spending` and
`intermediate_hospitality_spending`. Zero means none. Omitting a portion
spreads the remaining amount across the unreported periods and standard
days. Each portion is capped at the annual total. Overlapping totals are
rejected. For example, of £1,200 in 2021–22, £800 at 5% and £300 at 12.5%
leave £100 at 20%, giving £97.50 VAT.

For summer 2026 check admission dates before reporting the reduced amount.
All dates must fall in the window unless the ticket allows multiple dates,
starts inside it and costs no more than admission on that first date.
For a bundle check each attraction separately. The model relies on the
household to apply these conditions.

## Off-grid heating

Set `confirmed_off_grid_heating_bills` only for wholly qualifying domestic
heating oil, bottled gas or solid fuel. Enter `liquid_fuel_consumption` and
`solid_fuel_consumption` **including VAT**. Exclude road fuel and mixed
use. A positive housing total caps the combined bills. A zero or missing
total permits a standalone bill. The model divides the bills by the input
price factor (normally 1.05) and applies the reduced rate. Like mains bills,
this adds direct VAT without changing consumption or the general estimate
on housing. Electricity and gas keep their own rates. Confirmation and all
hospitality entries apply only to the year supplied.

Sources include [Schedule 7A](https://www.legislation.gov.uk/ukpga/1994/23/schedule/7A),
[SI 2020/728](https://www.legislation.gov.uk/uksi/2020/728/made),
[SI 2020/1413](https://www.legislation.gov.uk/uksi/2020/1413/made),
[Finance Act 2021 s.92](https://www.legislation.gov.uk/ukpga/2021/26/section/92)
and [s.93](https://www.legislation.gov.uk/ukpga/2021/26/section/93), and
[SI 2026/576](https://www.legislation.gov.uk/uksi/2026/576/made).
