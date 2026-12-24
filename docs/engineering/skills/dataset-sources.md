# Dataset Sources

Use this skill when changing simulation dataset loading, default datasets, H5
inputs, or interactions with upstream dataset materializers.

## Supported Source Shapes

`policyengine_uk.Simulation` and `Microsimulation` support several data inputs:

- explicit situations for single-household calculator-style simulations;
- pandas DataFrames;
- `policyengine_core.data.Dataset` instances;
- UK single-year and multi-year dataset schema objects;
- Hugging Face dataset URLs using `hf://...`;
- Google Cloud Storage dataset URLs using `gs://...`, with an optional
  `@generation-or-version` suffix;
- local H5 file paths.

Do not treat every string as a remote URL. Local file paths are valid dataset
sources when an upstream package has downloaded or materialized a remote dataset
to disk.

## Input-frame source year

A frame exported by a data-built simulation declares its source year as the
integer `frame.attrs["policyengine_uk.data_year"]`. The loader uses that
declaration to keep earlier supplied inputs from changing the dataset's origin.
Those earlier values and identifiers remain supplied inputs, replayed in the
frame's column order; later dataset years remain materialized. An explicit
declaration must be an integer from 1 through 9999, excluding booleans.

pandas copies `attrs` to column selections, so a declaration can outlive the
declared year's columns. When the frame has recognized whole-year inputs for
later years but none for the declared year, use the first of those later years
and warn. An empty first year would make the reported State Pension zero.
Identifier-only frames, and frames whose only inputs come before the declared
year, keep the declared year.

For an annual variable given only for whole years, replay just the years before
the source year. Setting its later years again from the frame would undo what
the dataset load did to them, such as the freeze under
`no_economic_assumptions`.

Gate automatic export on the population's `built_from_data` provenance, not on
the presence of an internal dataset object. UK situations hold internal
single-year snapshots, and a dataset clone rebuilt through
`build_from_situation` is a situation. Neither gains an observed source year.

Keep the per-year ISA contract for replay-only earlier years, including its
normalized representation and original projection. Every materialized year,
including an explicitly declared anchor with no annual data, must satisfy the
existing contract-coverage rules. Earlier data must not be relabelled as
unnormalized gross interest or lose its projection origin on a later export.

Unmarked frames retain the existing earliest-whole-year inference. After
validation and dataset construction succeed, warn with a standard `UserWarning`
if recognized nonidentifier inputs span multiple whole calendar years. Report
the earliest and latest input years, the inferred earliest year, and the remedy
of restoring a known `policyengine_uk.data_year` attribute. This notice does not
recover provenance or change any values. Marked frames and frames without that
annual span stay quiet; identifier, monthly and unknown-column years do not
make the frame ambiguous for this notice.

This metadata contract does not add an H5 schema or infer lost provenance from cash
amounts, identifiers, filenames or model versions. External writers that drop
DataFrame attributes, including CSV writers, must preserve and restore the
source-year, ISA-income and savings-projection declarations themselves.

## Remote Datasets

UK directly supports `hf://` dataset URLs through the PolicyEngine Core
Hugging Face download path. Core's `parse_hf_url` reads them as
`hf://owner/repo/path/to/file.h5[@revision]`: the first two parts name the
repository, and the rest, folders included, is the file's path in it. Core
downloads from Hugging Face model repositories only, so UK refuses
`hf://datasets/...` URLs; download such a file first and pass its local path.
UK also refuses a URL that names no file after the repository: fewer than
three parts, an empty path, or a path ending in `/`.
It also supports `gs://` URLs by resolving the
requested object or version through Google Cloud Storage, downloading it into a
generation-keyed local cache, and then loading the resulting H5 file. Google
Cloud Storage sources require the `google-cloud-storage` package and application
default credentials.

Other remote schemes should be materialized before being passed into UK unless
UK adds explicit support for them. An upstream caller can resolve a remote
reference and pass the resulting local H5 path into `policyengine_uk`.

When debugging dataset failures, distinguish these stages:

1. a manifest or caller chooses the dataset reference;
2. the UK simulation dispatches `hf://` and `gs://` references to their
   respective download paths, while other callers may provide a local file;
3. UK loads the resulting H5 file and validates whether it is a single-year,
   multi-year, or core dataset file.

Errors at those stages require different fixes.

## ISA income input contracts

Calculator situations use additive savings inputs: `savings_interest_income`
is ordinary interest, while `tax_free_savings_income` is a separate cash-income
component. Its default is `individual_savings_account_interest_income`; an
explicit aggregate override, including zero, remains authoritative.

Existing unmarked datasets use the legacy contract: their savings-interest
column already includes the tax-free component. UK loads those records as
signed ordinary interest `N = G - T`, preserving explicit ISA and aggregate
inputs. There is no floor: `G < T` remains an override whose taxable result is
`max(0, N + other_investment_income)`, exactly as before. The adapter does not
infer an ISA amount from a tax-free aggregate.

`UKSingleYearDataset` accepts an optional `isa_income_contract` argument and
exposes a detached dictionary with exactly these fields:

```json
{"version": 1, "representation": "additive", "projection": "additive"}
```

The other valid pairs are `legacy_gross`/`legacy_gross` for raw legacy data
and `additive`/`legacy_gross` for normalized legacy data. Representation and
projection origin are separate: legacy projection grows the original gross
amount before subtracting the effective exemption. It must not grow the
already-normalized ordinary amount instead. New additive dataset projections
grow ISA interest alongside ordinary interest by the dataset's savings income
projection rule (see "Savings income projection" below); outside the stored
horizon new inputs use their variable's own index.
Legacy-origin fallback retains the old gross-index calculation and unindexed
ISA carry-over, while explicit inputs and applicable ISA detail formulas take
priority. Legacy files containing only an aggregate exemption still have that
old exemption treatment; no ISA detail is invented during migration.

DataFrames carry this declaration in
`frame.attrs["policyengine_uk.isa_income_contract"]`. H5 files store UTF-8 JSON
under the same namespaced **root attribute**, never as an extra table or model
variable. Multi-year datasets and input-frame exports use per-year envelopes:

```json
{"version": 1, "years": {"2025": {"version": 1, "representation": "additive", "projection": "legacy_gross"}}}
```

A uniform single contract is also accepted when importing multiple years.
Every materialized year must be covered. Unknown versions, malformed metadata
and conflicting explicit object/file declarations fail with an `ISA income
contract` error. Omitted metadata means legacy data; the presence or relative
size of financial columns never chooses the representation.

UK copy, clone, household extraction, `from_simulation`, input-frame export and
single-/multi-year H5 round trips retain the projection origin and mark
normalized values as additive so they cannot be subtracted twice. Core Dataset
objects can carry the same `isa_income_contract` attribute; UK reads H5 root
metadata before Core's value loader discards it. External writers which
discard H5 attributes must explicitly preserve this declaration before their
output can be reloaded safely. Test routing and migration on synthetic frames
and small H5 fixtures, without downloading private datasets.

## Savings income projection

A dataset's savings income is fitted to targets that its builder moved to the
dataset year and later along some growth path, so dataset projection must grow
it along the same path. The dataset declares the path as a plain string in the
H5 root attribute `policyengine_uk.savings_income_projection`
(`data/savings_income_projection.py`):

- `gdp_per_head`: GDP per capita in every year. Datasets without the attribute
  get this rule, which is how savings income was projected before.
- `obr_savings_income_2022_2025`: the OBR's savings income per person from
  2022 to 2025 and GDP per capita in other years.

`growth_rate` in `data/economic_assumptions.py` applies the rule to
`savings_interest_income`, `non_cash_isa_cash_interest`,
`other_investment_income`, gross interest under the legacy contract and ISA
interest under the additive contract. `UKSingleYearDataset` takes
`savings_income_projection` and refuses a value that contradicts its file.
Multi-year datasets hold one rule for every year and refuse mixed rules.
Copies, filtered households, simulation exports and input frames
(`frame.attrs["policyengine_uk.savings_income_projection"]`) keep the rule. A
rule's name fixes its years, so a later window needs a new rule.

## Apprenticeship status and tenure

Dataset producers should export `is_apprentice` and
`is_in_first_year_of_apprenticeship` as separate annual person columns.
Apprentice status alone cannot establish entitlement to the apprentice
minimum wage at age 19 or over. The first-year column records the first
12 months of the current apprenticeship employment, including any period
covered by statutory continuity; it is not an academic-year flag. See the
[calculator input contract](../../book/usage/simulations.md#apprenticeship-inputs).

An absent first-year column uses the variable's `False` default. This can
change minimum-wage and dependent childcare income-condition results for
existing data whose `is_apprentice` flag is true at age 19 or over. It does
not change the existing under-25 apprentice employer National Insurance
relief. A missing column is not evidence that every apprentice is in a
later year.

The producer work in [Microcosm PR #1373](https://github.com/PolicyEngine/microcosm/pull/1373)
must supply an explicit first-year classification alongside apprentice
status before that status can also identify older apprentices who receive
the lower minimum wage. This UK change supplies no first-year imputation,
prevalence estimate or migration of existing releases. Projection does not
advance apprenticeship tenure, so a producer or caller must supply changed
classifications for later years rather than rely on a carried input to
expire automatically.

## ISA balances and subscriptions

Producers can export per-person `cash_isa_balance` and
`stocks_and_shares_isa_balance`. The household `cash_isa` and
`stocks_and_shares_isa` sum them, but a stored household column takes
precedence, so existing datasets that store only the household totals keep
them in every year. `uprating_indices.yaml` projects them with `savings` and
`corporate_wealth` through the years the dataset projection covers. In each
year a data source holds no total for, the simulation grows the latest
earlier stored total by the index its person balances declare
(`STORED_HOUSEHOLD_TOTALS` in `data/economic_assumptions.py`, which also covers
`household_lifetime_isa_balance`, with the person balance each total sums).
Person balances that the data hold for a later year than the total replace it
with their sum, and so does any reform that changes what a total sums or
stops one of its person balances reading its inputs. A situation differs: a
household total given in one applies only to its own year. An input frame is
data, so a situation reloaded from its input frame grows such a total in
later years. A producer that exports the person balances should either stop
exporting the household totals or keep them equal to the sums; the model does
not reconcile the two.

`cash_isa_subscriptions` and `stocks_and_shares_isa_subscriptions` are
annual person flows, summed over all of a person's accounts of each type, that
count towards the ISA subscription limits, with `lifetime_isa_payments` for
Lifetime ISAs. Projection carries them flat, because growing them would put
people who pay in exactly the annual limit above it in the baseline. Nominal
subscriptions grow, so flat amounts understate how much a lowered limit leaves
out in later years; a producer can grow them itself and cap each person at the
limit in force. The model does not cap them at the limits: a producer should
export subscriptions as observed, so a reform that lowers a limit shows what
it leaves out. Observed subscriptions stay within the £20,000 annual
limit, which the three inputs share, so an imputation should draw them
jointly. Drawn separately, for example from tables that leave Lifetime ISAs
out, they can sum above the limit and put people above it in the baseline,
where `isa_subscriptions_above_limit` should be zero. Absent columns default
to zero, so a change to an ISA limit changes nothing on such data.
[Microcosm issue 1415](https://github.com/PolicyEngine/microcosm/issues/1415)
covers imputing the subscriptions and balances.

## Main-home land component

A dataset may store two annual household columns: `main_residence_land_value`
as a float64 GBP stock and `main_residence_land_value_supplied` as a Boolean.
The value is land already included in `main_residence_value`, not an additional
asset. Producers supply a nonnegative amount and a `True` flag for each covered
household, including a covered zero. An uncovered household has value zero and
flag `False`. Absent columns use those zero/`False` defaults. The flag is
authoritative: an absent or false flag keeps the existing regional estimate
even beside a positive value. No negative missing marker is needed.

This paired contract supports partial coverage without imputing households
from `local_authority`, whose engine default is Maidstone.
`household_land_value` retains its regional and saved-residential-aggregate
fallback where the flag is false. Other property components retain regional
intensity, and directly owned domestic land continues to count in full.

The dataset projector uses the same cumulative house-price-index ratio and
storage precision as `main_residence_value`, holding the supplied land share
constant. Beyond the materialized horizon the variable's house-price index
continues that projection. This does not recalculate a residual land share
when house prices and rebuild costs grow differently. The Boolean flag carries
forward without uprating; producers supply later coverage changes explicitly.
The component adds nothing to property wealth, total wealth or means-test
capital sources.

## Defaults

`policyengine_uk` does not silently choose a default dataset when no situation is
provided. Callers must pass `dataset=...` or opt into a default through the
configured environment variable.

Keep default dataset behavior explicit so calculator-style simulations,
microsimulations, and API workers do not accidentally diverge.

## Energy price declarations

Unlabelled dataset energy spending stays flat through the projection horizon.
Do not infer its price year from the dataset year, filename, URL or file format.
Legacy builds can hold FY2026-27 energy prices in a dataset labelled 2024.

An explicit declaration opts only `domestic_energy_consumption`,
`electricity_consumption` and `gas_consumption` into the household energy
price indices, `gov.economic_assumptions.energy_prices`: ONS CPI electricity
and gas prices to the latest outturn, then the OBR's utilities forecast,
holding VAT at the rate the inputs assume. Other generic
uprating exclusions do not join this declaration or its reset group. For an
input whose producer receipt declares calendar-2024 prices, a caller can label
a local UK single-year H5 before constructing a simulation:

```python
from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset

dataset = UKSingleYearDataset(
    file_path="verified-input.h5",
    energy_price_basis={"period_type": "calendar_year", "period_value": 2024},
)
simulation = Microsimulation(dataset=dataset)
```

Use `fiscal_year` with the starting year when the receipt describes a UK
financial year. Both keys are required. The year must be an integer from 1
through 9999; malformed or conflicting caller/file declarations raise a clear
error. A caller's `None` leaves an existing file declaration intact.

The period kind selects the index: a `calendar_year` basis reads the January to
December level of its year, a `fiscal_year` basis the April to March level
starting in its year. The target is always the fiscal year level, since model
year Y is fiscal year Y–(Y+1). Projection multiplies the supplied amount by
`I[target year] / I[price year]`, holding consumption fixed. The economic
assumptions
[README](../../../policyengine_uk/parameters/gov/economic_assumptions/README.md#household-energy-prices)
describes the indices, their sources and the VAT adjustment.
The original observation remains unchanged; a projected child's declaration
records its effective fiscal-year price basis so later extension does not apply
the original ratio twice.

When a declaration projects stored energy inputs, both January 1 dates must
fall on or after the selected index's first stated value (1 January 2015). An
earlier basis or target raises a clear error rather than using Core's backward
first-value fallback. An index with no values also raises an error for that
projection. Unlabelled
observations and declarations with no relevant stored inputs retain their
existing behaviour without requiring index history.

Single-year H5 files store a JSON declaration in the root attribute
`energy_price_basis`. Multi-year files store it on each `/time_period/<year>`
group. Copy, save/load and filtering preserve the declaration. A Core Dataset
can declare the same named field or H5 attribute before UK conversion. HF/GCS
materializers retain the existing local-file routing. External multi-year
amounts and DataFrame inputs remain authoritative when loaded.

Disabling economic assumptions resets energy amounts and their declaration as
one group. A base year that supplies every stored later energy column replaces
those amounts and their declaration. With no overlapping base energy, later
amounts and metadata stay intact. A partial overlap resets shared columns only
when both declarations match exactly; otherwise the entire later energy group
and its declaration remain authoritative. Missing columns are never created.

Existing metadata-free private Microcosm releases stay flat under this
compatibility rule. They require an explicit caller migration based on a
verified receipt, or a producer release that exports the canonical declaration
matching that receipt. The producer must carry both period kind and year into
the H5 artifact; this consumer change does not retrofit that metadata or verify
the released private file.

## Bereavement-benefit split

Bereavement Support Payment rates remain unchanged under the
[2026 up-rating order, article 19](https://www.legislation.gov.uk/uksi/2026/148/article/19/made).
Older datasets combine it with CPI-uprated Widowed Parent's Allowance and
War Widow's Pension in `bsp_reported`. They keep CPI projection until the
producer separates those benefits.

Explicitly supplied `widowed_parents_allowance_reported` and
`war_widows_pension_reported` person columns together declare the completed
split used by the merged
[Microcosm PR #1383](https://github.com/PolicyEngine/microcosm/pull/1383),
including when every value in either column is zero. The automatic projector
then holds `bsp_reported` nominally flat; the separate allowance and
war-widow inputs still grow by CPI. Either column alone leaves BSP on the
legacy CPI path. Unclassified off-rate amounts that the producer retains in
`bsp_reported` receive the same nominal treatment. These can include Widowed
Parent's Allowance with an inherited additional pension above its rate;
freezing that CPI-linked component understates it.

Beyond the materialized projection horizon, the model holds BSP flat only
when its latest earlier input has both explicitly stored split inputs for
the same period. A calculated or carried default does not count, nor do
inputs supplied in different periods.
This also preserves the distinction when an external multi-year dataset
changes schema between observations. Supplied annual BSP amounts remain
authoritative. Disabling economic assumptions preserves those amounts when
either observation declares the split, rather than replacing separate BSP
with an older combined report.

UK single-year files, materialized Core datasets and their projected children
preserve both columns. Household situations retain their existing CPI behavior,
even when they supply the separate benefits. The change follows dataset
semantics, without inferring a split from a filename, model version or the
amount received. See [issue #2381](https://github.com/PolicyEngine/policyengine-uk/issues/2381).

## Tests

For dataset source routing, prefer stubbed tests that prove dispatch behavior
without downloading or opening private survey files.

Use real H5 files only when the test specifically needs schema or data behavior.
If the artifact is private, large, or credential-dependent, skip cleanly or keep
the verification outside the ordinary PR test suite.

## Data provenance and benefit take-up

`policyengine_uk.utils.data_source.built_from_data` distinguishes dataset-built
simulations from hand-entered situations, including supported clones, branches
and UK `build_from_situation` rebuilds. Council Tax Reduction and Housing Benefit
use this distinction for their take-up defaults: data-built simulations use
positive reported claims only (d1390 and d1455); situations also use their
per-benefit-unit `claims_all_entitled_benefits` flag. That flag is itself false
for every family on data-built simulations, as it was on main for any dataset
with a reporting family, so Child Tax Credit, Working Tax Credit and Income
Support take-up also follow reported claims there. Explicit inputs override
these defaults, including a future calibrated dataset column (uk-data#448).

Dataset-built `Microsimulation` objects also emit one construction-time
`UserWarning` naming formula-less Boolean `would_claim_*` inputs that default
to `True` and have no genuine supplied input period. The check uses the final
variable registry and readable holder input periods, so formulas, neutralized
definitions, explicit scenario inputs and DataFrame period replays are
respected; calculated caches do not count as supplied inputs. One supplied
period is enough: this is an omission-by-variable diagnostic, not a check of
every year or record or a certification of take-up calibration. It changes no
defaults, inputs or results. Pass `warn_on_missing_takeup_inputs=False` to
`Microsimulation` to suppress it. Plain `Simulation` and situation-built
`Microsimulation` do not emit this diagnostic.

Do not rebuild an existing data-built simulation by calling core's
`SimulationBuilder.build_from_dict` directly. In core 3.33.2 this leaves stale
dataset provenance, which copies inherit. Use UK `build_from_situation` instead.

## Reported Council Tax Reduction projection

Dataset projection grows existing `council_tax_benefit_reported` person inputs
by their household's council tax bill factor, using `person_household_id` to
map the factor. The factor uses each country's council tax uprating series
net of household weight growth. UNKNOWN uses England's series. Reported
reductions therefore retain their share of the bill. Northern Ireland's
factor remains one, so both its supplied bill and reduction stay flat. This
does not classify any Northern Ireland report as domestic rate relief.

The projector requires the reported column in both years and creates no
missing reports. Resetting economic assumptions restores the base reported
amount alongside the bill when both years store it. No generic CPI index is
added, and hand-entered situations retain their existing behavior. Beyond the
materialized projection horizon, Core carries the latest reported reduction
and council tax bill at their last stored cash values.

## Student loan plan projection

Student loan projection preserves each existing holder's recorded non-`NONE`
plan and the repayment amount passed to `uprate_student_loan_plans`. The
enclosing dataset uprating separately grows stored `student_loan_repayments`
with average earnings; preserving an amount in this helper does not hold its
nominal value flat throughout a projection or change reported-versus-modelled
repayment precedence.

The available inputs do not identify the course start, first loan payment,
first April due to repay, or funding agency. Age and current household region
cannot establish those dates or an existing holder's cancellation deadline.
The helper therefore does not relabel or cancel an observed loan from an
assumed course start at 18. It retains recorded Plan 4 and Postgraduate
categories even where present residence differs from the funding nation.
This fallback does not certify that every recorded plan is legally correct.
See the official [plan rules](https://www.gov.uk/repaying-your-student-loan/which-repayment-plan-you-are-on)
and [cancellation rules](https://www.gov.uk/repaying-your-student-loan/when-your-student-loan-gets-written-off-or-cancelled).

Projection holds ages fixed and retains existing holders' base plans across
future cohort boundaries. It leaves the England and Wales Plan 1 to Plan 2
transition at the 2012 intake and the England Plan 2 to Plan 5 transition at
the 2023 intake unimplemented. It can also retain older plans too long.

Vahid Ahmadi's [25 October 2026 review audit](https://github.com/PolicyEngine/policyengine-uk/pull/2650#issuecomment-6396818516)
used `enhanced_frs_2024_25` at revision `2526edbb` and the intake-at-18 proxy.
The audit reported these approximate counts of recorded holders whose proxy
intakes crossed the relevant boundary:

| Recorded plan and funding-region proxy | Boundary | Projection year | Audit count | Recorded-plan denominator |
| --- | --- | --- | --- | --- |
| Plan 2, England | 2023 intake, Plan 5 | 2026 | 0.53 million | 7.14 million Plan 2 holders |
| Plan 2, England | 2023 intake, Plan 5 | 2028 | 1.57 million | 7.14 million Plan 2 holders |
| Plan 2, England | 2023 intake, Plan 5 | 2031 | 2.99 million | 7.14 million Plan 2 holders |
| Plan 1, England and Wales | 2012 intake, Plan 2 | 2025 | None | 1.52 million Plan 1 holders |
| Plan 1, England and Wales | 2012 intake, Plan 2 | 2028 | 0.30 million | 1.52 million Plan 1 holders |
| Plan 1, England and Wales | 2012 intake, Plan 2 | 2031 | 0.68 million | 1.52 million Plan 1 holders |

These are the reviewer's dataset audit counts. This change does not reproduce
that audit or estimate national population accuracy or revenue effects. The
reviewer [accepted documenting the residual gap and tracking the boundary moves
separately](https://github.com/PolicyEngine/policyengine-uk/pull/2650#issuecomment-6397144626).
The intake-at-18 proxy cannot identify mature starters' actual course dates,
and present residence cannot identify their funding agency.

This fallback does not model longitudinal ageing or exact cancellation dates.
A retained Plan 1 at age 65 does not establish that a known pre-2006 loan
remains legally outstanding. Date-aware cohort and write-off work remains open
in [issue #2636](https://github.com/PolicyEngine/policyengine-uk/issues/2636).

The existing new-holder rules remain separate: they use an intake-at-18
approximation, a deterministic draw keyed on `person_id`, and current region
as a funding-nation proxy. These assumptions cannot identify cross-border
movers and are not newly validated by the existing-holder fallback. A single
plan enum also cannot represent simultaneous undergraduate and postgraduate
loans. This change supplies no new date schema, producer migration, Microcosm
remeasurement or population accuracy estimate.

## Guardian's Allowance reporting

Guardian's Allowance requires separate annual Person facts for actual legal
entitlement (`is_entitled_to_guardians_allowance`) and full-rate payable exposure
(`guardians_allowance_full_rate_child_weeks`), or authoritative cash entered as
`guardians_allowance`. Calculated cash is verified for 2024–2026 and belongs to
an entitled holder who is also its recipient. A lawful distinct payee or
exceptional, adjusted or mixed-rate payment needs direct cash; the legal holder
keeps the entitlement fact. Ordinary Core cash inputs override the whole Person
array, including explicit zeros; no sparse reported/calculated merge is added.

Producers must keep that cash disjoint from miscellaneous income or any other
reported component. This model change supplies no automatic subtraction,
private-release migration or imputation. Missing facts use false/zero defaults;
they do not prove legal ineligibility. Projection does not determine later
claim, payability or entitlement changes, and positive computed exposure outside
2024–2026 requires authoritative direct cash until verified coverage is extended.

The [programme page](../../book/programs/gov/hmrc/guardians-allowance.md) states
which source-qualified facts and historical limits callers must establish.
