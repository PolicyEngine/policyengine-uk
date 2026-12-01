# Model baseline

```{note}
PolicyEngine UK models the UK tax and benefit system as of 2025, incorporating major reforms from 2020-2025. This page documents the key policy changes by year, working backwards from 2025, showing how each reform is implemented in the codebase.
```

## Announced policy to 2030-31

### Budget 2025 threshold freezes

Budget 2025 keeps the income tax personal allowance and basic rate limit, and the equivalent National Insurance thresholds, at their current levels until April 2031. Finance Act 2021 s.5, as amended by Finance Act 2023 s.5 and Finance Act 2026 s.10, fixes the [personal allowance](https://github.com/PolicyEngine/policyengine-uk/blob/main/policyengine_uk/parameters/gov/hmrc/income_tax/allowances/personal_allowance/amount.yaml) at £12,570 and the [basic rate limit](https://github.com/PolicyEngine/policyengine-uk/blob/main/policyengine_uk/parameters/gov/hmrc/income_tax/rates/uk.yaml) at £37,700 for 2022-23 to 2030-31. The model holds the [primary threshold](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/thresholds/primary_threshold.yaml) and [lower profits limit](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_4/thresholds/lower_profits_limit.yaml) at £12,570, the [upper earnings limit](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/thresholds/upper_earnings_limit.yaml) and [upper profits limit](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_4/thresholds/upper_profits_limit.yaml) at £50,270, and the [secondary threshold](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/thresholds/secondary_threshold.yaml) at £5,000 a year through 2030-31. For Class 1, regulations set only the 2026-27 amounts; the later years are announced policy. The Class 4 limits are standing figures in SSCBA 1992 s.15(3). The [lower earnings limit](https://github.com/PolicyEngine/policyengine-uk/blob/main/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/thresholds/lower_earnings_limit.yaml) is not frozen: it rose with CPI to £129 a week in 2026-27.

From 2031-32 the model indexes these thresholds by September CPI, in [`create_threshold_indexation.py`](https://github.com/PolicyEngine/policyengine-uk/blob/main/policyengine_uk/parameters/gov/hmrc/create_threshold_indexation.py). The personal allowance and basic rate limit follow Income Tax Act 2007 ss.57 and 21 year by year: each rises by the CPI increase to the previous September, with the allowance's increase rounded up to a multiple of £10 and the limit rounded up to a multiple of £100. The government says the National Insurance thresholds will also be uprated by September CPI after 2030-31 (Explanatory Memorandum to SI 2026/231, para 5.1), and it has kept them aligned with income tax through the freeze (HMRC's Budget 2025 policy paper on the threshold freeze; Explanatory Memorandum to SI 2026/231, paras 5.14 and 5.15). The model assumes the alignment continues, round-ups included: the primary threshold and lower profits limit equal the personal allowance, and the upper earnings and profits limits equal the higher rate threshold (the personal allowance plus the basic rate limit). It also assumes the secondary threshold rises by September CPI, unrounded; the Autumn Budget 2024 policy paper says only that it will be increased in line with CPI. None of these National Insurance rules after 2030-31 is law.

## 2025 reforms

### Autumn Budget 2024

The government increased the [employer National Insurance rate from 13.8% to 15%](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/rates/employer.yaml) and reduced the [employer secondary threshold from £9,100 to £5,000 annually](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/thresholds/secondary_threshold.yaml), both taking effect in fiscal year 2025-26.

### Universal Credit rebalancing

Parliament passed legislation to implement Universal Credit rebalancing reforms, with the [rebalancing switch activated in fiscal year 2025-26](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/dwp/universal_credit/rebalancing/active.yaml#L3). The reforms include [graduated standard allowance uplifts](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/dwp/universal_credit/rebalancing/standard_allowance_uplift.yaml) above inflation: 2.3% in 2026-27, 3.1% in 2027-28, 4.0% in 2028-29, and 4.8% in 2029-30. A [new health element of £217.26](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/dwp/universal_credit/rebalancing/new_claimant_health_element.yaml#L3) applies to most new claimants in fiscal year 2026-27, while existing health-element claimants keep the combined value of their standard allowance and health element at least in line with CPI.

### Benefit uprating

Annual benefit uprating applied 4.1% increases to state pensions and 1.7% to working-age benefits, implemented through the [standard uprating mechanism](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/benefit_uprating_cpi.yaml).

## 2024 reforms

### Autumn Statement 2023

The government announced further National Insurance cuts, reducing the [employee main rate from 10% to 8%](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/rates/employee/main.yaml) and the [self-employed Class 4 rate from 9% to 6%](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_4/rates/main.yaml) in fiscal year 2024-25. [Class 2 National Insurance contributions were abolished](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/national_insurance/class_2/flat_rate.yaml#L51-L56) for self-employed people, with the flat rate set to £0 in fiscal year 2024-25.

### Capital gains tax changes (Autumn Budget 2024)

The ordinary capital gains tax rates rise from 10% and 20% to 18% and 24% for disposals from 30 October 2024. For gains from disposals on one date, enter the effective `capital_gains_disposal_date` for the tax year. The model uses it to select the ordinary rates and relief limits, including the ordinary rates on gains above the remaining limits. For annual totals without a date, the model day-weights the ordinary rates in 2024–25 and uses the limits in force on 30 April. [Finance Act 2025 ss. 7 and 10 and Schedule 2](https://www.legislation.gov.uk/ukpga/2025/8/contents/enacted)

Business Asset Disposal Relief (BADR) and Investors' Relief have separate lifetime limits. BADR has a £1 million limit in 2026–27, and the baseline projects the announced £500,000 limit from 6 April 2027. The Investors' Relief limit is £10 million for qualifying disposals through 29 October 2024 and £1 million from 30 October 2024. Enter earlier gains that used each limit in `capital_gains_badr_previously_relieved` and `capital_gains_investors_relief_previously_relieved`. Both default to zero. The relief rate is 10% in 2024–25, 14% from 6 April 2025 and 18% from 6 April 2026. [TCGA 1992 s. 169N](https://www.legislation.gov.uk/ukpga/1992/12/section/169N) · [TCGA 1992 s. 169VK](https://www.legislation.gov.uk/ukpga/1992/12/section/169VK) · [Finance Act 2025 s. 8](https://www.legislation.gov.uk/ukpga/2025/8/section/8/enacted) · [Finance Act 2025 s. 9](https://www.legislation.gov.uk/ukpga/2025/8/section/9/enacted) · [HMRC's BADR announcement](https://www.gov.uk/government/publications/capital-gains-tax-reduction-in-the-business-asset-disposal-relief-lifetime-limit/capital-gains-tax-new-business-asset-disposal-relief-lifetime-limit)

Enter combined qualifying gains in `capital_gains_badr` and set `capital_gains_investors_relief_share` to the Investors' Relief share. An omitted share treats all combined qualifying gains as BADR. Existing Investors' Relief inputs must supply 1 for Investors' Relief only or the actual proportion for mixed gains. From 2027–28, omission applies the forecast £500,000 BADR limit.

Carried-interest gains within CGT have a 32% rate in 2025–26. From 6 April 2026 the law treats carried interest as trading profits subject to Income Tax and Class 4 National Insurance. The model uses a 32% proxy on the `capital_gains_carried_interest` component from that date. [Finance Act 2025 s. 12](https://www.legislation.gov.uk/ukpga/2025/8/section/12/enacted) · [Finance Act 2026 s. 58](https://www.legislation.gov.uk/ukpga/2026/11/section/58/enacted) · [Finance Act 2026 Schedule 11](https://www.legislation.gov.uk/ukpga/2026/11/schedule/11/enacted)

### Spring Budget 2024

The government increased the [child benefit high income tax charge threshold from £50,000 to £60,000](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/income_tax/charges/CB_HITC/phase_out_start.yaml#L4) in fiscal year 2024-25. The [higher rate of capital gains tax on residential property](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/cgt/residential_property/higher_rate.yaml) fell from 28% to 24% for disposals from 6 April 2024 (Finance (No. 2) Act 2024 s. 6); the basic rate stayed at 18%, and neither changed on 30 October 2024. These rates apply to the `capital_gains_residential_property` component of a person's gains.

### Autumn Statement 2023 (Employee NI cut)

An initial National Insurance cut reduced the [employee main rate from 12% to 10%](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/rates/employee/main.yaml) in fiscal year 2024-25.

## 2023 reforms

### Autumn Statement 2022

The government reduced the [additional rate income tax threshold from £150,000 to £125,140](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/income_tax/rates/uk.yaml#L98-L99), taking effect in fiscal year 2023-24. The government also began reducing the [capital gains tax annual exempt amount from £12,300 to £6,000](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/cgt/annual_exempt_amount.yaml#L18-L19) in fiscal year 2023-24, with a further reduction to [£3,000 in fiscal year 2024-25](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/cgt/annual_exempt_amount.yaml#L23-L24).

## 2022 reforms

### Spring Statement 2022

The government announced an increase in the [National Insurance primary threshold from £9,880 to £12,570](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/thresholds/primary_threshold.yaml), aligning it with the personal allowance in fiscal year 2022-23.

### Autumn Budget 2021 (Health and Social Care Levy)

The Health and Social Care Levy Act 2021 raised the [employee main rate from 12% to 13.25%](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/rates/employee/main.yaml) and the [employer rate from 13.8% to 15.05%](https://github.com/PolicyEngine/policyengine-uk/blob/e1601dbe4feb15e71d0d59b7a57f9d860741c068/policyengine_uk/parameters/gov/hmrc/national_insurance/class_1/rates/employer.yaml) for fiscal year 2022-23. The Health and Social Care Levy (Repeal) Act 2022 restored 12% and 13.8% for earnings paid from 6 November 2022. The model reads each fiscal year's rates at 30 April, so 2022-23 carries the levy rates for the whole year ([#1807](https://github.com/PolicyEngine/policyengine-uk/issues/1807)).

### Mini-Budget 2022 (September)

The government announced increases to [stamp duty nil rate thresholds](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/stamp_duty/residential/purchase/main/subsequent.yaml), raising the main threshold from £125,000 to £250,000 and the first-time buyer threshold to £425,000.

### Cost of living support

The government announced cost of living payments: [£650 for means-tested benefit recipients](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/treasury/cost_of_living_support/means_tested_households/amount.yaml#L3), [£300 for pensioners](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/treasury/cost_of_living_support/pensioners/amount.yaml#L3), and [£150 for disability benefit recipients](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/treasury/cost_of_living_support/disabled/amount.yaml#L3), implemented through dedicated [payment calculation variables](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/variables/gov/treasury/cost_of_living_support/cost_of_living_support_payment.py).

### Energy Price Guarantee

Following the energy crisis, the government introduced an [Energy Price Guarantee capping typical household bills at £2,500](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/ofgem/energy_price_guarantee.yaml) in fiscal year 2022-23.

## 2021 reforms

### Autumn Budget 2021

The government reduced the [Universal Credit taper rate from 63% to 55%](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/dwp/universal_credit/means_test/reduction_rate.yaml#L5) and increased [work allowances by £500 annually](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/dwp/universal_credit/means_test/work_allowance.yaml#L39) in fiscal year 2021-22.

### End of COVID-19 support

The government ended the [Universal Credit £20 weekly uplift](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/dwp/universal_credit/standard_allowance/amount.yaml) in fiscal year 2021-22, with rates reducing from the elevated 2020-21 levels.

### Stamp duty holiday extension

The government extended the stamp duty holiday with [phased withdrawal of the nil rate increases](https://www.legislation.gov.uk/ukpga/2021/26/section/87/enacted) during fiscal year 2021-22.

## 2020 reforms

### Summer Economic Update (July 2020)

The government introduced a [stamp duty holiday with nil rates up to £500,000](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/hmrc/stamp_duty/residential/purchase/main/subsequent.yaml#L26) in fiscal year 2020-21 to support the housing market.

### COVID-19 response (March 2020)

Emergency measures included a [£20 weekly increase to Universal Credit standard allowances](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/parameters/gov/dwp/universal_credit/standard_allowance/amount.yaml#L8) and other working-age benefits in fiscal year 2020-21.

## Current baseline (2025)

```{important}
The model baseline includes all reforms above, incorporating the current UK tax and benefit system parameters.
```

Key features:
- **Income tax**: 20%/40%/45% rates with personal allowance of £12,570 and higher rate threshold of £50,270
- **National Insurance**: 8% employee rate, 15% employer rate, 6% self-employed rate
- **Capital gains tax** uses 18% and 24% main and residential rates with a £3,000 annual exempt amount. Business Asset Disposal Relief and Investors' Relief have separate lifetime limits and share the 14% rate in 2025–26 and 18% rate from 6 April 2026. Carried-interest gains within CGT face a 32% rate in 2025–26, and the model uses a 32% proxy from 6 April 2026.
- **Universal Credit**: 55% taper rate with rebalancing reforms active
- **Benefits**: Standard uprating with targeted cost of living support for 2022

## What is not modelled

```{warning}
The model does not include several announced reforms and tax policies that are either modelled as scenarios or not implemented.
```

Notable exclusions:
- **PIP reform announced in Autumn Statement 2023**: The government announced reforms to Personal Independence Payment assessments and eligibility criteria, phasing out 25% of claimants between 2025-29. These reforms are [defined as a scenario](https://github.com/PolicyEngine/policyengine-uk/blob/2da212abcf2086337fc088a4a1236f4ae7b6af63/policyengine_uk/scenarios/pip_reform.py) but not included in the baseline model
- **Non-domiciled taxation changes**: Remittance basis abolition and four-year exemption regime from fiscal year 2025-26 are not modelled
- **Non-UK resident stamp duty surcharge**: 2% additional rate from fiscal year 2021-22 is not modelled
- **Some devolved tax policies**: Beyond property transaction taxes, other devolved policies may have limited coverage

All parameter values include references to primary legislation and can be found in the [PolicyEngine UK parameters directory](https://github.com/PolicyEngine/policyengine-uk/tree/master/policyengine_uk/parameters).

## Parameter cache ownership

The UK tax-benefit system initializes Core state and installs parameter trees through Core's public operations. The existing `reset_parameter_caches()` method clears dated views on the system, the root and descendant parameter nodes without replacing the live tree or its leaves. Parameter processing retains its statutory timelines, baseline, structural reform nodes and rollback behavior; this change does not alter policy values or reform timing.

The selected operations are available at the existing Core minimum version, 3.32.27, and in the locked 3.33.2 release, so this parameter-only migration does not change the dependency or lockfile. It implements part of [issue #2175](https://github.com/PolicyEngine/policyengine-uk/issues/2175). Supplied-input tracking, model-value provenance and clone, deletion and rebuild compatibility remain separate work. Those compatibility paths are retained, including the distinction between an amount supplied by a user and one stored by the model.
