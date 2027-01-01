# Property wealth components and UK land

The model derives worldwide gross property wealth from six household stock
inputs. Together they can hold the seven gross-property terms of the Wealth
and Assets Survey (WAS) round 8. A dataset supplies the inputs it can
identify, and the rest stay at zero.

## Source and input contract

| WAS round-8 source | Saved household input | Coverage |
| --- | --- | --- |
| `DVhValueR8` | `main_residence_value` | Main residence |
| `DVHseValR8_sum` | `other_residential_property_value` | Second UK homes, including holiday homes and time-shares |
| `DVBltValR8_sum` | `other_residential_property_value` | UK residential property let for profit, added to second homes |
| `DVBlDValR8_sum` | `non_residential_property_value` | Other UK buildings |
| `DVLUKValR8_sum` | `owned_land` | Direct UK land-only holdings |
| `DVLOSValR8_sum` | `overseas_property_value` | Overseas land and property, including time-shares |
| `DVOprValR8_sum` | `other_property_value` | Other real estate with unspecified geography and property type |

The data producer combines second homes and buy-to-let before exporting
`other_residential_property_value`. The associated
`other_residential_property_secured_debt` likewise combines their identified
secured debt.

A producer can also export the buy-to-let part alone as
`buy_to_let_property_value`, for analysis that needs the let share of
residential property. No formula reads it. It is not an input to add to an
aggregate, benefit-capital list or purchase calculation:
`other_residential_property_value` already includes it, so adding it would
count let property twice. Its value should not exceed
`other_residential_property_value`; the model does not check this.

`additional_home_value` and `additional_home_country` describe one second home
or let home for the High Value Council Tax Surcharge, which charges each home on
its own band and only in England. `other_residential_property_value` cannot
supply this: it can add several properties together, and it does not say where
they are. No other result reads the two inputs. The household's share of the
home also belongs in `other_residential_property_value`; the model does not
check this. The value is the whole home's, so it can exceed that total where the
home is jointly owned.

The [WAS round-8 derived-variable specification](https://doc.ukdataservice.ac.uk/doc/7215/mrdoc/excel/7215_property_dv_spec_r8.xlsx),
worksheet `DV_Spec_Property_R8`, defines `DVPropertyR8` as the sum of all
seven source terms. This is gross property value. The separate `HpropWR8`
measure deducts mortgage liabilities. The model's gross wealth aggregates
retain this distinction from net benefit-capital valuations.

A data producer should reconcile the seven source terms before it imputes
them, and should not store `property_wealth`. A total and components that are
imputed separately don't add up, so the model derives the total.

## Aggregates and land

The formulas under `policyengine_uk/variables/household/wealth/` implement:

```text
residential_property_value = main_residence_value
                           + other_residential_property_value

property_wealth = residential_property_value
                + non_residential_property_value
                + owned_land
                + overseas_property_value
                + other_property_value

total_wealth = property_wealth + corporate_wealth
             + private_pension_wealth + savings

household_land_value = (residential_property_value
                       + non_residential_property_value
                       + other_property_value) * regional_intensity
                      + owned_land
```

Residential property covers the identified domestic residential categories.
Overseas and other-real-estate aggregates do not identify residential
subcomponents. Direct UK land enters worldwide property wealth once and UK
household land once at its full value. Identified overseas land and buildings
contribute to worldwide wealth and contribute zero to UK household land.
`total_wealth` receives all property categories through `property_wealth`;
adding land, overseas or other property separately would duplicate them.

`household_land_value.py` reads regional intensities, with a dwelling-weighted
fallback for an unknown region. For England and Wales they come from
Microcosm's housing stock table; Scotland and Northern Ireland are placeholders.
`scripts/build_regional_land_shares.py` prints them. Summing the domestic base
directly avoids subtracting components from an already rounded aggregate,
so float32 cancellation cannot reduce land below directly owned UK land.
Unclassified other real
estate uses that regional approximation. Its unknown geography means this
can attribute overseas holdings to UK land. Improved source classification,
or excluding unclassified holdings from the domestic land base, requires a
separate modelling decision.

## Uprating and periods

`overseas_property_value` and `other_property_value` are annual household
stocks, defaulting to zero, with GDP-per-capita uprating. Their variable
definitions use `gov.economic_assumptions.indices.obr.per_capita.gdp` and
their dataset registrations use
`gov.economic_assumptions.yoy_growth.obr.per_capita.gdp` in
`policyengine_uk/data/uprating_indices.yaml`. Both registrations are required:
Core carries situation inputs forward using the variable attribute, while
`policyengine_uk/data/economic_assumptions.py` projects stored dataset inputs
using the YAML map. Stored annual inputs take precedence over formula and
fallback calculations.

Current `main_residence_value` and `other_residential_property_value` use the
model's annual OBR house-price index in both routes, and so do
`buy_to_let_property_value` and `additional_home_value`. Dataset projection moves
all four from the observed year by one cumulative index ratio
(`RESIDENTIAL_PROPERTY_INPUTS` in
`policyengine_uk/data/economic_assumptions.py`), so the buy-to-let part keeps
its share of `other_residential_property_value` and stays within it in every
projected year. Non-residential property
and direct UK land retain GDP-per-capita uprating. The property-component
change preserves these existing choices; the historical specification's
blanket GDP treatment for residential inputs is obsolete. Each projected
year must retain the aggregate identity using the individually uprated
components, rather than grow a saved property total with a single index.
Monthly requests for these stocks retain the full stock amount rather than
one twelfth of the annual amount.

The upstream regional house-price adjustment to main-residence imputation is
separate from the model's projection indexes. Source reconciliation must
precede that adjustment; the other mapped source categories do not acquire
the adjustment through the aggregate.

## Benefit-capital routing

Countable capital reads configured sources, rather than `property_wealth`.
The new overseas and other-property inputs enter each affected programme's
capital calculation once and receive the existing real-property
sale-expense treatment. The shared `policyengine_uk/utils/capital_valuation.py` helper
deducts source-specific sale expenses before mapped secured debt, with the
existing zero floor for secured-property categories. A source appearing only
in a sale-expense list does not become countable capital.

Capital parameters are under these paths relative to
`policyengine_uk/parameters/`:

| Programme | Capital directory |
| --- | --- |
| Universal Credit | `gov/dwp/universal_credit/means_test/capital/` |
| Housing Benefit | `gov/dwp/housing_benefit/means_test/capital/` |
| Income Support | `gov/dwp/income_support/means_test/capital/` |
| Income-based JSA | `gov/dwp/JSA/income/capital/` |
| Income-related ESA | `gov/dwp/ESA/income/capital/` |
| Pension Credit | `gov/dwp/pension_credit/income/capital/` |
| Council Tax Reduction | `gov/local_authorities/council_tax_reduction/capital/` |

Universal Credit keeps financial `sources.yaml` separate from
`property_sources.yaml` and `uc_property_capital`. Its existing domestic
property valuation variables remain in that property pool, independent of
financial `benunit_reported_capital` observations. The new overseas and
unclassified other-property categories follow the same route through
`uc_overseas_property_capital` and `uc_other_property_capital`, which deduct
sale expenses once before `uc_property_capital` allocates their net values.
They are absent from the financial and financial sale-expense source lists.
A financial-only report leaves all separately valued property counted.
A complete `uc_reported_capital` override replaces the ordinary assessment
before the existing company-capital substitution. All countable property
shares remain allocated across all claimant/partner adults, with
complete-override units consuming their shares rather than redistributing
them. Under regulations 46 and 49, `uc_owned_land_capital` counts direct UK
land once in this property pool. It deducts 10% for sale expenses, then
`owned_land_secured_debt`, with a zero floor. Leave the main home and land
used for the claimant's trade out of `owned_land` for UC. The model cannot
identify these Schedule 10 disregards within a reported land total.

Pension Credit retains its source lists and pension-age-adult allocation.
Its assessment combines a financial-only benefit-unit report with separately
valued land and property before final rounding. Its independent complete
override, `pension_credit_reported_capital`, defaults to -1; an explicitly
supplied nonnegative override still replaces the whole total. Combining the
financial report and property directly in the assessment avoids an intermediate
rounded aggregate that could reduce counted property for large values.
Housing Benefit's savings-credit-only route inherits that corrected total.
If a dataset stores a financial-only survey total in
`pension_credit_reported_capital` rather than in `benunit_reported_capital`,
the formula treats that total as a complete override and counts none of the
household's land or property for that unit. The data producer must move such a
total to `benunit_reported_capital` before the formula can count the property.
Housing Benefit adds each family's share of net property to its financial
capital. All claimants and partners share property. Only those in families
without a financial record share the remaining savings, in the year the record
was entered for. Each family's
`benunit_reported_capital` reduces the pool by its excess over that family's
counted ISAs. A nonnegative `housing_benefit_reported_capital` replaces that
family's whole assessment without changing this allocation. Savings Credit
alone and passports take precedence.
Income Support, income-based JSA and income-related ESA do not replace their
source pools with a financial-only report, so their existing routing is
retained. Each of the six programmes' capital sources
names `share_like_capital`'s two parts,
`share_like_capital_with_sale_expenses` and
`share_like_capital_without_sale_expenses`, which split its component-aware
financial fallback, so the new property sources do not restore
`corporate_wealth` lists or add the underlying share components twice. Each
programme's sale-expense list names the part with sale expenses and not the
part without, so unit and investment trusts and stocks and shares ISAs that a
dataset itemises count at full value, while a `corporate_wealth` the dataset
does not itemise stays in the part with sale expenses. Main residence and the
separately identified private-pension input remain excluded from countable
sources.

These broad asset categories do not identify every statutory disregard or
individual's beneficial ownership. Their allocation is a model assumption,
not an observation of legal ownership or a determination that every holding
is countable. No new secured-debt inputs are exported for overseas or other
real estate, so the mapping cannot identify or deduct debt on those holdings.
Legacy financial aggregates may also contain pension wealth that cannot be
separately identified. Gross worldwide wealth remains distinct from these
limited net capital proxies.

UC unearned income continues to use its claimant unearned-income source
list. Actual interest, dividends and rent are excluded at every capital
level; countable capital affects tariff income. There is no historical
property-income gate to extend.

## Purchases and downstream consumers

Current main uses explicit transaction inputs for
`additional_residential_property_purchased` and
`non_residential_property_purchased`. Holding other-residential or
non-residential stock does not automatically create a purchase when
`property_purchased` is true. This supersedes the historical stock-based
purchase proxy described in the original companion specification. A domestic
additional-dwelling transaction is supplied once, including a buy-to-let
purchase; overseas and unclassified other-property stocks create no UK SDLT
transaction. `main_residential_property_purchased` retains its existing
main-residence-value calculation.

The current consumer paths below replace historical wheel file-and-line
citations. Paths are relative to `policyengine_uk/variables/`.

| Consumer | Current path and dependency |
| --- | --- |
| Residential and worldwide property | `household/wealth/residential_property_value.py` and `property_wealth.py` use the component identities above |
| Total wealth and wealth deciles | `household/wealth/total_wealth.py` includes property once; `household_wealth_decile.py` reads total wealth with person-weighted household weights |
| Wealth taxes | `contrib/ubi_center/wealth_tax.py` reads `net_wealth`, which deducts mortgage, consumer and student-loan debt from total wealth; `contrib/cec/non_primary_residence_wealth_tax.py` subtracts main residence from gross total wealth |
| UK land and LVT | `household/wealth/household_land_value.py` estimates domestic household land; `land_value.py` adds corporate land; `contrib/ubi_center/land_value_tax.py` applies the configured combined, household and corporate rates |
| Domestic property purchases | `household/consumption/main_residential_property_purchased.py`, `additional_residential_property_purchased.py` and `non_residential_property_purchased.py` retain their separate transaction routing |
| SDLT | `gov/hmrc/sdlt_on_residential_property_transactions.py` and `sdlt_on_non_residential_property_transactions.py` read transactions; `stamp_duty_land_tax.py` aggregates liabilities and `expected_sdlt.py` carries the household liability |
| Annualised main residence SDLT | `gov/hmrc/annualised_main_residence_sdlt.py` weights the charges on `main_residence_value` by `main_residence_purchase_probability` and `main_residence_first_purchase_share`. Both inputs default to zero. This estimate is independent of the purchase flags and is excluded from tax totals. |
| High Value Council Tax Surcharge | `gov/hmrc/high_value_council_tax_surcharge_liability.py` reads main residence and ownership tenure directly, and adds `high_value_council_tax_surcharge_additional_home.py`, which reads `additional_home_value` and `additional_home_country`; `high_value_council_tax_surcharge_deferral_eligible.py` counts savings, investments, land and other property in the deferral's savings test |
| Benefit capital | `gov/dwp/universal_credit/uc_assessable_capital.py` and `uc_property_capital.py`; the assessable-capital variables for Housing Benefit, Pension Credit, Income Support, JSA and ESA use the configured programme sources; `gov/local_authorities/council_tax_reduction/council_tax_reduction_assessable_capital.py` uses the Secretary of State's Universal Credit or Pension Credit assessment where the schemes require it, and otherwise values the household's savings, land and property from the council tax reduction capital sources |
| UC unearned income | `gov/dwp/universal_credit/income/uc_unearned_income.py` reads configured claimant income sources, without a property-income gate |

Changing the aggregate alone does not directly change benefit capital,
purchase transactions or the high-value surcharge at fixed inputs and
weights. Completing the missing components and their routing can change
capital; subsequent recalibration can also change weighted outputs.

## Datasets and validation

Overseas and unclassified other property default to zero. Even when both
are absent, positive net UK land increases ordinary UC capital and flows
through to Council Tax Reduction where the scheme uses the UC assessment.
Property and total wealth include the gross value of `owned_land`.

A stored `property_wealth` overrides the formula, and no formula can repair
it. Household land reads the component inputs directly, so a stored total
doesn't change it.

- **Microcosm** leaves `property_wealth` out of its release
  ([microcosm#1145](https://github.com/PolicyEngine/microcosm/pull/1145)),
  and its `pension_credit_reported_capital` already includes a share of the
  household's property. Its internal `other_property_value` is the WAS total
  less the domestic components, so it also holds overseas property. Microcosm
  must separate `overseas_property_value` from it before it exports either
  one. Otherwise the land formula would count land under homes abroad.
- **policyengine-uk-data 1.58.1** stores a `property_wealth` that it imputed
  separately from the components, and a financial-only total in
  `pension_credit_reported_capital`. Its household land changes with this
  formula, and Pension Credit still counts no property for the benefit units
  that carry the total.

The tests use synthetic households. They cover each component alone and
together, the aggregate identities, land accounting, household land value
tax, monthly stocks, uprating, benefit valuation and transaction routing.
They don't check any survey's totals.
