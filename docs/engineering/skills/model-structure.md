# UK Model Structure

Use this skill when adding or changing variables, parameters, reforms, enums,
program metadata, or model structure.

## Core Layout

- Parameters live under `policyengine_uk/parameters/`, usually organized by
  government department such as `gov/hmrc/`, `gov/dwp/`, or `gov/dfe/`.
- Variables live under `policyengine_uk/variables/`, following the same policy
  structure as parameters where practical.
- Policy YAML tests live under `policyengine_uk/tests/policy/`.
- Program coverage metadata lives in `policyengine_uk/programs.yaml`.

For government departments, use the correct department for the policy. For
devolved programs, use the appropriate devolved agency path, such as
`gov/social_security_scotland/`, `gov/revenue_scotland/`, `gov/senedd/`, or
`gov/welsh_revenue_authority/`.

## Variables And Parameters

- Match the variable file name to the class name, for example `pip_dl.py`
  defines `class pip_dl(Variable)`.
- Use vectorized formula helpers such as `where(...)`, `max_(...)`, and
  `min_(...)`; do not use Python scalar `if`, `max`, or `min` inside formulas.
- Use `np.ceil` and other NumPy functions where OpenFisca formulas need array
  behavior.
- Cite durable policy sources in `reference` fields when available.
- Parameter labels should be concise, use sentence case, and stay stable.
- Add or update focused tests alongside variables and parameters.

Use a concise noun phrase in sentence case for a parameter label. Capitalise
the first word, preserve capitals in programme proper names and acronyms, and
use lowercase for other ordinary words. For example, change `capital limit`
to `Capital limit`; retain `Universal Credit standard allowance`. Explain the
quantity's purpose and programme in its description. Follow the
[parameter description guide](../parameter-descriptions.md#labels-and-descriptions)
for wording examples, punctuation and the distinction between automatic checks
and semantic review.

## Keep Amounts Of Money Current

An amount of money under `parameters/gov` needs one of three things: a value for
the current tax year, uprating that applies this year, or a `held_flat` line in its metadata that says
why it stands still. The value in force this year has to be dated this year: one
from years ago doesn't count because a later change is also stated. The line can
sit on the parameter, on its scale, or on a node above it, where it covers
everything below. Write the reason, not just that it is held:

```yaml
metadata:
  unit: currency-GBP
  held_flat: The regulations fix the sum and provide for no annual rise.
```

For a rate that a later law replaced, write `ended` instead, and name the law:
`ended: Finance (No. 2) Act 2023 replaced this rate on 1 August 2023.`

`policyengine_uk/tests/test_money_parameters_kept_current.py` checks this. The
amounts that had none of the three on 24 December 2026 are listed by name in
`money_parameters_standing_still.yaml` beside it. Don't add names to that list;
take a name out when you fix its parameter. A line about an amount that the
government freezes for some years belongs on dated values instead, one for each
year of the freeze.

Each April, once the new amounts are in, set `CURRENT_TAX_YEAR` in the test to
the new year and deal with the amounts it then names. The test warns from 1 July
if nobody has, but the date never fails it.

## Program Registry

`policyengine_uk/programs.yaml` is the single source of truth for UK program
coverage metadata. It is served through the `/uk/metadata` API and consumed by
model coverage surfaces.

Every program entry includes:

- `id`
- `name`
- `full_name`
- `category`
- `agency`
- `status`
- `coverage`
- `verified_start_year`

Add `variable` and `parameter_prefix` when the program maps to those model
objects. Add `verified_end_year` when verified coverage has a defined end, and
use `notes` for a concise qualification that does not fit the structured fields.

Change `verified_start_year` or `verified_end_year` only after verifying that
parameters and tests cover the stated years. Current entries use the status
values `complete` and `partial`.

The registry also defines the budget totals `household_tax` and
`household_benefits`, and `policyengine_uk.programs.budget_programs()` serves
their terms to downstream code. The `Program registry` section of
`.github/CONTRIBUTING.md` defines the budget fields (`budget`, `group`,
`budget_dropped_when`, `budget_uprating`), the `budget_terms` section and
`budget_order`. Add or remove a term of either total in `programs.yaml`, never
in the formula modules.

## Refactoring Recovery Lessons

During the 2025-05-31 variable refactor recovery, a script that split
multi-variable Python files into single-variable files dropped classes when one
class had the same name as the original file. Recovery was made harder when enum
values were recreated from assumptions instead of source history.

When recovering or refactoring model code:

1. Check original code with `git show <commit>:path/to/file`.
2. Verify enum values exactly, including spelling, capitalization, and labels.
3. Use `.possible_values` to access enum values rather than importing enum
   classes directly when formula context expects possible values.
4. Test incrementally after each fix.
5. Document recovery steps when they affect durable model behavior.

Known enum recovery pitfalls included `TenureType`, `AccommodationType`,
`EducationType`, `FamilyType`, `EmploymentStatus`, `MinimumWageCategory`,
`CouncilTaxBand`, and `StatePensionType`. Treat enum labels as compatibility
surface, not cosmetic text.
