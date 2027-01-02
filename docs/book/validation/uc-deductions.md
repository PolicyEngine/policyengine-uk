# Universal Credit deductions

```{important}
Per-household deduction statistics are validated against the DWP deductions statistics. **Weighted aggregates are not.** They scale with the model's Universal Credit caseload, which falls short of the administrative count, so headcounts and costs of deduction reforms — including protected-floor reforms — run materially low. Quote the per-household layer; treat aggregates as lower bounds until the caseload gap closes.
```

PolicyEngine UK models the money DWP takes off Universal Credit awards to repay debts: advance repayments, government debt (benefit and tax credit overpayments) and third party deductions such as utility arrears.

The implementation separates **latent demand** from the **statutory cap**. `uc_latent_deduction_rate` assigns deduction demand from the distribution DWP observed in March to May 2025 — the last full months under the 25% cap — and `gov.dwp.universal_credit.deductions.cap` applies the operational cap (40% to October 2019, 30%, 25%, then 15% under the Fair Repayment Rate from 30 April 2025) at runtime. Assigning observed post-cap rates directly would bake the cap into the data and make cap-raising reforms inexpressible.

## Advance repayments under allowance reforms

`uc_advance_repayment_amount` accepts annual cash instalments before the cap,
abolition switch and available-award limits. Set the actual amount when known;
zero explicitly removes the advance estimate. Negative values, including the
default -1, mean no amount was supplied. Each omitted benefit unit uses the
fallback even when other units supply cash. A change to the standard allowance
does not increase this demand. Actual recovery can increase if a higher
allowance releases a binding deduction cap.

For existing latent-rate and type-combination inputs, the fallback keeps the
existing marginal-mean split and converts its advance share using the **same
year's unreformed standard allowance** for the claimant category. The reference
reads the projected baseline parameter tree at 30 April, consistently with
fiscal-year sampling. For example, the 2025 single 25+ allowance of £400.14/month
converts a 10% advance share to £40.014/month. Reforming the allowance to £440
keeps that cash demand unchanged, subject to the current 15% cap and penny floor.
[SI 2013/383 regulation 10](https://www.legislation.gov.uk/uksi/2013/383/regulation/10)
provides for recovery by offset/deduction; it does not set an allowance-indexed
instalment.

The final award and protected-floor allocation continue to consume
`uc_deduction_rate` times the standard allowance. An explicitly supplied rate
retains its existing effect and overrides the rate formula, including its cash
advance calculation. The usual advance, third-party and government abolition
switches retain their existing behavior.

This change isolates allowance reforms within each annual cross-section. The
legacy inputs do not identify the cash-origin year, repayment duration or cohort
schedule. They cannot establish unchanged instalments across projected years or
family-status changes. Supply cash for the relevant years to describe a known
advance schedule.

## Which deductions follow the standard allowance

The model holds advances in cash and every other deduction as a share of the
standard allowance. The rules for the main ones are:

| Deduction | Amount DWP may take each month | When the allowance rises |
|---|---|---|
| Advances | A cash amount agreed when the advance is taken out ([DWP deductions statistics](https://www.gov.uk/government/statistics/universal-credit-quarterly-statistics-29-april-2013-to-12-february-2026/universal-credit-deductions-statistics-march-2025-to-february-2026)), taken off the award under [SI 2013/383 regulation 10](https://www.legislation.gov.uk/uksi/2013/383/regulation/10) | Unchanged |
| Rent and service charge arrears | 10% to 20% of the allowance ([SI 2013/380 Schedule 6](https://www.legislation.gov.uk/uksi/2013/380/schedule/6) paragraph 7(5)). DWP's [own maximum](https://www.gov.uk/government/publications/benefit-and-pension-rates-2025-to-2026/benefit-and-pension-rates-2025-to-2026) was 20% in 2024-25 and 15% in 2025-26 | The limits rise in proportion. The law does not fix the amount between them |
| Arrears of gas or electricity, and of owner-occupiers' housing costs | 5% of the allowance for each (Schedule 6 paragraphs 8(4)(a) and 6(3)) | Rises in proportion |
| Water arrears, eligible loans, integration loans | 5% of the allowance (Schedule 6 paragraphs 9(6)(a) and (7)(a), 11(4) and 12(4)) | Rises in proportion |
| Current gas or electricity use, beside arrears | Up to DWP's estimate of the average monthly cost, and any green deal payment. The supplier must apply, and the claimant must consent unless the application is to reduce the amount. Nothing is taken where the claimant pays another way, such as a prepayment meter (Schedule 6 paragraph 8(4)(b) and (4A)) | Not set by the allowance |
| Current water use, beside arrears | DWP's estimate of the average monthly cost with a meter, the cost for the month without one (Schedule 6 paragraph 9(6)(b) and (7)(b)) | Not set by the allowance |
| Benefit overpayments | Normally at most 15%, 25% or 40% of the allowance, depending on the case ([SI 2013/384 regulation 11(2)](https://www.legislation.gov.uk/uksi/2013/384/regulation/11)). DWP's own maximum was 15% in 2025-26 | The limit rises in proportion |
| Child maintenance | The flat rate and any fee, or £8.40 a week for arrears where no maintenance is currently due ([Schedule 7](https://www.legislation.gov.uk/uksi/2013/380/schedule/7) paragraphs 2(1), 3(1) and 3(1A)); £36.40 a month in [2024-25 and 2025-26](https://www.gov.uk/government/publications/benefit-and-pension-rates-2025-to-2026/benefit-and-pension-rates-2025-to-2026) | Not set by the allowance |

Paragraphs 3 and 4 of Schedule 6 set further limits. The law rounds each month's
percentage to the nearest penny (paragraph 1(2)); the model does so only where it
works out deductions month by month. This includes a calculated part-year
disabled child addition even when the family has no income above the work
allowance. The model sums the monthly awards before debts. An entered
award before the cap or income reduction keeps the yearly calculation. For rent,
service charges and overpayments, the model's constant share is an assumption.

### The part above the cap

`uc_deduction_rate` adds a part on top of the cap, the above-cap excess. It is
the part of the family's latent rate above 25%. The latent rates are drawn from
payments made in March to May 2025, under the 25% cap. DWP's
[statistics](https://www.gov.uk/government/statistics/universal-credit-quarterly-statistics-29-april-2013-to-12-february-2026/universal-credit-deductions-statistics-march-2025-to-february-2026)
say that only last resort deductions can exceed the cap: arrears of rent, service
charges, gas and electricity, and child maintenance. Child maintenance joined
them with the 15% cap, for assessment periods starting on or after 30 April 2025,
which were first paid in June 2025. So the model takes the excess to stand for
rent, service charge and fuel arrears.

The model keeps the excess at the same share of the allowance when a reform
changes the allowance. **This is an assumption, for fuel as well as for rent and
service charges.** The law sets the whole fuel deduction at 5% of the allowance.
It does not set the share left above the cap, which also depends on the family's
other deductions. That share stays the same if every deduction keeps its own share
of the allowance. It also does if the other deductions fill the cap both before
and after the change and the last resort deduction keeps its own share. It moves
if a cash amount, such as an advance, leaves room under the cap.

For example, take a 25% cap, an advance of £92 a month and one fuel debt, and let
the allowance rise from £400 to £440 a month:

| A month | £400 allowance | £440 allowance |
|---|---|---|
| Advance | £92.00 | £92.00 |
| Fuel debt, 5% | £20.00 | £22.00 |
| Both debts | £112.00 | £114.00 |
| 25% cap | £100.00 | £110.00 |
| Above the cap | £12.00 | £4.00 |
| Above the cap in the model, 3% | £12.00 | £13.20 |
| Taken in the model | £112.00 | £123.20 |

The model takes £9.20 a month too much after the rise. (The family is entered
with the £92 advance, an advance and third party combination, and a latent rate
of 28%.) A family's latent rate is one total, so the model can't tell how much of
a fuel or rent deduction is already under the cap.

The model adds the same excess on top of whichever cap is in force. That is an
assumption too: a last resort deduction that fitted under the 25% cap can be above
the 15% cap.

DWP's statistics describe a deduction as money taken off "towards reducing a
debt". They do not say whether payments for current fuel or water use are
counted. [DWP's guidance](https://data.parliament.uk/DepositedPapers/Files/DEP2024-0673/054_Deductions_V17.0.pdf#page=3)
from the time of the 25% cap says that those payments do not count towards the
cap. So if the statistics do count them, part of the excess may be current use.
The model has no separate amount for it.

### Child maintenance

Child maintenance is a
[third party deduction](https://www.gov.uk/guidance/find-out-about-money-taken-off-your-universal-credit-payment),
so in the model it is part of the third party share and rises with the allowance,
although the law sets it as a sum of money. It also stays inside the 15% cap,
although DWP now lets it exceed the cap
([Explanatory Memorandum to SI 2025/387](https://www.legislation.gov.uk/uksi/2025/387/pdfs/uksiem_20250387_en_001.pdf#page=3),
paragraph 5.10). DWP's statistics do not separate child maintenance from other
third party deductions, so the model can't tell which families pay it. DWP put
these deductions at about 50,000 a month under the 25% cap and expected about
60,000 under the 15% cap (paragraphs 5.14 and 5.15).

### Families under the benefit cap

A family whose award the benefit cap already reduces gains nothing from a higher
allowance, because the reduction rises by the same amount
([SI 2013/376 regulation 81](https://www.legislation.gov.uk/uksi/2013/376/regulation/81)).
In the model its deductions can rise, and its payment then falls by as much:

- a deduction held as a share of the allowance rises in proportion;
- where the debts that the 15% cap limits come to more than the cap, more of them
  is repaid, up to the new limit or what they call for, whichever is less.

What the family repays does not change where its only deduction is a cash amount
within the 15% cap, or where the deductions already take all of the award but the
penny a month that must stay payable (Schedule 6 paragraph 3(1)(a)).

## Awards a reform creates

No deduction comes out of an award that a simulation has and its baseline does
not (`uc_award_carries_deductions`). This applies whether the dataset supplies
the deduction attributes or the model draws them. Before, a taper cut gave
some families a first award that a deduction drawn for the existing caseload
then took much of (#2753).

This is an assumption. The incidence, rates and types describe the existing
caseload's debts, and the model takes it that a family a reform brings onto
Universal Credit repays none of them from its new award. For an advance that is
a fair first-year view, because the advance is a loan the family receives
first. But third-party deductions (housing cost arrears, fuel and water among
others, [SI 2013/380 Schedule 6](https://www.legislation.gov.uk/uksi/2013/380/schedule/6))
and overpayment recovery apply to any claimant with those debts. The assumption
also holds in every year compared, so a family a 2027 reform brings on still
repays nothing from that award in 2030. It therefore slightly raises the cost of
reforms that widen Universal Credit.

A simulation is compared with its baseline where it may differ from it
(`Simulation.changed_from_baseline`):

- **Built with a reform.** Its baseline is the current-law simulation.
- **Changed after it was built,** by `apply_reform` or by a step that ends with
  `drop_computed_arrays`, as policyengine.py's simulation modifiers do. Its
  comparison starts from the current-law copy made when it was built.

`drop_computed_arrays` on a branch that shares its parent's tax-benefit system
leaves the branch compared only where its parent is, unless `apply_reform`
changed the branch. Formulas make such branches, for example to work out income
tax at a means test's adjusted inputs. In a run without a reform, an award that
only such a branch's other inputs create therefore carries deductions. To change
parameters on a branch and compare it, make it with
`get_branch(name, clone_system=True)` and call `drop_computed_arrays` on it after
the change.

In any other simulation every award carries deductions, so a plain current-law
run does not work out Universal Credit twice, in those branches either.

Once a comparison applies, it uses the household's present circumstances.
We compare entries with those on the same simulation when construction ended.
Later additions, replacements and deletions are replayed on a temporary copy
of current law. For example, changing age with `set_input` can restore debts
if the claimant now qualifies under current law. A benefit abolished by the
reform keeps its current-law treatment. If a scenario sets pay or a health
element during construction and a later edit changes only some rows, the
other rows keep their current-law values, including calculated amounts.
We calculate that award only for households with an award under the reform.

When measuring a marginal rate, we keep the debt decision for families with
an award before the pay step. For a family that first gets
an award during the step, we compare with current law at the stepped inputs.
This rule takes precedence even when the step starts from pay that already
includes a labour supply response.

For a labour supply response, we compare with current law at the pay and
hours before the model applied the response, including any earlier household
edits. Writing a pay array after a response makes every row an explicit
entry, including rows that repeat the model's response.
Selecting a subset of households keeps each family's own comparison.
Inputs set by a modifier after construction count as household entries.

## Validation against DWP deductions statistics

Enhanced FRS 2023/24 v1.40.3, against [DWP's Universal Credit deductions statistics](https://www.gov.uk/government/statistics/universal-credit-quarterly-statistics-29-april-2013-to-12-february-2026/universal-credit-deductions-statistics-march-2025-to-february-2026).

Shares below are of **all** UC households, not of those with deductions — the denominator both the model and DWP use.

| Statistic | Model | DWP published |
|---|---|---|
| Share of UC households with deductions | 47.0–47.1% | 46–47% |
| At-cap share of all UC households, 25% regime (2024) | 13.4% | 13–14% (Mar–May 2025) |
| At-cap share of all UC households, 15% regime (2025) | 26.4% | 21% (Jun 2025–Feb 2026) |
| Above-cap share of all UC households (last resort) | 1.8% | 2% |
| Mean monthly deduction, 25% regime | £66 | £67–68 |
| Mean monthly deduction, 15% regime | £50 | £51–54 |
| Mean annual gain, 25%→15% cap | £421 | £420 (gov.uk) |
| Households better off, 25%→15% cap | 1.01m | ~1.2m (gov.uk) |

The pre-Fair-Repayment-Rate pileup at the cap and both regimes' mean amounts reproduce without being separately fitted: the cap parameter generates them from the same latent distribution.

## Limitations

These bound what the module can support. They are stated rather than tuned away.

### Aggregates scale with the UC caseload

The model has 4.2m UC benefit units against roughly 7.2m administrative households, and correspondingly 1.9m deducting households and £1.2bn/year deducted against 3.3m and roughly £2.0bn/year in the administrative data. This is the model's UC take-up and calibration gap, not a deductions artefact — per-household statistics validate precisely because the gap divides out. It is tracked in [policyengine-uk-data#452](https://github.com/PolicyEngine/policyengine-uk-data/issues/452).

The practical consequence: **poverty headcounts and exchequer costs of a protected-floor or cap reform run low roughly in proportion to the caseload shortfall.** Analyses replicating published floor estimates (such as JRF's) should compare per-household gains and distributional shape, not totals.

### The at-cap share under the 15% regime runs high

The model puts 26.4% of UC households at the 15% cap against 21% observed. The latent-demand model holds demand fixed while real deductions attrit under a lower cap through affordability requests and composition drift.

This has a direction. Reforms that **lower** the cap further overstate the number of constrained households and so overstate the gains from later raising it. Reforms that **raise** the cap toward 25% sit inside the observed window and are on firmer ground.

### Only 2024 and 2025 are validated

The latent distribution is observed in 2025 and applied to all model years as a constancy assumption; published deductions statistics begin in March 2025. Simulations of years before 2021 apply a 2025-shaped demand distribution under the 40% and 30% caps then in force, which no published statistic can check. Treat pre-2024 deduction results as uncalibrated.

### The protected floor binds on last resort deductions

The `protected_floor` lever limits combined deductions and benefit cap reductions to (1 − floor) × the standard allowance. Where the current-law split already fits inside that allowance, nothing changes. Where it does not, deductions are met first from the protected award, up to the allowance, and the benefit cap reduction absorbs the rest. Both `uc_deductions` and `uc_benefit_cap_reduction_after_floor` come from one allocation (`_reduction_allocation.py`), so they agree by construction.

JRF specifies the combined limit, not a priority between the two: their [September 2026 briefing](https://www.jrf.org.uk/social-security/a-protected-minimum-floor-in-universal-credit-to-cut-deep-child-poverty) proposes that "the sum of the 'capped amount' and any debt deductions is limited to the difference between a household's standard allowance and the level of the protected minimum floor". Debt first is the modeling choice, for three reasons. Under the Fair Repayment Rate the 15% deductions cap equals the allowance an 85% floor leaves, so cappable deductions never breach the floor on their own, and the policy JRF builds on (extending the Fair Repayment Rate "to all deductions, including the benefit cap") leaves deductions where that rate puts them. JRF's own example (standard allowance £98 a week, a £15 deduction, an £80 cap reduction, total limited to £15) is consistent with it. And it does not depend on how heavily the household is capped: if the deduction were limited by the gross cap reduction, a household capped down to a few pence would have its deduction squeezed to almost nothing even though the floor then removes most of that cap. The award is the same under either priority; only the split differs.

Where deductions alone do exceed the allowance, the floor binds on the whole of `uc_deductions`, including the above-cap excess, which stands for last resort deductions for rent, service charge and fuel arrears and sits outside the deductions cap. Child maintenance may also exceed the 15% cap now, but the model has no separate amount for it. JRF's briefing does not say whether their floor exempts deductions that may exceed the cap — its worked example involves only cappable deductions and the benefit cap — so this is a modeling choice.

Both components report what the award actually loses, so `uc_deductions` and `uc_benefit_cap_reduction_after_floor` sum to the entitlement forgone, and the applied cap reduction never exceeds the award (a £1,000 cap reduction on a £500 award applies £500). `uc_benefit_cap_reduction`, the regulation 81 amount, itself stays gross. `benefit_cap_reduction` adds the applied amount, `uc_benefit_cap_reduction_after_floor`, to the Housing Benefit reduction, so under a floor reform it reports the cap reduction the floor leaves.

### Other assumptions

- Rate and type combination are drawn independently: DWP publishes no joint table. Type-abolition reforms split a household's rate by national mean amounts per type (£41 advance / £37 third party / £59 government).
- Deduction spells are annualised under the surveyed-status-as-full-year convention. Monthly means validate, so cross-sectional statistics are sound, but annual per-household gains are upper bounds for spell-limited types such as advance recovery (at most 24 months).
- The last resort band is top-coded at 25% in DWP tables; its 30% upper edge is a modeling assumption.
- Regional incidence factors derive from rounded constituency proportions across all 633 rows of DWP's Table 6.
- The rate distribution is national. Regional composition plausibly differs (more advances in high-incidence regions); the module assumes it does not.

## Reform levers

```python
# Return the cap to 25%:
{"gov.dwp.universal_credit.deductions.cap": {"2026-01-01.2030-12-31": 0.25}}

# Abolish government debt deductions only:
{
    "gov.dwp.universal_credit.deductions.abolish.government": {
        "2026-01-01.2030-12-31": True
    }
}

# JRF-style protected minimum floor at 85% of the standard allowance,
# binding on deductions and benefit cap reductions jointly:
{"gov.dwp.universal_credit.deductions.protected_floor": {"2026-01-01.2030-12-31": 0.85}}
```

A cap of 1 − *x* is equivalent to a protected minimum floor at *x* of the standard allowance for capped deduction types. The dedicated `protected_floor` lever additionally binds on benefit cap reductions, which is where most of JRF's post-Fair-Repayment-Rate effect comes from — and, because deductions are met first, where nearly all of the modeled effect lands.

## Where the assignment lives

Statutory parameters — the cap, the protected floor, the minimum payable penny, the abolition switches — live under `gov.dwp.universal_credit.deductions`. The calibrated distributions live under `gov.simulation.uc_deductions`: they describe the world, not the law.

The assignment formulas are an explicit fallback. The end state imputes `uc_latent_deduction_rate` and `uc_deduction_combination` at dataset build, at which point the model consumes them as plain inputs and the fallback retires; raw-FRS users keep working through the fallback until then. Assignment uses deterministic splitmix64 hashes of `benunit_id`, reproducible across runs and machines, and overridable by datasets or situations through `uc_deduction_random_draw` and `uc_deduction_type_random_draw`. Every simulation built from data gets the hashed draws, including a constituency or local authority filtered from the national data, and a benefit unit gets the same draw there as in the national run. Household situations get no deductions unless set explicitly.

`uc_has_deduction` decides which benefit units have deductions: a unit claiming Universal Credit, with an award left after the benefit cap that carries deductions (`uc_award_carries_deductions`), whose incidence draw falls below its region's incidence. The latent rate counts only for those units, whether the formula assigns it or a dataset or situation supplies it, so a supplied rate follows the same rule as the formula. A dataset that stores latent rates therefore needs the draws that assign them, and Microcosm stores both. On such a dataset, a reform that lowers incidence drops the stored rates of the units the flag no longer assigns. One that raises it flags more units, but the dataset stores no rate for them, so it adds no deductions. A unit that keeps the flag keeps its stored rate, while the formula rescales each draw by the new incidence, so stored rates don't cost an incidence reform in full. To give a household situation deductions, set `uc_has_deduction` to true with `uc_latent_deduction_rate` and `uc_deduction_combination`. Alternatively, supply the advance cash (`uc_advance_repayment_amount`) or the rate itself (`uc_deduction_rate`). Those two describe a known deduction, so they apply whatever the flag says.

A protected floor reform limits what the benefit cap and deductions together take to the floor allowance (`uc_maximum_reduction`), so a family that the cap takes to nil under current law can keep an award. The flag reads the award left after the cap as the floor limits it. Such a family can therefore have deductions, which the floor meets first, as for any other family. Under current law the floor is zero, and the flag reads the award left after the full cap.
