# The fee table

Many small charges the law puts on firms follow one of a few simple shapes: a
fixed fee per filing, a fee picked by size, a rate on a base, or a share of a
published total. Rather than a variable file per charge, each one is a row in
one table of parameters, `gov.fees`, and the model makes the variables from the
rows. This page explains the table, lists its rows, and shows how to add one.

## The totals

Every row belongs to exactly one of three totals:

| Total | What it holds |
|---|---|
| `firm_statutory_levies` | Levies the law requires the firm to pay to a body that is not HM Revenue and Customs, such as industry training levies |
| `firm_statutory_fees` | Fees the law sets for things the firm does, such as filing at Companies House and the data protection fee |
| `firm_penalties_and_awards` | Fixed penalties and statutory awards that follow a breach |

A total exists once a row names it. None of the three is a tax: they are kept
out of `firm_tax`, `firm_only_tax`, `firm_borne_tax`, `firm_tax_change_total`,
`firm_tax_incidence`, `gov_tax` and `firm_statutory_cost`. Profits the user
supplies are already net of them, so they have no corporation tax effect.

`firm_fee_body__<body>` adds up everything one body charges, across the
totals. It is a memo: no total adds it.

## How a row works

A row is a parameter node at `gov.fees.<body>.<fee>`, in the file
`policyengine_uk/parameters/gov/fees/<body>.yaml`. Its `metadata.fee` gives its
structure:

| Field | Meaning |
|---|---|
| `shape` | `flat`, `banded`, `rate`, `share`, or `variable` |
| `total` | The one total the row is in |
| `payee` | The body paid |
| `nations` | `UK`, `GB`, or a list of `ENGLAND`, `WALES`, `SCOTLAND` and `NORTHERN_IRELAND` |
| `units` | The firm's count or base: an existing variable's name, or `input` with a `label` and `unit` |
| `conditions` | Optional: variables the firm must match, such as `firm_legal_form: [COMPANY]` |
| `tiers` | Banded rows only: the measures that pick the tier and how they combine |
| `variable` | `variable` rows only: the variable that computes the charge |

The numbers are child parameters, so a reform changes them like any other
parameter, for example `gov.fees.companies_house.confirmation_statement.amount`.
The structure (shape, total, nations) is read when the model loads and cannot
be changed by a reform.

The shapes:

- **Flat**: `amount` times the units, such as a fee per filing.
- **Banded**: the firm's tier picks `amount.tier_N`, times the units. Each
  measure in `tiers.measures` has a scale under `tier.<measure>` that gives a
  tier number. `combine: lowest` takes the lowest tier any measure gives,
  which is the rule when the law joins the tests with "or"; `highest` needs
  every test to be met. With `upper_inclusive: true` a value equal to a
  threshold stays in the lower tier ("up to £632,000"); the first threshold
  is `-.inf`.
- **Rate**: `rate` times the base, with nothing due where the base is below
  `exempt_below`, if the row has one.
- **Share**: `total` times the firm's base divided by `sector_base`.
- **Variable**: a charge with logic the other shapes cannot hold, computed by
  its own variable. The row only puts that variable into its total.

Each row makes these variables:

- `firm_fee_units__<body>__<fee>`: the count or base, where `units` is an
  input. It is not computed: supply it. It is 0 by default, or 1 where the
  row's `default_where` conditions hold.
- `firm_fee__<body>__<fee>`: what the row charges.

Generated inputs are hidden and are not in the data contract.

### Dates

Every row has an `in_force` switch that is `false` until the date of the first
amount checked at source, and `true` from then. Years before it give 0, not a
backdated amount. After the last published value, the last amounts carry
forward, never 0. A fee that stands until it is amended stays in force. A
charge set by an order for named periods keeps the last order's rates and
thresholds in the years no order covers yet; these are carried forward, not a
forecast (see the training levies below). A row turns `in_force` back to
`false` only where the law ends the charge (an end date, a repeal, a closed
scheme or a published zero rate), and that value must cite it.

Like other firm rules, rows are read at 30 April of the model year. A change
from 1 May therefore first shows in the next model year: the Companies House
fees of 1 May 2024 apply from model year 2025, and those of 1 February 2026
from model year 2026.

## The rows

| Row | Payee | Shape | Units | Nations | In force from | Source |
|---|---|---|---|---|---|---|
| `companies_house.confirmation_statement` | Companies House | flat | input; 1 for a company by default | UK | 30 Jun 2016 | SI 2012/1907 Sch 1 para 8(f)(ii) |
| `companies_house.confirmation_statement_paper` | Companies House | flat | input | UK | 30 Jun 2016 | SI 2012/1907 Sch 1 para 8(f)(i) |
| `companies_house.incorporation` | Companies House | flat | input | UK | 30 Jun 2016 | SI 2012/1907 Sch 1 para 8(a)(i) |
| `companies_house.incorporation_paper` | Companies House | flat | input | UK | 1 Oct 2012 | SI 2012/1907 Sch 1 para 8(a)(iv) and (v) |
| `companies_house.charge_registration` | Companies House | flat | input | UK | 30 Jun 2016 | SI 2012/1907 Sch 1 para 8(h)(ii) |
| `companies_house.voluntary_strike_off` | Companies House | flat | input | UK | 1 Oct 2012 | SI 2012/1907 Sch 1 para 8(i) |
| `companies_house.change_of_name` | Companies House | flat | input | UK | 1 Oct 2012 | SI 2012/1907 Sch 1 para 8(g)(iv) |
| `companies_house.uk_establishment_registration` | Companies House | flat | input | UK | 1 Oct 2012 | SI 2012/1907 Sch 1 para 11(a) |
| `ico.data_protection_fee` | Information Commission | banded | input: 1 if the firm must pay | UK | 25 May 2018 | SI 2018/480 reg 3 |
| `cic_regulator.incorporation` | Regulator of Community Interest Companies | flat | input | UK | 1 Oct 2009 | SI 2005/1788 reg 36, Sch 5 |
| `cic_regulator.conversion` | Regulator of Community Interest Companies | flat | input | UK | 1 Oct 2009 | SI 2005/1788 reg 36, Sch 5 |
| `cic_regulator.annual_report` | Regulator of Community Interest Companies | flat | input | UK | 1 Oct 2009 | SI 2005/1788 reg 36, Sch 5 |
| `citb.levy` | Construction Industry Training Board | variable (`firm_citb_levy`) | `firm_citb_paye_payroll`, `firm_citb_cis_net_payments`, `firm_citb_in_scope` | GB | model year 2021 | SI 2021/421, SI 2022/492, SI 2025/525, SI 2026/349 |
| `ecitb.site_levy` | Engineering Construction Industry Training Board | rate | input: the site base | GB | model year 2022 | SI 2020/972, SI 2023/847, SI 2026/859 |
| `ecitb.off_site_levy` | Engineering Construction Industry Training Board | rate | input: the off-site base | GB | model year 2022 | SI 2020/972, SI 2023/847, SI 2026/859 |
| `citb_ni.levy` | Construction Industry Training Board Northern Ireland | rate | input: relevant earnings | Northern Ireland | model year 2021 | SR 2021/210 to SR 2026/137 |
| `scottish_courts.victim_surcharge_band` | Scottish Ministers (Victim Surcharge Fund) | banded | `firm_scottish_court_fined` (tier by `firm_scottish_court_fine`) | UK (fined by a Scottish court) | 25 Nov 2019 | SSI 2019/387 Schedule |
| `scottish_courts.victim_surcharge_rate` | Scottish Ministers (Victim Surcharge Fund) | rate | `firm_scottish_court_fine`, above £10,000 | UK (fined by a Scottish court) | 25 Nov 2019 | SSI 2019/387 Schedule; 1995 Act s.225(8) |
| `civil_litigation.fixed_recoverable_costs` | The receiving party in civil proceedings | variable (`firm_fixed_recoverable_costs_paid`) | amount supplied (proceedings in England and Wales) | UK | 1 Oct 2023 | SI 2023/572 rr 1(1), 2(1), Sch 3; PD 45 |
| `parking_wales.band_1_higher_full` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_1_higher_discounted` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_1_higher_after_charge_certificate` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_1_lower_full` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_1_lower_discounted` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_1_lower_after_charge_certificate` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_2_higher_full` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_2_higher_discounted` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_2_higher_after_charge_certificate` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_2_lower_full` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_2_lower_discounted` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_wales.band_2_lower_after_charge_certificate` | The council that issued the notice | flat | input: notices | UK (notices issued in Wales) | 2 Nov 2013 | WSI 2013/1969 Sch |
| `parking_scotland.dpe_higher_tier_full` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 1 Apr 2023 | Transport Scotland PCN maximum levels |
| `parking_scotland.dpe_higher_tier_discounted` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 1 Apr 2023 | Transport Scotland PCN maximum levels |
| `parking_scotland.dpe_higher_tier_after_charge_certificate` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 1 Apr 2023 | Transport Scotland PCN maximum levels |
| `parking_scotland.dpe_lower_tier_full` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 1 Apr 2023 | Transport Scotland PCN maximum levels |
| `parking_scotland.dpe_lower_tier_discounted` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 1 Apr 2023 | Transport Scotland PCN maximum levels |
| `parking_scotland.dpe_lower_tier_after_charge_certificate` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 1 Apr 2023 | Transport Scotland PCN maximum levels |
| `parking_scotland.pavement_full` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 11 Dec 2023 | SSI 2023/373 reg 2 |
| `parking_scotland.pavement_discounted` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 11 Dec 2023 | SSI 2023/373 reg 2 |
| `parking_scotland.pavement_after_charge_certificate` | The council that issued the notice | flat | input: notices | UK (notices issued in Scotland) | 11 Dec 2023 | SSI 2023/373 reg 2 |
| `parking_ni.pcn_full` | Department for Infrastructure or the district council that issued the notice | flat | input: notices | UK (notices issued in Northern Ireland) | 30 Oct 2006 | SR 2006/338 regs 2-3; SR 2012/203 |
| `parking_ni.pcn_discounted` | Department for Infrastructure or the district council that issued the notice | flat | input: notices | UK (notices issued in Northern Ireland) | 30 Oct 2006 | SR 2006/338 regs 2-3; SR 2012/203 |
| `parking_ni.pcn_after_charge_certificate` | Department for Infrastructure or the district council that issued the notice | flat | input: notices | UK (notices issued in Northern Ireland) | 30 Oct 2006 | SR 2006/338 regs 2-3; SR 2012/203 |
| `late_commercial_payment.interest` | The creditor | variable (`firm_late_payment_interest_paid`) | see the variable | UK | 2002-08-07 | Late payment of commercial debts |
| `late_commercial_payment.fixed_sum_under_1000` | The creditor | flat | input: late business debts under £1,000 on which the firm paid the fixed sum | UK | 2002-08-07 | Late Payment of Commercial Debts (Interest) Act 1998 s.5A |
| `late_commercial_payment.fixed_sum_1000_to_10000` | The creditor | flat | input: late business debts of £1,000 to £9,999.99 on which the firm paid the fixed sum | UK | 2002-08-07 | Late Payment of Commercial Debts (Interest) Act 1998 s.5A |
| `late_commercial_payment.fixed_sum_10000_and_over` | The creditor | flat | input: late business debts of £10,000 or more on which the firm paid the fixed sum | UK | 2002-08-07 | Late Payment of Commercial Debts (Interest) Act 1998 s.5A |
| `civil_courts.judgment_interest` | The judgment creditor | variable (`firm_judgment_interest_paid`) | see the variable | UK | 1993-04-01 | Civil courts (judgment interest) |
| `enforcement_agents.compliance` | The enforcement agent | flat | input: debts at the compliance stage, outside the High Court | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as amended from 1 May 2026 |
| `enforcement_agents.enforcement` | The enforcement agent | flat | input: debts that reached the enforcement stage, outside the High Court | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as amended from 1 May 2026 |
| `enforcement_agents.sale` | The enforcement agent | flat | input: debts that reached the sale or disposal stage, outside the High Court | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as amended from 1 May 2026 |
| `enforcement_agents.enforcement_percentage` | The enforcement agent | rate | input: outside the High Court, the part of each debt above the threshold at the enforcement stage, summed | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as at 30 April 2026 |
| `enforcement_agents.sale_percentage` | The enforcement agent | rate | input: outside the High Court, the part of each debt above the threshold at the sale stage, summed | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as at 30 April 2026 |
| `enforcement_agents.high_court_compliance` | The enforcement agent | flat | input: High Court debts at the compliance stage | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as amended from 1 May 2026 |
| `enforcement_agents.high_court_first_enforcement` | The enforcement agent | flat | input: High Court debts that reached the first enforcement stage | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as amended from 1 May 2026 |
| `enforcement_agents.high_court_second_enforcement` | The enforcement agent | flat | input: High Court debts that reached the second enforcement stage | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as amended from 1 May 2026 |
| `enforcement_agents.high_court_sale` | The enforcement agent | flat | input: High Court debts that reached the sale or disposal stage | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as amended from 1 May 2026 |
| `enforcement_agents.high_court_first_enforcement_percentage` | The enforcement agent | rate | input: High Court, the part of each debt above the threshold at the first enforcement stage, summed | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as at 30 April 2026 |
| `enforcement_agents.high_court_sale_percentage` | The enforcement agent | rate | input: High Court, the part of each debt above the threshold at the sale stage, summed | UK | 2014-04-06 | Taking Control of Goods (Fees) Regulations 2014 (SI 2014/1), Schedule, as at 30 April 2026 |
| `sheriff_officers.fee_units` | The sheriff officer or messenger-at-arms | flat | input: sheriff officer fee units charged to the firm, after any small claims reduction | UK | 2026-09-25 | Act of Sederunt (Fees of Messengers-at-Arms and Sheriff Officers) 2026 (SSI 2026/208) para 4(2) |
| `payment_systems_regulator.app_fraud_reimbursement` | The customer who lost the money | variable (`firm_app_fraud_reimbursement_paid`) | see the variable | UK | 2024-10-07 | Payment Systems Regulator (APP fraud reimbursement) |
| `ni_private_tenancies.deposit_not_protected` | The district council | rate | input: tenancy deposits in Northern Ireland the firm was given a fixed penalty for not protecting, in pounds | UK | 2011-06-30 | Private Tenancies (Northern Ireland) Order 2006 art 68A |
| `business_tenancies.compensation` | The tenant | rate | input: rateable value of holdings where the firm paid compensation, tenant in occupation under 14 years | UK | 1990-04-01 | Landlord and Tenant Act 1954 (Appropriate Multiplier) Order 1990 (SI 1990/363) |
| `business_tenancies.compensation_14_years` | The tenant | rate | input: rateable value of holdings where the firm paid compensation, tenant in occupation 14 years or more | UK | 1990-04-01 | Landlord and Tenant Act 1954 s.37 |
| `agricultural_holdings.basic` | The tenant | rate | input: yearly rent of holdings in England and Wales where the firm paid basic disturbance compensation | UK | 1986-06-18 | Agricultural Holdings Act 1986 s.60 |
| `agricultural_holdings.additional` | The tenant | rate | input: yearly rent of holdings in England and Wales where the firm paid additional disturbance compensation | UK | 1986-06-18 | Agricultural Holdings Act 1986 s.60 |
| `agricultural_holdings.basic_scotland` | The tenant | rate | input: yearly rent of holdings in Scotland where the firm paid disturbance compensation | UK | 1991-09-25 | Agricultural Holdings (Scotland) Act 1991 s.43 |
| `agricultural_holdings.additional_scotland` | The tenant | rate | input: yearly rent of holdings in Scotland where the firm paid the additional payment | UK | 1991-09-25 | Agricultural Holdings (Scotland) Act 1991 s.54 |
| `employment_tribunals.basic_award` | The employee | variable (`firm_unfair_dismissal_basic_award`) | see the variable | UK | 2006-10-01 | Employment tribunals (awards) |
| `employment_tribunals.written_statement` | The employee | variable (`firm_written_statement_award`) | see the variable | UK | 2004-10-01 | Employment tribunals (awards) |
| `employment_tribunals.code_uplift` | The employee | variable (`firm_code_uplift`) | see the variable | UK | 2009-04-06 | Employment tribunals (awards) |
| `employment_tribunals.award_interest` | The employee | variable (`firm_tribunal_award_interest`) | see the variable | UK | 2013-07-29 | Employment tribunals (awards) |
| `employment_tribunals.written_reasons` | The employee | rate | input: total week's pay, uncapped, of employees awarded the written reasons award | UK | 1996-08-22 | Employment Rights Act 1996 s.93 |
| `employment_tribunals.union_inducement` | The worker | flat | input: workers in Great Britain with an upheld union inducement complaint against the firm | UK | 2025-04-06 | The Employment Rights (Increase of Limits) Order 2026 (SI 2026/310) |
| `employment_tribunals.union_inducement_northern_ireland` | The worker | flat | input: workers in Northern Ireland with an upheld union inducement complaint against the firm | UK | 2025-04-06 | The Employment Rights (Increase of Limits) Order (Northern Ireland) 2026 (SR 2026/57) |
| `hmrc_penalties.rti_late_filing_1_to_9` | HM Revenue and Customs | flat | input: penalised tax months, employer with 1 to 9 employees | UK | 2015-03-06 | Income Tax (Pay As You Earn) Regulations 2003, reg 67I (inserted by SI 2014/2396) |
| `hmrc_penalties.rti_late_filing_10_to_49` | HM Revenue and Customs | flat | input: penalised tax months, employer with 10 to 49 employees | UK | 2015-03-06 | Income Tax (Pay As You Earn) Regulations 2003, reg 67I (inserted by SI 2014/2396) |
| `hmrc_penalties.rti_late_filing_50_to_249` | HM Revenue and Customs | flat | input: penalised tax months, employer with 50 to 249 employees | UK | 2014-10-06 | Income Tax (Pay As You Earn) Regulations 2003, reg 67I (inserted by SI 2014/2396) |
| `hmrc_penalties.rti_late_filing_250_plus` | HM Revenue and Customs | flat | input: penalised tax months, employer with 250 or more employees | UK | 2014-10-06 | Income Tax (Pay As You Earn) Regulations 2003, reg 67I (inserted by SI 2014/2396) |
| `hmrc_penalties.rti_extended_failure` | HM Revenue and Customs | rate | input: tax and NICs due on PAYE returns penalised for being more than 3 months late, in pounds | UK | 2014-10-06 | Finance Act 2009 Sch 55 para 6D |
| `hmrc_penalties.paye_late_payment_defaults_1_to_3` | HM Revenue and Customs | rate | input: PAYE paid late in a tax year with 1 to 3 defaults, in pounds | UK | 2010-04-06 | Finance Act 2009 Sch 56 para 6, version at 6 April 2010 (same rates after the 2011 substitution) |
| `hmrc_penalties.paye_late_payment_defaults_4_to_6` | HM Revenue and Customs | rate | input: PAYE paid late in a tax year with 4 to 6 defaults, in pounds | UK | 2010-04-06 | Finance Act 2009 Sch 56 para 6, version at 6 April 2010 (same rates after the 2011 substitution) |
| `hmrc_penalties.paye_late_payment_defaults_7_to_9` | HM Revenue and Customs | rate | input: PAYE paid late in a tax year with 7 to 9 defaults, in pounds | UK | 2010-04-06 | Finance Act 2009 Sch 56 para 6, version at 6 April 2010 (same rates after the 2011 substitution) |
| `hmrc_penalties.paye_late_payment_defaults_10_plus` | HM Revenue and Customs | rate | input: PAYE paid late in a tax year with 10 or more defaults, in pounds | UK | 2010-04-06 | Finance Act 2009 Sch 56 para 6, version at 6 April 2010 (same rates after the 2011 substitution) |
| `hmrc_penalties.paye_unpaid_6_months` | HM Revenue and Customs | rate | input: PAYE unpaid 6 months after the penalty date, in pounds | UK | 2010-04-06 | Finance Act 2009 Sch 56 para 7 |
| `hmrc_penalties.paye_unpaid_12_months` | HM Revenue and Customs | rate | input: PAYE unpaid 12 months after the penalty date, in pounds | UK | 2010-04-06 | Finance Act 2009 Sch 56 para 8 |
| `hmrc_penalties.ct_return_late_within_3_months` | HM Revenue and Customs | flat | input: company tax returns filed late, up to 3 months late | UK | 2025-01-01 | Finance Act 1998 Sch 18 para 17 (as amended by FA 2026 s.265) |
| `hmrc_penalties.ct_return_late_over_3_months` | HM Revenue and Customs | flat | input: company tax returns filed late, more than 3 months late | UK | 2025-01-01 | Finance Act 1998 Sch 18 para 17 (as amended by FA 2026 s.265) |
| `hmrc_penalties.ct_return_late_third_within_3_months` | HM Revenue and Customs | flat | input: company tax returns filed late, third successive failure, up to 3 months late | UK | 2025-01-01 | Finance Act 1998 Sch 18 para 17 (as amended by FA 2026 s.265) |
| `hmrc_penalties.ct_return_late_third_over_3_months` | HM Revenue and Customs | flat | input: company tax returns filed late, third successive failure, more than 3 months late | UK | 2025-01-01 | Finance Act 1998 Sch 18 para 17 (as amended by FA 2026 s.265) |
| `hmrc_penalties.ct_return_tax_geared` | HM Revenue and Customs | rate | input: unpaid corporation tax on returns filed 18 months to 2 years late, in pounds | UK | 2025-01-01 | Finance Act 1998 Sch 18 para 18 |
| `hmrc_penalties.ct_return_tax_geared_over_2_years` | HM Revenue and Customs | rate | input: unpaid corporation tax on returns filed more than 2 years late, in pounds | UK | 2025-01-01 | Finance Act 1998 Sch 18 para 18 |
| `hmrc_penalties.vat_late_payment_day_15` | HM Revenue and Customs | rate | input: VAT unpaid at day 15 after the due date, in pounds | UK | 2023-01-01 | Finance Act 2021 Sch 26 para 5; SI 2025/589 |
| `hmrc_penalties.vat_late_payment_day_30` | HM Revenue and Customs | rate | input: VAT unpaid at day 30 after the due date, in pounds | UK | 2023-01-01 | Finance Act 2021 Sch 26 para 5; SI 2025/589 |
| `hmrc_penalties.vat_late_payment_daily` | HM Revenue and Customs | rate | input: pound-years of VAT unpaid after day 30 (each pound unpaid for a year counts as one) | UK | 2023-01-01 | Finance Act 2021 Sch 26 para 8; SI 2025/589 |
| `hmrc_penalties.vat_late_return` | HM Revenue and Customs | flat | input: VAT returns filed late at or above the points threshold | UK | 2023-01-01 | Finance Act 2021 Sch 24 para 15 |
| `hmrc_penalties.late_payment_interest` | HM Revenue and Customs | rate | input: pound-years of tax paid late (each pound paid a year late counts as one) | UK | 2023-01-06 | HMRC, Rates and allowances: HMRC interest rates for late and early payments |
| `hmrc_penalties.ct_instalment_interest` | HM Revenue and Customs | rate | input: pound-years of underpaid corporation tax instalments | UK | 2024-08-12 | HMRC, Rates and allowances: HMRC interest rates for late and early payments, Corporation Tax Self Assessment: interest charged on underpaid quarterly instalment payments |
| `hmrc_penalties.senior_accounting_officer` | HM Revenue and Customs | flat | input: financial years for which the company failed to notify HMRC of its senior accounting officer | UK | 2009-07-21 | Finance Act 2009 Sch 46 para 7 |
| `pensions_regulator.fixed_penalty` | The Pensions Regulator | flat | input: fixed penalty notices | UK | 2012-07-01 | Employers' Duties (Registration and Compliance) Regulations 2010 (SI 2010/5), reg 12 |
| `pensions_regulator.escalating_1_to_4` | The Pensions Regulator | flat | input: days of escalating penalty, employer with 1 to 4 persons in its PAYE scheme | UK | 2012-07-01 | Employers' Duties (Registration and Compliance) Regulations 2010 (SI 2010/5), reg 13 Table 1 |
| `pensions_regulator.escalating_5_to_49` | The Pensions Regulator | flat | input: days of escalating penalty, employer with 5 to 49 persons in its PAYE scheme | UK | 2012-07-01 | Employers' Duties (Registration and Compliance) Regulations 2010 (SI 2010/5), reg 13 Table 1 |
| `pensions_regulator.escalating_50_to_249` | The Pensions Regulator | flat | input: days of escalating penalty, employer with 50 to 249 persons in its PAYE scheme | UK | 2012-07-01 | Employers' Duties (Registration and Compliance) Regulations 2010 (SI 2010/5), reg 13 Table 1 |
| `pensions_regulator.escalating_250_to_499` | The Pensions Regulator | flat | input: days of escalating penalty, employer with 250 to 499 persons in its PAYE scheme | UK | 2012-07-01 | Employers' Duties (Registration and Compliance) Regulations 2010 (SI 2010/5), reg 13 Table 1 |
| `pensions_regulator.escalating_500_plus` | The Pensions Regulator | flat | input: days of escalating penalty, employer with 500 or more persons in its PAYE scheme | UK | 2012-07-01 | Employers' Duties (Registration and Compliance) Regulations 2010 (SI 2010/5), reg 13 Table 1 |
| `companies_house_late_filing.private_up_to_1_month` | The Registrar of Companies | flat | input: accounts filed up to 1 month late by a private company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `companies_house_late_filing.private_1_to_3_months` | The Registrar of Companies | flat | input: accounts filed 1 to 3 months late by a private company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `companies_house_late_filing.private_3_to_6_months` | The Registrar of Companies | flat | input: accounts filed 3 to 6 months late by a private company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `companies_house_late_filing.private_over_6_months` | The Registrar of Companies | flat | input: accounts filed more than 6 months late by a private company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `companies_house_late_filing.public_up_to_1_month` | The Registrar of Companies | flat | input: accounts filed up to 1 month late by a public company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `companies_house_late_filing.public_1_to_3_months` | The Registrar of Companies | flat | input: accounts filed 1 to 3 months late by a public company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `companies_house_late_filing.public_3_to_6_months` | The Registrar of Companies | flat | input: accounts filed 3 to 6 months late by a public company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `companies_house_late_filing.public_over_6_months` | The Registrar of Companies | flat | input: accounts filed more than 6 months late by a public company (count a doubled penalty twice) | UK | 2009-02-01 | Companies (Late Filing Penalties) and Limited Liability Partnerships (Filing Periods and Late Filing Penalties) Regulations 2008 (SI 2008/497), reg 4 |
| `uk_ets_penalties.excess_emissions` | The UK ETS regulator | flat | input: allowances not surrendered by the deadline | UK | 2025-04-30 | Greenhouse Gas Emissions Trading Scheme Order 2020 (SI 2020/1265), art 52; ONS D7BT |
| `uk_ets_penalties.understatement` | The UK ETS regulator | flat | input: allowances of understated emissions | UK | 2025-04-30 | Greenhouse Gas Emissions Trading Scheme Order 2020 (SI 2020/1265), art 52; ONS D7BT |
| `parking_england.band_1_higher_full` | The council | flat | input: band 1 higher-level penalty charge notices paid in full | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_1_higher_discounted` | The council | flat | input: band 1 higher-level penalty charge notices paid at the discount | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_1_higher_after_charge_certificate` | The council | flat | input: band 1 higher-level penalty charge notices paid after a charge certificate | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_1_lower_full` | The council | flat | input: band 1 lower-level penalty charge notices paid in full | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_1_lower_discounted` | The council | flat | input: band 1 lower-level penalty charge notices paid at the discount | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_1_lower_after_charge_certificate` | The council | flat | input: band 1 lower-level penalty charge notices paid after a charge certificate | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_2_higher_full` | The council | flat | input: band 2 higher-level penalty charge notices paid in full | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_2_higher_discounted` | The council | flat | input: band 2 higher-level penalty charge notices paid at the discount | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_2_higher_after_charge_certificate` | The council | flat | input: band 2 higher-level penalty charge notices paid after a charge certificate | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_2_lower_full` | The council | flat | input: band 2 lower-level penalty charge notices paid in full | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_2_lower_discounted` | The council | flat | input: band 2 lower-level penalty charge notices paid at the discount | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_england.band_2_lower_after_charge_certificate` | The council | flat | input: band 2 lower-level penalty charge notices paid after a charge certificate | UK | 2022-05-31 | SI 2022/71 Sch 3 Part 1 Table 1 |
| `parking_london.band_a_higher_full` | The London borough council | flat | input: london band A higher-level parking notices, paid in full | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges |
| `parking_london.band_a_higher_discounted` | The London borough council | flat | input: london band A higher-level parking notices, paid at the discount | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.band_a_higher_after_charge_certificate` | The London borough council | flat | input: london band A higher-level parking notices, paid after a charge certificate | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.band_a_lower_full` | The London borough council | flat | input: london band A lower-level parking notices, paid in full | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges |
| `parking_london.band_a_lower_discounted` | The London borough council | flat | input: london band A lower-level parking notices, paid at the discount | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.band_a_lower_after_charge_certificate` | The London borough council | flat | input: london band A lower-level parking notices, paid after a charge certificate | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.band_b_higher_full` | The London borough council | flat | input: london band B higher-level parking notices, paid in full | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges |
| `parking_london.band_b_higher_discounted` | The London borough council | flat | input: london band B higher-level parking notices, paid at the discount | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.band_b_higher_after_charge_certificate` | The London borough council | flat | input: london band B higher-level parking notices, paid after a charge certificate | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.band_b_lower_full` | The London borough council | flat | input: london band B lower-level parking notices, paid in full | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges |
| `parking_london.band_b_lower_discounted` | The London borough council | flat | input: london band B lower-level parking notices, paid at the discount | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.band_b_lower_after_charge_certificate` | The London borough council | flat | input: london band B lower-level parking notices, paid after a charge certificate | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.bus_lane_and_moving_traffic_full` | The London borough council | flat | input: london bus lane and moving traffic notices, paid in full | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges |
| `parking_london.bus_lane_and_moving_traffic_discounted` | The London borough council | flat | input: london bus lane and moving traffic notices, paid at the discount | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.bus_lane_and_moving_traffic_after_charge_certificate` | The London borough council | flat | input: london bus lane and moving traffic notices, paid after a charge certificate | UK | 2025-04-07 | Wandsworth Council, PCN charges (updated 6 Oct 2025): 50% discount within 14 days, +50% on charge certificate |
| `parking_london.tfl_red_route_full` | Transport for London | flat | input: london TfL red route notices, paid in full | UK | 2022-01-17 | TfL, Red routes (page read 22 Dec 2026); MD2913; TfL press release 10 Jan 2022 |
| `parking_london.tfl_red_route_discounted` | Transport for London | flat | input: london TfL red route notices, paid at the discount | UK | 2022-01-17 | TfL, Red routes |
| `parking_london.tfl_red_route_after_charge_certificate` | Transport for London | flat | input: london TfL red route notices, paid after a charge certificate | UK | 2022-01-17 | TfL, PCN enforcement process (bus lane, stage 5) |
| `victim_surcharge_england_wales.fine_rate` | His Majesty's Courts and Tribunals Service | rate | input: fines of £5,000 or less imposed on the firm for offences from 16 June 2022, in pounds | UK | 2022-06-16 | Criminal Justice Act 2003 (Surcharge) Order 2012 (SI 2012/1696), art 6 and Schedule Table 3 (as substituted by SI 2022/584) |
| `victim_surcharge_england_wales.fine_cap` | His Majesty's Courts and Tribunals Service | flat | input: fines above £5,000 imposed on the firm for offences from 16 June 2022 | UK | 2022-06-16 | Criminal Justice Act 2003 (Surcharge) Order 2012 (SI 2012/1696), art 6 and Schedule Table 3 (as substituted by SI 2022/584) |
| `victim_surcharge_england_wales.conditional_discharge` | His Majesty's Courts and Tribunals Service | flat | input: conditional discharges ordered against the firm for offences from 16 June 2022 | UK | 2022-06-16 | Criminal Justice Act 2003 (Surcharge) Order 2012 (SI 2012/1696), art 6 and Schedule Table 3 (as substituted by SI 2022/584) |
| `right_to_rent.lodger_first_breach` | The Home Office | flat | input: disqualified lodgers penalised (lodger, first breach) | UK | 2024-02-13 | Home Office, Code of practice for landlords and their agents: the right to rent scheme, 1 October 2026 (accessible HTML), Stage 3 table and Faster Payment Option |
| `right_to_rent.lodger_first_breach_fast_payment` | The Home Office | flat | input: disqualified lodgers penalised (lodger, first breach, paid within 21 days) | UK | 2024-02-13 | Home Office, Code of practice for landlords and their agents: the right to rent scheme, 1 October 2026 (accessible HTML), Stage 3 table and Faster Payment Option |
| `right_to_rent.lodger_repeat_breach` | The Home Office | flat | input: disqualified lodgers penalised (lodger, repeat breach) | UK | 2024-02-13 | Home Office, Code of practice for landlords and their agents: the right to rent scheme, 1 October 2026 (accessible HTML), Stage 3 table and Faster Payment Option |
| `right_to_rent.occupier_first_breach` | The Home Office | flat | input: disqualified other occupiers penalised (other occupier, first breach) | UK | 2024-02-13 | Home Office, Code of practice for landlords and their agents: the right to rent scheme, 1 October 2026 (accessible HTML), Stage 3 table and Faster Payment Option |
| `right_to_rent.occupier_first_breach_fast_payment` | The Home Office | flat | input: disqualified other occupiers penalised (other occupier, first breach, paid within 21 days) | UK | 2024-02-13 | Home Office, Code of practice for landlords and their agents: the right to rent scheme, 1 October 2026 (accessible HTML), Stage 3 table and Faster Payment Option |
| `right_to_rent.occupier_repeat_breach` | The Home Office | flat | input: disqualified other occupiers penalised (other occupier, repeat breach) | UK | 2024-02-13 | Home Office, Code of practice for landlords and their agents: the right to rent scheme, 1 October 2026 (accessible HTML), Stage 3 table and Faster Payment Option |
| `removed_vehicles.police_removal_on_road_upright_undamaged_le_3_5t` | The police or removal authority | flat | input: vehicles removed by the police, on road upright undamaged up to 3.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_upright_undamaged_3_5_to_7_5t` | The police or removal authority | flat | input: vehicles removed by the police, on road upright undamaged 3.5 to 7.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_upright_undamaged_7_5_to_18t` | The police or removal authority | flat | input: vehicles removed by the police, on road upright undamaged 7.5 to 18 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_upright_undamaged_over_18t` | The police or removal authority | flat | input: vehicles removed by the police, on road upright undamaged over 18 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_overturned_or_damaged_le_3_5t` | The police or removal authority | flat | input: vehicles removed by the police, on road overturned or damaged up to 3.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_overturned_or_damaged_3_5_to_7_5t` | The police or removal authority | flat | input: vehicles removed by the police, on road overturned or damaged 3.5 to 7.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_overturned_or_damaged_7_5_to_18t_unladen` | The police or removal authority | flat | input: vehicles removed by the police, on road overturned or damaged 7.5 to 18 tonnes unladen | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_overturned_or_damaged_7_5_to_18t_laden` | The police or removal authority | flat | input: vehicles removed by the police, on road overturned or damaged 7.5 to 18 tonnes laden | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_overturned_or_damaged_over_18t_unladen` | The police or removal authority | flat | input: vehicles removed by the police, on road overturned or damaged over 18 tonnes unladen | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_on_road_overturned_or_damaged_over_18t_laden` | The police or removal authority | flat | input: vehicles removed by the police, on road overturned or damaged over 18 tonnes laden | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_upright_undamaged_le_3_5t` | The police or removal authority | flat | input: vehicles removed by the police, off road upright undamaged up to 3.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_upright_undamaged_3_5_to_7_5t` | The police or removal authority | flat | input: vehicles removed by the police, off road upright undamaged 3.5 to 7.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_upright_undamaged_7_5_to_18t_unladen` | The police or removal authority | flat | input: vehicles removed by the police, off road upright undamaged 7.5 to 18 tonnes unladen | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_upright_undamaged_7_5_to_18t_laden` | The police or removal authority | flat | input: vehicles removed by the police, off road upright undamaged 7.5 to 18 tonnes laden | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_upright_undamaged_over_18t_unladen` | The police or removal authority | flat | input: vehicles removed by the police, off road upright undamaged over 18 tonnes unladen | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_upright_undamaged_over_18t_laden` | The police or removal authority | flat | input: vehicles removed by the police, off road upright undamaged over 18 tonnes laden | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_overturned_or_damaged_le_3_5t` | The police or removal authority | flat | input: vehicles removed by the police, off road overturned or damaged up to 3.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_overturned_or_damaged_3_5_to_7_5t` | The police or removal authority | flat | input: vehicles removed by the police, off road overturned or damaged 3.5 to 7.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_overturned_or_damaged_7_5_to_18t_unladen` | The police or removal authority | flat | input: vehicles removed by the police, off road overturned or damaged 7.5 to 18 tonnes unladen | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_overturned_or_damaged_7_5_to_18t_laden` | The police or removal authority | flat | input: vehicles removed by the police, off road overturned or damaged 7.5 to 18 tonnes laden | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_overturned_or_damaged_over_18t_unladen` | The police or removal authority | flat | input: vehicles removed by the police, off road overturned or damaged over 18 tonnes unladen | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_removal_off_road_overturned_or_damaged_over_18t_laden` | The police or removal authority | flat | input: vehicles removed by the police, off road overturned or damaged over 18 tonnes laden | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331 |
| `removed_vehicles.police_storage_per_day_two_wheeled` | The police or removal authority | flat | input: days of storage of removed vehicles, two-wheeled | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 5 Table 2 |
| `removed_vehicles.police_storage_per_day_le_3_5t` | The police or removal authority | flat | input: days of storage of removed vehicles, up to 3.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 5 Table 2 |
| `removed_vehicles.police_storage_per_day_3_5_to_7_5t` | The police or removal authority | flat | input: days of storage of removed vehicles, 3.5 to 7.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 5 Table 2 |
| `removed_vehicles.police_storage_per_day_7_5_to_18t` | The police or removal authority | flat | input: days of storage of removed vehicles, 7.5 to 18 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 5 Table 2 |
| `removed_vehicles.police_storage_per_day_over_18t` | The police or removal authority | flat | input: days of storage of removed vehicles, over 18 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 5 Table 2 |
| `removed_vehicles.police_disposal_two_wheeled` | The police or removal authority | flat | input: removed vehicles disposed of, two-wheeled | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 6 Table 3 |
| `removed_vehicles.police_disposal_le_3_5t` | The police or removal authority | flat | input: removed vehicles disposed of, up to 3.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 6 Table 3 |
| `removed_vehicles.police_disposal_3_5_to_7_5t` | The police or removal authority | flat | input: removed vehicles disposed of, 3.5 to 7.5 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 6 Table 3 |
| `removed_vehicles.police_disposal_7_5_to_18t` | The police or removal authority | flat | input: removed vehicles disposed of, 7.5 to 18 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 6 Table 3 |
| `removed_vehicles.police_disposal_over_18t` | The police or removal authority | flat | input: removed vehicles disposed of, over 18 tonnes | UK | 2023-04-06 | Removal, Storage and Disposal of Vehicles (Prescribed Sums and Charges) Regulations 2008 (SI 2008/2095), as amended by SI 2023/331, reg 6 Table 3 |
| `removed_vehicles.cpe_removal_outside_london` | The council | flat | input: council removal outside London (vehicles) | UK | 2022-05-31 | Civil Enforcement of Road Traffic Contraventions (Approved Devices, Charging Guidelines and General Provisions) (England) Regulations 2022 (SI 2022/71), Sch 3 Part 2 |
| `removed_vehicles.cpe_storage_per_day_outside_london` | The council | flat | input: council storage outside London, per day (days) | UK | 2022-05-31 | Civil Enforcement of Road Traffic Contraventions (Approved Devices, Charging Guidelines and General Provisions) (England) Regulations 2022 (SI 2022/71), Sch 3 Part 2 |
| `removed_vehicles.cpe_disposal_outside_london` | The council | flat | input: council disposal outside London (vehicles) | UK | 2022-05-31 | Civil Enforcement of Road Traffic Contraventions (Approved Devices, Charging Guidelines and General Provisions) (England) Regulations 2022 (SI 2022/71), Sch 3 Part 2 |
| `removed_vehicles.cpe_immobilisation_release_outside_london` | The council | flat | input: council clamp release outside London (vehicles) | UK | 2022-05-31 | Civil Enforcement of Road Traffic Contraventions (Approved Devices, Charging Guidelines and General Provisions) (England) Regulations 2022 (SI 2022/71), Sch 3 Part 2 |
| `removed_vehicles.london_release_from_pound` | The London borough council | flat | input: london release from the pound (vehicles) | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges; RBKC parking penalty charges page (updated 7 Jul 2026) |
| `removed_vehicles.london_storage_per_day` | The London borough council | flat | input: london storage, per day (days) | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges; RBKC parking penalty charges page (updated 7 Jul 2026) |
| `removed_vehicles.london_disposal` | The London borough council | flat | input: london disposal (vehicles) | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges; RBKC parking penalty charges page (updated 7 Jul 2026) |
| `removed_vehicles.london_clamp_release` | The London borough council | flat | input: london clamp release (vehicles) | UK | 2025-04-07 | Mayor of London decision MD3328 (5 Feb 2025), London Councils TEC charges; RBKC parking penalty charges page (updated 7 Jul 2026) |
| `tobacco_vape_penalties.england_wales_full` | The enforcement authority | flat | input: tobacco and vape fixed penalty notices in England and Wales paid in full | UK | 2026-10-29 | Tobacco and Vapes Act 2026 s.37 (England) and s.40 (Wales) |
| `tobacco_vape_penalties.england_wales_early` | The enforcement authority | flat | input: tobacco and vape fixed penalty notices in England and Wales paid within 14 days | UK | 2026-10-29 | Tobacco and Vapes Act 2026 s.37 (England) and s.40 (Wales) |
| `tobacco_vape_penalties.scotland_full` | The enforcement authority | flat | input: tobacco and vape fixed penalty notices in Scotland paid in full | UK | 2011-04-01 | Sale of Tobacco (Registration of Moveable Structures and Fixed Penalty Notices) (Scotland) Regulations 2011 (SSI 2011/23), reg 7 and Schedule |
| `tobacco_vape_penalties.scotland_discounted` | The enforcement authority | flat | input: tobacco and vape fixed penalty notices in Scotland paid at the discount | UK | 2011-04-01 | Sale of Tobacco (Registration of Moveable Structures and Fixed Penalty Notices) (Scotland) Regulations 2011 (SSI 2011/23), reg 7 and Schedule |
| `tobacco_vape_penalties.scotland_repeat_increment` | The enforcement authority | flat | input: previous fixed penalties or convictions in the 2 years before each Scottish notice, summed over notices | UK | 2011-04-01 | Sale of Tobacco (Registration of Moveable Structures and Fixed Penalty Notices) (Scotland) Regulations 2011 (SSI 2011/23), reg 7 and Schedule |
| `tobacco_vape_penalties.scotland_sections_5_and_7` | The enforcement authority | flat | input: section 5 and 7 fixed penalty notices in Scotland paid in full | UK | 2011-04-01 | SSI 2011/23 reg 6 (version at 28 Oct 2026) |
| `tobacco_vape_penalties.ni_unregistered_premises` | The enforcement authority | flat | input: northern Ireland fixed penalty notices for unregistered or wrong premises, or restricted areas | UK | 2022-02-01 | Tobacco Retailer (Fixed Penalty) (Amount) (Amendment) Regulations (Northern Ireland) 2026 (SR 2026/171), Schedule; same amounts in SR 2021/331 from 1 Feb 2022 |
| `tobacco_vape_penalties.ni_underage_and_proxy_sales` | The enforcement authority | flat | input: northern Ireland fixed penalty notices for underage, proxy, vending or loose cigarette sales | UK | 2022-02-01 | Tobacco Retailer (Fixed Penalty) (Amount) (Amendment) Regulations (Northern Ireland) 2026 (SR 2026/171), Schedule; same amounts in SR 2021/331 from 1 Feb 2022 |
| `tobacco_vape_penalties.ni_notice_display` | The enforcement authority | flat | input: northern Ireland fixed penalty notices for notice or display failures | UK | 2022-02-01 | Tobacco Retailer (Fixed Penalty) (Amount) (Amendment) Regulations (Northern Ireland) 2026 (SR 2026/171), Schedule; same amounts in SR 2021/331 from 1 Feb 2022 |
| `tobacco_vape_penalties.ni_failure_to_notify` | The enforcement authority | flat | input: northern Ireland fixed penalty notices for failure to notify changes | UK | 2022-02-01 | Tobacco Retailer (Fixed Penalty) (Amount) (Amendment) Regulations (Northern Ireland) 2026 (SR 2026/171), Schedule; same amounts in SR 2021/331 from 1 Feb 2022 |
| `air_passenger_compensation.compensation_up_to_1500km` | The passenger | flat | input: passengers compensated, flights up to 1,500 km | UK | 2020-12-31 | Regulation (EC) No 261/2004 (UK retained, revised) Art. 7 |
| `air_passenger_compensation.compensation_1500_to_3500km` | The passenger | flat | input: passengers compensated, flights of 1,500 to 3,500 km | UK | 2020-12-31 | Regulation (EC) No 261/2004 (UK retained, revised) Art. 7 |
| `air_passenger_compensation.compensation_over_3500km` | The passenger | flat | input: passengers compensated, flights over 3,500 km | UK | 2020-12-31 | Regulation (EC) No 261/2004 (UK retained, revised) Art. 7 |
| `air_passenger_compensation.downgrade_refund_up_to_1500km` | The passenger | rate | input: ticket prices of downgraded passengers, flights up to 1,500 km, in pounds | UK | 2020-12-31 | Regulation (EC) No 261/2004 (UK retained, revised) Art. 10 |
| `air_passenger_compensation.downgrade_refund_1500_to_3500km` | The passenger | rate | input: ticket prices of downgraded passengers, flights of 1,500 to 3,500 km, in pounds | UK | 2020-12-31 | Regulation (EC) No 261/2004 (UK retained, revised) Art. 10 |
| `air_passenger_compensation.downgrade_refund_over_3500km` | The passenger | rate | input: ticket prices of downgraded passengers, flights over 3,500 km, in pounds | UK | 2020-12-31 | Regulation (EC) No 261/2004 (UK retained, revised) Art. 10 |
| `ferry_passenger_compensation.delay` | The passenger | rate | input: ticket prices of passengers compensated at 25%, in pounds | UK | 2020-12-31 | Regulation (EU) No 1177/2010 (UK retained, revised) Art. 19 |
| `ferry_passenger_compensation.double_delay` | The passenger | rate | input: ticket prices of passengers compensated at 50%, in pounds | UK | 2020-12-31 | Regulation (EU) No 1177/2010 (UK retained, revised) Art. 19 |
| `electricity_network_standards.normal_restoration_initial_domestic` | The customer | flat | input: power cut payments made, normal restoration initial domestic | UK | 2026-04-01 | Ofgem: Check if you can get a payment for a power cut (links 'Adjustments to the GSOP for 2026', published 13 Mar 2026) |
| `electricity_network_standards.normal_restoration_initial_non_domestic` | The customer | flat | input: power cut payments made, normal restoration initial non domestic | UK | 2026-04-01 | Ofgem: Check if you can get a payment for a power cut (links 'Adjustments to the GSOP for 2026', published 13 Mar 2026) |
| `electricity_network_standards.normal_restoration_each_further_12h` | The customer | flat | input: power cut payments made, normal restoration each further 12h | UK | 2026-04-01 | Ofgem: Check if you can get a payment for a power cut (links 'Adjustments to the GSOP for 2026', published 13 Mar 2026) |
| `electricity_network_standards.severe_weather_initial` | The customer | flat | input: power cut payments made, severe weather initial | UK | 2026-04-01 | Ofgem: Check if you can get a payment for a power cut (links 'Adjustments to the GSOP for 2026', published 13 Mar 2026) |
| `electricity_network_standards.severe_weather_each_further_6h` | The customer | flat | input: power cut payments made, severe weather each further 6h | UK | 2026-04-01 | Ofgem: Check if you can get a payment for a power cut (links 'Adjustments to the GSOP for 2026', published 13 Mar 2026) |
| `electricity_network_standards.multiple_interruptions` | The customer | flat | input: power cut payments made, multiple interruptions | UK | 2026-04-01 | Ofgem: Check if you can get a payment for a power cut (links 'Adjustments to the GSOP for 2026', published 13 Mar 2026) |
| `energy_supplier_standards.standard_payment` | The customer | flat | input: supplier guaranteed standards failures | UK | 2016-01-01 | Electricity and Gas (Standards of Performance) (Suppliers) Regulations 2015 reg 8, as amended from 2 January 2025 |
| `energy_supplier_standards.late_payment` | The customer | flat | input: supplier standards payments made late | UK | 2016-01-01 | Electricity and Gas (Standards of Performance) (Suppliers) Regulations 2015 reg 8, as amended from 2 January 2025 |
| `nie_networks_standards.supply_restoration_domestic` | The customer | flat | input: NIE Networks payments made, supply restoration domestic | UK | 2026-12-22 | NIE Networks: Customer Standards (guaranteed standards page) |
| `nie_networks_standards.supply_restoration_non_domestic` | The customer | flat | input: NIE Networks payments made, supply restoration non domestic | UK | 2026-12-22 | NIE Networks: Customer Standards (guaranteed standards page) |
| `nie_networks_standards.supply_restoration_each_further_12h` | The customer | flat | input: NIE Networks payments made, supply restoration each further 12h | UK | 2026-12-22 | NIE Networks: Customer Standards (guaranteed standards page) |
| `nie_networks_standards.other_standard_failure` | The customer | flat | input: NIE Networks payments made, other standard failure | UK | 2026-12-22 | NIE Networks: Customer Standards (guaranteed standards page) |
| `nie_networks_standards.planned_interruption_notice_non_domestic` | The customer | flat | input: NIE Networks payments made, planned interruption notice non domestic | UK | 2026-12-22 | NIE Networks: Customer Standards (guaranteed standards page) |
| `water_standards_england.appointment_not_made_properly` | The customer | flat | input: payments made in England, appointment not made properly | UK | 2025-07-02 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.appointment_not_kept` | The customer | flat | input: payments made in England, appointment not kept | UK | 2025-07-02 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.account_query_complaint_payment_arrangement` | The customer | flat | input: payments made in England, account query complaint payment arrangement | UK | 2008-04-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.planned_interruption_notice_household` | The customer | flat | input: payments made in England, planned interruption notice household | UK | 2008-04-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.planned_interruption_notice_non_household` | The customer | flat | input: payments made in England, planned interruption notice non household | UK | 2008-04-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.supply_not_restored_initial_household` | The customer | flat | input: payments made in England, supply not restored initial household | UK | 2008-04-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.supply_not_restored_each_further_12h_household` | The customer | flat | input: payments made in England, supply not restored each further 12h household | UK | 2025-07-02 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.supply_not_restored_initial_non_household` | The customer | flat | input: payments made in England, supply not restored initial non household | UK | 2008-04-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.supply_not_restored_each_further_12h_non_household` | The customer | flat | input: payments made in England, supply not restored each further 12h non household | UK | 2025-07-02 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.low_pressure_per_occasion` | The customer | flat | input: payments made in England, low pressure per occasion | UK | 2025-07-02 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.late_payment_household` | The customer | flat | input: late guaranteed standards payments to household customers in England | UK | 2025-07-02 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.late_supply_or_internal_flooding_payment_non_household` | The customer | flat | input: late supply interruption or internal sewer flooding payments to non-household customers in England | UK | 2025-07-02 | SI 2025/662 reg 14, substituting reg 17J: £100 for a late supply interruption or internal sewer flooding payment to a non-domestic customer |
| `water_standards_england.late_other_payment_non_household` | The customer | flat | input: other late guaranteed standards payments to non-household customers in England, including external sewer flooding | UK | 2025-07-02 | SI 2025/662 reg 14, substituting reg 17J and inserting reg 17JA: £40 in any other case, and for a late external flooding payment |
| `water_standards_england.core_priority_services` | The customer | flat | input: payments made in England, core priority services | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.domestic_arrears_procedure` | The customer | flat | input: payments made in England, domestic arrears procedure | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.meter_not_read_first` | The customer | flat | input: payments made in England, meter not read first | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.meter_not_read_subsequent` | The customer | flat | input: payments made in England, meter not read subsequent | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.water_quality_notice_initial_household` | The customer | flat | input: payments made in England, water quality notice initial household | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.water_quality_notice_initial_non_household` | The customer | flat | input: payments made in England, water quality notice initial non household | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.water_quality_notice_each_further_24h_household` | The customer | flat | input: payments made in England, water quality notice each further 24h household | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.water_quality_notice_each_further_24h_non_household` | The customer | flat | input: payments made in England, water quality notice each further 24h non household | UK | 2025-10-01 | GOV.UK press release 2 Jul 2025, Annex A (Defra); checked against SI 2025/662 as made |
| `water_standards_england.appointment` | The customer | flat | input: payments made in England, appointment | UK | 2008-04-01 | SI 2008/594 regs 17C-17J, point-in-time version at 1 Jul 2025; also GOV.UK press release 2 Jul 2025 Annex A 'Old GSS payment' |
| `water_standards_england.supply_not_restored_each_further_24h_household` | The customer | flat | input: payments made in England, supply not restored each further 24h household | UK | 2008-04-01 | SI 2008/594 regs 17C-17J, point-in-time version at 1 Jul 2025; also GOV.UK press release 2 Jul 2025 Annex A 'Old GSS payment' |
| `water_standards_england.supply_not_restored_each_further_24h_non_household` | The customer | flat | input: payments made in England, supply not restored each further 24h non household | UK | 2008-04-01 | SI 2008/594 regs 17C-17J, point-in-time version at 1 Jul 2025; also GOV.UK press release 2 Jul 2025 Annex A 'Old GSS payment' |
| `water_standards_england.low_pressure` | The customer | flat | input: payments made in England, low pressure | UK | 2008-04-01 | SI 2008/594 regs 17C-17J, point-in-time version at 1 Jul 2025; also GOV.UK press release 2 Jul 2025 Annex A 'Old GSS payment' |
| `water_standards_england.late_payment_appointment_complaint` | The customer | flat | input: payments made in England, late payment appointment complaint | UK | 2008-04-01 | SI 2008/594 regs 17C-17J, point-in-time version at 1 Jul 2025; also GOV.UK press release 2 Jul 2025 Annex A 'Old GSS payment' |
| `water_standards_england.late_payment_supply_household` | The customer | flat | input: payments made in England, late payment supply household | UK | 2008-04-01 | SI 2008/594 regs 17C-17J, point-in-time version at 1 Jul 2025; also GOV.UK press release 2 Jul 2025 Annex A 'Old GSS payment' |
| `water_standards_england.late_payment_supply_non_household` | The customer | flat | input: payments made in England, late payment supply non household | UK | 2008-04-01 | SI 2008/594 regs 17C-17J, point-in-time version at 1 Jul 2025; also GOV.UK press release 2 Jul 2025 Annex A 'Old GSS payment' |
| `water_standards_wales.appointment` | The customer | flat | input: payments made in Wales, appointment | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 6 (revised) |
| `water_standards_wales.complaint_account_query` | The customer | flat | input: payments made in Wales, complaint account query | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 7 (revised) |
| `water_standards_wales.planned_interruption_notice_domestic` | The customer | flat | input: payments made in Wales, planned interruption notice domestic | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 8 (revised) |
| `water_standards_wales.planned_interruption_notice_non_domestic` | The customer | flat | input: payments made in Wales, planned interruption notice non domestic | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 8 (revised) |
| `water_standards_wales.supply_not_restored_initial_domestic` | The customer | flat | input: payments made in Wales, supply not restored initial domestic | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 regs 6-13 (revised) |
| `water_standards_wales.supply_not_restored_each_further_24h_domestic` | The customer | flat | input: payments made in Wales, supply not restored each further 24h domestic | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 regs 6-13 (revised) |
| `water_standards_wales.supply_not_restored_initial_non_domestic` | The customer | flat | input: payments made in Wales, supply not restored initial non domestic | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 regs 6-13 (revised) |
| `water_standards_wales.supply_not_restored_each_further_24h_non_domestic` | The customer | flat | input: payments made in Wales, supply not restored each further 24h non domestic | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 regs 6-13 (revised) |
| `water_standards_wales.low_pressure` | The customer | flat | input: payments made in Wales, low pressure | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 10 (revised) |
| `water_standards_wales.late_payment_appointment_complaint` | The customer | flat | input: payments made in Wales, late payment appointment complaint | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 13 (revised) |
| `water_standards_wales.late_payment_supply_flooding_domestic` | The customer | flat | input: payments made in Wales, late payment supply flooding domestic | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 13 (revised) |
| `water_standards_wales.late_payment_supply_flooding_other` | The customer | flat | input: payments made in Wales, late payment supply flooding other | UK | 2008-04-01 | Water Supply and Sewerage Services (Customer Service Standards) Regulations 2008 Part 2 reg 13 (revised) |
| `customer_redress.sewer_flooding` | The customer | variable (`firm_sewer_flooding_payments`) | see the variable | UK | 2008-04-01 | Customer redress (amounts supplied) |
| `customer_redress.motor_finance_redress` | The customer | variable (`firm_motor_finance_redress_paid`) | see the variable | UK | 2025-01-01 | Customer redress (amounts supplied) |
| `home_loss_payments.england_other_occupier` | The displaced occupier | flat | input: occupiers displaced in England with no owner's interest | UK | 2023-10-01 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `home_loss_payments.england_owner_minimum` | The displaced occupier | flat | input: owners displaced in England whose interest was worth up to £81,000 | UK | 2023-10-01 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `home_loss_payments.england_owner_rate` | The displaced occupier | rate | input: market value of owners' interests in England worth between £81,000 and £810,000, in pounds | UK | 2023-10-01 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `home_loss_payments.england_owner_maximum` | The displaced occupier | flat | input: owners displaced in England whose interest was worth £810,000 or more | UK | 2023-10-01 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `home_loss_payments.wales_other_occupier` | The displaced occupier | flat | input: occupiers displaced in Wales with no owner's interest | UK | 2025-03-05 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `home_loss_payments.wales_owner_minimum` | The displaced occupier | flat | input: owners displaced in Wales whose interest was worth up to £80,000 | UK | 2025-03-05 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `home_loss_payments.wales_owner_rate` | The displaced occupier | rate | input: market value of owners' interests in Wales worth between £80,000 and £820,000, in pounds | UK | 2025-03-05 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `home_loss_payments.wales_owner_maximum` | The displaced occupier | flat | input: owners displaced in Wales whose interest was worth £820,000 or more | UK | 2025-03-05 | Land Compensation Act 1973 s.30; Home Loss Payments (Prescribed Amounts) Regulations |
| `loss_payments.basic_england` | The owner of the interest | rate | input: value of interests worth up to £1,000,000, England, notice from 18 February 2026, in pounds | UK | 2026-02-18 | Land Compensation Act 1973 ss.33A-33C (as amended by Planning and Infrastructure Act 2025 s.110) |
| `loss_payments.basic_england_cap` | The owner of the interest | flat | input: interests worth more than £1,000,000, England, notice from 18 February 2026 | UK | 2026-02-18 | Land Compensation Act 1973 ss.33A-33C (as amended by Planning and Infrastructure Act 2025 s.110) |
| `loss_payments.basic_earlier` | The owner of the interest | rate | input: value of interests worth up to £1,000,000, Wales, or England with an earlier notice, in pounds | UK | 2004-10-31 | Land Compensation Act 1973 ss.33A-33C (as amended by Planning and Infrastructure Act 2025 s.110) |
| `loss_payments.basic_earlier_cap` | The owner of the interest | flat | input: interests worth more than £1,000,000, Wales, or England with an earlier notice | UK | 2004-10-31 | Land Compensation Act 1973 ss.33A-33C (as amended by Planning and Infrastructure Act 2025 s.110) |
| `loss_payments.occupiers_loss` | The occupier | variable (`firm_occupiers_loss_payments_paid`) | see the variable | UK | 2004-10-31 | Loss payments on compulsory purchase |
| `artists_resale_right.band_up_to_50000` | The artist | rate | input: parts of qualifying resale prices up to £50,000, summed over resales, in pounds | UK | 2024-04-01 | Artist's Resale Right Regulations 2006 Sch.1 and reg.12 (as amended by SI 2023/1285) |
| `artists_resale_right.band_50000_to_200000` | The artist | rate | input: parts of qualifying resale prices £50,000 to £200,000, summed over resales, in pounds | UK | 2024-04-01 | Artist's Resale Right Regulations 2006 Sch.1 and reg.12 (as amended by SI 2023/1285) |
| `artists_resale_right.band_200000_to_350000` | The artist | rate | input: parts of qualifying resale prices £200,000 to £350,000, summed over resales, in pounds | UK | 2024-04-01 | Artist's Resale Right Regulations 2006 Sch.1 and reg.12 (as amended by SI 2023/1285) |
| `artists_resale_right.band_350000_to_500000` | The artist | rate | input: parts of qualifying resale prices £350,000 to £500,000, summed over resales, in pounds | UK | 2024-04-01 | Artist's Resale Right Regulations 2006 Sch.1 and reg.12 (as amended by SI 2023/1285) |
| `artists_resale_right.band_500000_to_2000000` | The artist | rate | input: parts of qualifying resale prices £500,000 to £2,000,000, summed over resales, in pounds | UK | 2024-04-01 | Artist's Resale Right Regulations 2006 Sch.1 and reg.12 (as amended by SI 2023/1285) |
| `business_tenancies_ni.compensation_up_to_5_years` | The tenant | rate | input: net annual value of Northern Ireland holdings where the firm paid compensation, qualifying period up to 5 years, in pounds | UK | 2003-04-01 | Business Tenancies (Northern Ireland) Order 1996 art.23 |
| `business_tenancies_ni.compensation_5_to_10_years` | The tenant | rate | input: net annual value of Northern Ireland holdings where the firm paid compensation, qualifying period over 5 and up to 10 years, in pounds | UK | 2003-04-01 | Business Tenancies (Northern Ireland) Order 1996 art.23 |
| `business_tenancies_ni.compensation_10_to_15_years` | The tenant | rate | input: net annual value of Northern Ireland holdings where the firm paid compensation, qualifying period over 10 and up to 15 years, in pounds | UK | 2003-04-01 | Business Tenancies (Northern Ireland) Order 1996 art.23 |
| `business_tenancies_ni.compensation_over_15_years` | The tenant | rate | input: net annual value of Northern Ireland holdings where the firm paid compensation, qualifying period over 15 years, in pounds | UK | 2003-04-01 | Business Tenancies (Northern Ireland) Order 1996 art.23 |
| `employment_penalties.minimum_wage` | The Secretary of State | variable (`firm_minimum_wage_penalty`) | see the variable | UK | 2016-04-01 | Department for Business and Trade (employment penalties) |
| `employment_penalties.unpaid_tribunal_award` | The Secretary of State | variable (`firm_unpaid_tribunal_award_penalty`) | see the variable | UK | 2016-04-06 | Department for Business and Trade (employment penalties) |
| `rail_passenger_compensation.international_60_to_119_minutes` | The passenger | rate | input: ticket prices of international journeys delayed 60 to 119 minutes, in pounds | UK | 2020-12-31 | Regulation (EC) No 1371/2007 (UK retained, revised) Art. 17 |
| `rail_passenger_compensation.international_120_minutes_plus` | The passenger | rate | input: ticket prices of international journeys delayed 120 minutes or more, in pounds | UK | 2020-12-31 | Regulation (EC) No 1371/2007 (UK retained, revised) Art. 17 |
| `rail_passenger_compensation.delay_repay` | The passenger | variable (`firm_rail_delay_compensation_paid`) | see the variable | UK | 2020-12-31 | Rail operators (passenger compensation) |
| `broadband_automatic_compensation.loss_of_service` | The customer | flat | input: automatic compensation paid for each day of lost service (days) | UK | 2026-04-30 | BT: Automatic compensation (paying firm's page); same figures on EE autocomp page and Communications Ombudsman guide ('as of April 2026') |
| `broadband_automatic_compensation.missed_appointment` | The customer | flat | input: automatic compensation paid for each missed engineer appointment (appointments) | UK | 2026-04-30 | BT: Automatic compensation (paying firm's page); same figures on EE autocomp page and Communications Ombudsman guide ('as of April 2026') |
| `broadband_automatic_compensation.delayed_provision` | The customer | flat | input: automatic compensation paid for each day of delay in starting a new service (days) | UK | 2026-04-30 | BT: Automatic compensation (paying firm's page); same figures on EE autocomp page and Communications Ombudsman guide ('as of April 2026') |
| `tobacco_vape_penalties.scotland_sections_5_and_7_discounted` | The enforcement authority | flat | input: section 5 and 7 fixed penalty notices in Scotland paid at the discount | UK | 2011-04-01 | SSI 2011/23 reg 6 (version at 28 Oct 2026) |

What the rows leave out:

- **Companies House**: an LLP's confirmation statement, charge, strike-off and
  change of name cost the same as a company's, so the same rows hold them,
  but an LLP is not a company in `firm_legal_form` and must supply its
  confirmation statement count. An LLP's online incorporation cost £10, not
  £12, before May 2024. Same-day services, searches, certified copies and
  Register of Overseas Entities fees are not rows: they are prices for
  optional services, or their earlier amounts could not be checked at
  source.
- **Community interest companies**: the CIC Regulator's £15 fees are paid on
  top of any Companies House fee for the same filing (the incorporation fee,
  and the change of name fee on conversion; the CIC34 report goes with the
  annual accounts), so each is its own row and nothing is counted twice. The model has no flag for
  a community interest company, so every count is an input.
- **Data protection fee**: the £5 direct debit discount, the tier 1 fee for
  charities and small occupational pension schemes whatever their size, and
  the staff-only test for public authorities are not modelled. A firm whose
  processing is all exempt processing pays nothing, so whether it pays is an
  input, 0 by default.

- **Training levies**: each levy Order makes one assessment for each levy
  period it names, on the pay of an earlier base tax year. Model year Y holds
  the levy for the levy year that begins in calendar year Y (the levy period
  from 1 September Y in Northern Ireland), whenever the cash is paid; ECITB
  levies are payable the following year. The model takes the model year's
  pay for the CITB base unless `firm_citb_paye_payroll` is supplied; the ECITB
  and Northern Ireland inputs are the base-period amounts. In a model year
  no Order covers yet, the last Order's rates and thresholds are carried
  forward, not a forecast: CITB and ECITB from 2029, and the Northern Ireland
  levy from 2027 until its next yearly Order is made. The 2020 ECITB Order's
  periods before 2022 are left out because their dates were not read at
  source. `firm_citb_in_scope` is false by default: SIC section F includes
  trades outside CITB's scope. The 2026 CITB Order charges all emoluments and
  payments to sub-contractors; the model has one PAYE base and one CIS base
  throughout. Charities, which are exempt from all three levies, and a
  Northern Ireland employer's election to use the following base year, are
  not modelled.

## Adding a row

No Python is needed.

1. Check every amount, threshold and date at its source (legislation.gov.uk,
   GOV.UK or the charging body), and note the page. A value that cannot be
   checked is not added.
2. Add the row to `policyengine_uk/parameters/gov/fees/<body>.yaml`, or make
   that file for a new body. Give `metadata.fee`, an `in_force` switch whose
   first value is `false`, and the shape's child parameters, each with its
   `unit`, `label` and `reference`.
3. Add a line for it to the table of rows above. A test fails if the table
   and the files differ.
4. Add a worked case to `policyengine_uk/tests/policy/baseline/gov/fees/<body>.yaml`,
   with a year before `in_force` and, for a row limited to some nations, a firm
   outside them.
5. Record the row and its source in the build ledger.

The engine is in `policyengine_uk/fee_table`. It uses policyengine-core only;
`policyengine_uk/variables/gov/fees/fee_table.py` gives it the UK's entity,
regions and totals.
