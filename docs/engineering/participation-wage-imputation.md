# Participation wage imputation

`policyengine_uk/dynamics/participation.py::impute_wages_for_nonworkers` estimates
annual employment income for a non-worker at the caller's assumed weekly hours
(default 18.8), using the requested year's annual earnings and annual hours of
observed workers. The result is zero for observed workers. This statistical
assumption does not activate participation responses in the model coordinator.

## Donor hierarchy

The hourly wage is a weighted median from the first usable tier:

1. The same model region, sex and five-year age band.
2. The same sex and five-year age band, pooled across regions.
3. The original same-sex ten-year band, clipped to 10 through 60.
4. All observed workers.

Five-year bands use actual age (for example 60–64 and 75–79 stay distinct). The two
fine tiers require at least five raw donors with finite positive hourly wages
and finite positive weights, and effective support of at least three:
`sum(w)**2 / sum(w**2)`. Weights are first divided by their maximum to avoid
numerical overflow or underflow and make this support check scale invariant.
Support terms are sorted and accurately summed so donor serialization cannot
change which tier qualifies. At the inclusive effective-support threshold of
three, an eight-ULP (float64 spacing) guard absorbs the few rounding steps in
normalization, products and division. At three this is about 3.6e-15; it does not
accept materially below-threshold cells. This numerical guard is separate from
the modelling cutoff.
These cutoffs are engineering defaults, not estimated optimal thresholds or
statutory quantities. Medians limit the influence of unusually low implied
hourly wages; the method does not draw random donors or impose a wage floor.

The legacy and overall tiers retain the existing weighted-median contract,
including the unweighted median for a nonempty zero-weight donor cell. Empty
cells fall back; an entirely empty usable worker population yields zero.
The working mask remains positive employment income and positive annual hours.
Missing age or unsupported fine conditioning falls back to coarser information.

Household `region` is mapped to each person before grouping. `UNKNOWN` bypasses
the regional tier. An omitted region in a public household simulation defaults
to `LONDON`; the imputer cannot distinguish that default from supplied London.
Callers must supply meaningful geography or explicitly use `UNKNOWN` when they
want to bypass the regional tier. No observed-geography provenance is inferred.

## Consumption and limits

The chosen hourly rate is multiplied by entrant weekly hours and
`WEEKS_IN_YEAR`. Gain-to-work calculations and the entry step consume this annual
amount. Earnings-quintile placement retains its existing full-time-equivalent
scaling and thresholds from observed workers. Actual worker earnings take
precedence; tied potential earnings stay together. The reform's imputed array
is still computed once and reused for gain-to-work, placement and entry.

This refinement can distinguish supported regional and age cells. It does not
force non-workers into every quintile or establish improved population accuracy.
No representative-data fit, transition-rate calibration, elasticity change or
new random stream is implied. Synthetic tests cover support, fallback, units,
record order, household-to-person mapping and the real consumer functions.
