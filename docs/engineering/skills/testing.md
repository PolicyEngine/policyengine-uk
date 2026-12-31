# Testing

Use this skill whenever adding, moving, or reviewing tests.

## Test Layout

- Policy YAML tests live under `policyengine_uk/tests/policy/` and are run with
  `policyengine-core test`.
- Python tests live under `policyengine_uk/tests/`.
- Full microsimulation tests live under `policyengine_uk/tests/microsimulation/`
  and should use the `microsimulation` marker when they exercise expensive
  survey-wide behavior.

## Choosing The Right Test

- For a variable formula or parameter rule, prefer a small YAML policy test
  first.
- For Python helper behavior, routing logic, error handling, or regression tests
  that do not need the full dataset, use focused Python tests.
- For simulation behavior that depends on survey-wide data, add the smallest
  microsimulation test that proves the behavior and mark it appropriately.
- Avoid adding slow dataset-dependent tests when a stubbed or fixture-scale test
  proves the same contract.
- Do not use real network credentials, Hugging Face downloads, GCS downloads, or
  private H5 files in unit-style tests. Mock those seams or skip cleanly when the
  external artifact is unavailable.

## Recalculation Limits

`policyengine_uk/tests/test_recalculation_counts.py` counts the branches
(temporary copies of a simulation, in which formulas calculate part of the model
again) that a 2026 current-law run of thirteen described households makes, and
fails when any branch name is made more often than its number in
`RECALCULATION_LIMITS`. It counts because each branch costs time in every run
and branches made inside branches multiply, while a count, unlike a time, is the
same on every machine.

Each limit is for one branch name. The test also fails when a branch has a name
with no limit, and when a name with a limit is never made. It counts only what
its households need, so a new rule that calculates part of the model again needs
a household there that the rule applies to.

- **Raise a limit, or add one for a new name,** only when a rule cannot be worked
  out without the extra calculation, after looking for one it could share. Say
  why in the pull request.
- **Lower a limit** when a change makes fewer branches of that name.
- **Remove a limit** when the model no longer makes branches of that name.

## Microsimulation Data

Microsimulation tests run on one certified dataset, pinned by Hugging Face
commit and SHA-256 in `policyengine_uk/tests/certified_dataset.yaml`. With
`HUGGING_FACE_TOKEN` set, `conftest.py` selects that dataset and verifies its
bytes before the first data test runs. Without a token, data tests skip.

Set `POLICYENGINE_UK_REQUIRE_TEST_DATA=1` in jobs that must run the data tests.
Each data test then fails at setup when the dataset is unavailable, instead of
skipping, and runs only on the pinned dataset. Credential-free tests are
unaffected.

The reform fixtures in `microsimulation/reforms_config.yaml` record the dataset
they were computed on. When the pin moves, recompute them on the new dataset,
and add each new value under `receipts` rather than overwriting the old ones.

## Commands

Run lint and formatting before committing:

```bash
make format
```

Run all tests when the change has broad model risk:

```bash
make test
```

Run a focused Python test:

```bash
uv run pytest policyengine_uk/tests/path/to/test_file.py::test_name -v
```

Run a focused policy YAML test:

```bash
uv run policyengine-core test policyengine_uk/tests/policy/path/to/test.yaml -c policyengine_uk
```

Run microsimulation tests explicitly:

```bash
make test-microsimulation
```

When a command is not run, record why.

## How CI Runs The Tests

Pull requests and merge queue groups (`.github/workflows/pr_code_changes.yaml`),
pushes to `main` (`code_changes.yaml`, never cancelled, and skipped for a
commit the merge queue already tested) and releases (`versioning.yaml`) all run
the same suite,
`.github/workflows/test-suite.yaml`, in the locked environment
(`uv sync --frozen --extra dev`). Pull requests and `main` test the source
tree; a release tests the wheel it is about to publish, installed on its own.

The suite runs the YAML policy tests in one job and splits the Python tests
over 23 runners. Each runner runs one shard. The last three run the tests that
need the dataset, with `-n 1` instead of `-n 4`:

```bash
pytest policyengine_uk/tests -n 4 --dist worksteal --shard K/23 --dataset-shards 3 -o xfail_strict=true
```

`--shard K/N` and `--dataset-shards D` are defined in
`policyengine_uk/tests/conftest.py`. The last D shards (one without the option)
keep the tests with the `microsimulation` marker, which need the dataset. A
file's dataset tests stay together on one shard, and the longest file has the
first of these shards to itself. Every other shard keeps its share of
the remaining tests: the slowest are dealt out by the times in
`policyengine_uk/tests/shard_durations.toml`, and the rest go by a hash of their
node id. So every test is in exactly one shard, including a test added later.
Each shard records every test's outcome
with `.github/pytest_outcome_log.py`. The final job, `Test / Result`, runs
`.github/check_test_shards.py`. It fails unless every collected test ran in
exactly one shard and passed. The exceptions are outcomes accepted in
`.github/test_outcome_allowlist.toml`:

- A skip, an expected failure (`xfail`), an XPASS or a skipped module fails
  the job unless an allowlist entry covers it. A test that quietly stops
  running turns CI red. For example, when the dataset credentials are missing,
  the microsimulation tests are allowed to skip only in runs that have no
  credentials.
- `xfail` markers are strict. When the bug a marker pins is fixed, the test
  fails until you remove the marker and its allowlist entry.
- A new known bug pinned by a strict `xfail` needs an allowlist entry that
  names its issue. Keep entries narrow, and remove them when they are no
  longer needed; the check warns about entries that matched nothing.

To reproduce CI's check locally on the whole suite, run `make test-ci`.

- To rerun what one CI shard ran, pass `--shard K/23 --dataset-shards 3`, with
  `-n 1` for shards 21 to 23 and `-n 4` for the others. Without
  `--dataset-shards 3`, a shard holds other tests than on CI.
- To make CI faster, add a shard to the `shard` matrix in `test-suite.yaml`, and
  update the counts in `test_ci_runner_variables.py` and
  `test_ci_test_shards.py`.
- Do not split tests by file or directory in a workflow: a test outside the
  listed paths would silently not run.
