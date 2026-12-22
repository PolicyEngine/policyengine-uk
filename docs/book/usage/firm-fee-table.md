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
