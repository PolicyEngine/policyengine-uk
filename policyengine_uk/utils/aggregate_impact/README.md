# Aggregate impact report

This tool shows what a change does to national numbers. It runs the model on
the certified dataset for two checkouts (a pull request's base and its head)
and compares them. Each side runs every year from 2025-26 to 2031-32 as a full
microsimulation.

The report covers:
- receipts by tax head;
- spending and caseloads by benefit;
- poverty;
- inequality;
- deciles;
- the standard reform costings.

The `Aggregate impact` workflow (`.github/workflows/aggregate-impact.yaml`)
runs on relevant pull requests within the repository and keeps one comment
on the PR up to date. A draft has no report: marking it ready starts one. To
measure a draft, start the workflow by hand on its branch, with the main commit
that the branch contains as the base. The result is then in the run's summary,
not in a comment:

```bash
gh workflow run aggregate-impact.yaml --ref my-branch \
    -f base="$(git merge-base origin/main my-branch)"
```

## Data protection

The certified dataset is licensed survey microdata. Only aggregates may be
published. Never upload, attach, commit or share anything under `private/`,
and never put the dataset in a shared cache.

CI measures two parts, each in shares, one runner per share, and each
runner measures base and head together. Every reforms share measures every
year, so the records needed to protect small cells stay local.

- `model` shares run the counted-once check, each for every sixth component.
  The first also measures the yearly figures, matches households for deciles
  and deletes both `private/households.npz` files; the others write none.
  Each sends `base/result.json` and `head/result.json`, and the first also
  `deciles.json` (only the public rows and notes).
- `reforms` shares cost a fifth of the reforms each; the first also rebuilds
  the baseline. They keep baseline records in memory and write only
  `base/result.json` and `head/result.json`.
- `Aggregate impact` joins each side, compares the results and updates the PR
  comment. It needs no survey token. The report contains the two joined
  results, `comment.md` and `summary.json`.

A pull request that changes only files under `policyengine_uk/tests/`, other
than the dataset pin `certified_dataset.yaml`, starts no run.

`test_aggregate_impact_workflow.py` checks these limits.

Small cells (`privacy.py`):

- A figure from fewer than 10 records is published as suppressed.
- A total that holds one is rebuilt from its other components and marked †.
- Poverty, inequality and deciles are withheld while HBAI income holds one.
- A reform's figures for a year are withheld when they would come from a
  small cell. `withheld_because` names each condition that withheld them and
  the component or variable it holds for, never a count, and the comment
  lists them under the reform costings.

`privacy.py` also states the threat model.

## Running it

```bash
export HUGGING_FACE_TOKEN=...   # read access to policyengine-uk-data-private
uv run python -m policyengine_uk.utils.aggregate_impact measure --label head \
    --pin policyengine_uk/tests/certified_dataset.yaml --out out/head
# ... the same for a base checkout, into out/base, then:
uv run python -m policyengine_uk.utils.aggregate_impact compare \
    --base out/base --head out/head --markdown comment.md --summary summary.json
```

`measure` downloads the pinned file if it isn't cached, checks its SHA-256, and
writes `result.json` (figures, checks, provenance) and
`private/households.npz` (household detail for the decile comparison). If it crashes, it still writes a
`result.json` recording the crash, so the comparison can report it.

### Running in parts and shares

For each checkout, use the same measurement arguments on every runner,
including `--git-sha "$(git rev-parse HEAD)"`. Add `--part model` or
`--part reforms` and use separate output directories. Both parts load the
full reform definitions. Without `--part` the single run above is unchanged.

Add `--share K/N` to measure share K of N of a part (`measure.share_items`):

- `--part model --share K/N` checks every N-th of the partition's components
  from the K-th. The components that cost most sit together in the
  partition, so every N-th spreads them over the shares. Only share 1
  measures the yearly figures and writes household detail.
- `--part reforms --share K/N` costs the K-th of N runs of consecutive
  standard reforms. Only share 1 checks the rebuilt baseline.

A share of more than one leaves out the checks that read the whole part: the
counted-once checks, which reforms ran and whether the model stayed the same.
No part checks whether every figure is finite. `join` records them all, in
the order one whole measurement records them.

Run the first command on the model runner before deleting household detail.
Transfer only the files listed above. On the report runner, join both sides
before comparing them.

```bash
python -m aggregate_impact deciles --base model-1/base --head model-1/head --out model-1/deciles.json

for side in base head; do
    python -m aggregate_impact join --label "$side" \
        --model "model-1/$side" --model "model-2/$side" \
        --reforms "reforms-1/$side" --out "report/$side"
done
python -m aggregate_impact compare --base report/base --head report/head \
    --deciles model-1/deciles.json --markdown report/comment.md --summary report/summary.json
```

These commands assume the copied tool is on `PYTHONPATH` as `aggregate_impact`.
The join requires the same commit, verified dataset, tool, definitions,
partition, model fingerprint and installed packages. Yearly figures must
agree within a relative tolerance of 1e-9 and suppress the same years.
A failure in either copy of a check survives the join. Missing, duplicate,
crashed or inconsistent parts or shares produce a crash result for the
comparison. Each share records which items it measured, of which list, so
the join checks that the shares cover each component and reform exactly once.

The joined timings use the first model runner's yearly times, and the
counted-once and costing times summed over the shares. `timings.part_totals`
gives each part's time summed over its shares, and `timings.total` their
sum, which includes the repeated yearly work.

### Measuring an older checkout

To measure an older checkout with this version of the tool, copy this
directory under another name and run it in that checkout's environment, as CI
does. The tool imports only its own modules and `policyengine_uk`'s public
`Microsimulation`:

```bash
cp -R policyengine_uk/utils/aggregate_impact /tmp/tool/pe_uk_aggregate_impact
cd ../base-checkout && PYTHONPATH=/tmp/tool .venv/bin/python -m pe_uk_aggregate_impact measure ...
```

### Comparing two datasets on one model

A uk-data change is compared the other way round: one model, two datasets.
Measure each built file without a pin, with a copy of the tool, then compare
on the data axis:

```bash
cp -R policyengine_uk/utils/aggregate_impact /tmp/tool/pe_uk_aggregate_impact
PYTHONPATH=/tmp/tool uv run python -m pe_uk_aggregate_impact measure --label base \
    --dataset-file base/enhanced_frs_2024_25.h5 --dataset-label "main build" --out out/base
PYTHONPATH=/tmp/tool uv run python -m pe_uk_aggregate_impact measure --label head \
    --dataset-file head/enhanced_frs_2024_25.h5 --dataset-label "PR build" --out out/head
PYTHONPATH=/tmp/tool uv run python -m pe_uk_aggregate_impact compare --axis data \
    --base out/base --head out/head --markdown comment.md
```

Run from inside the package (`python -m policyengine_uk.utils.aggregate_impact`),
`measure` can't fingerprint the model's files before the package builds the
model, so the data axis refuses its results.

An unpinned file is identified by its SHA-256. The data axis fails unless
both sides ran the same policyengine-uk version and file fingerprint,
runtime, partition and metric definitions, so every move is the data's.
The caller's `git_sha` records provenance and need not match. It does not
match households across the two files: each side's own deciles are compared
instead.

For use from other code (qualification in policyengine.py), see `api.py`:
`compute_budget_metrics(sim, years=...)` returns a long-format report.

## What fails and what is flagged

The comparison **fails** in these cases:
- the head crashes;
- base and head ran on different dataset bytes;
- a figure is not finite;
- the head breaks a check that the base passes.

A check that fails on both sides is reported as pre-existing and does not
fail the job; `--strict` makes it fail. Moves above the thresholds in
`report_spec.yaml` are **flagged** for review, never failed, because intended
policy changes move numbers.

The checks are:
- **closure:** for each model total (`gov_tax`, `household_tax`,
  `pre_budget_change_household_tax`, `gov_spending`, `household_benefits`), the
  components in the model's own list are exactly the partition's heads and
  declared double counts;
- **identities**, checked household by household:
  - the heads and declared double counts add up to each total;
  - `gov_balance` equals `gov_tax` minus `gov_spending`;
  - household net income equals market income plus benefits, less taxes and
    pension contributions;
- **counted once:** each component is raised by £1 per unit, and every head
  of its totals is read household by household. Its own head must rise by
  exactly £1, no other tax head may move, no other benefit may rise (means
  tests may claw the rise back), and the model's own total must move by what
  its heads moved. A head that breaks one of these is measured again with
  every other head held at baseline, and fails only where it still breaks
  it; a response carried by another head (Incapacity Benefit lowers Carer's
  Allowance, which Universal Credit counts as income) is reported as
  mediated. A declared double count must still be contained in its head. The
  check records a NaN or infinite baseline value under a blocking `finite:`
  check (`finite:metrics` for a total or a double count) and continues
  judging readable households. It holds such a head by leaving it to its
  formula, and judges each household where the formula gives back the held
  value;
- **signs, bounds and finiteness**, and **determinism:** a rebuilt
  simulation reproduces the baseline exactly;
- **inert heads:** a head that is zero for every unit is a warning, unless the
  partition marks it `zero_at_baseline: expected`;
- **reform responsiveness:** each standard reform must move the variable it
  targets in the stated direction, by at least its stated minimum, in every
  year. Each minimum is a fifth of the reform's smallest yearly effect on the
  certified pair, rounded down to two significant figures (the basis is in
  `standard_reforms.yaml`). After a change that legitimately moves a reform's
  effect, measure the new pair and run
  `python -m policyengine_uk.utils.aggregate_impact calibrate <result.json>...`
  to get the new `smallest_effect` and `minimum`.

## The standard reforms

`standard_reforms.yaml` lists the reforms costed on each side: the eight
reform-cost fixtures, plus a 10% rise in the Universal Credit standard
allowance and a 10% rise in the State Pension. Each says what it must move
(`responds`). A reform that the model ignores, or that moves its target the
wrong way, fails `responsive:<id>` instead of passing as a small number.

A relative reform (`scale`) is built from each side's own baseline: every
listed parameter gets that model year's baseline value times the factor, for
each year of the horizon. Pass `--reforms` to cost a different file, or
`--no-reforms` to cost none.

## The fiscal partition

`policyengine_uk/data/fiscal_partition.yaml` divides each total into heads,
each measured by one variable. Its header defines the fields. Each side of a
comparison reads its own partition, so a change to the model's totals and the
matching change to the partition go in the same pull request.

When you add a component to one of the model's lists, add a head for it, or
the closure check fails. When the model stops counting something twice,
remove its `model_double_counts` entry and give it a head, or the
counted-once check fails as stale.

## Years

Model year 2026 is fiscal year 2026-27. Single-year datasets are projected
through 2032 (`extend_single_year_dataset`, since #2376), so every year of the
report's horizon, 2025-26 to 2031-32, is projected the same way.
