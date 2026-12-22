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
backdated amount. A fee that stands until it is amended stays in force. A
charge set by an order for named periods holds one assessment a model year
and is switched off from the first model year no order covers; see the
training levies below.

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
| `citb.levy` | Construction Industry Training Board | variable (`firm_citb_levy`) | `firm_citb_paye_payroll`, `firm_citb_cis_net_payments`, `firm_citb_in_scope` | GB | model year 2021 to 2028 | SI 2021/421, SI 2022/492, SI 2025/525, SI 2026/349 |
| `ecitb.site_levy` | Engineering Construction Industry Training Board | rate | input: the site base | GB | model year 2022 to 2028 | SI 2020/972, SI 2023/847, SI 2026/859 |
| `ecitb.off_site_levy` | Engineering Construction Industry Training Board | rate | input: the off-site base | GB | model year 2022 to 2028 | SI 2020/972, SI 2023/847, SI 2026/859 |
| `citb_ni.levy` | Construction Industry Training Board Northern Ireland | rate | input: relevant earnings | Northern Ireland | model year 2021 to 2026 | SR 2021/210 to SR 2026/137 |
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
  and Northern Ireland inputs are the base-period amounts. A model year no
  Order covers gives 0: CITB and ECITB from 2029, and the Northern Ireland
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
