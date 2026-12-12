# National Travel Survey surface-rail reference

The model exposes the Department for Transport's 2025 regional mean number of
surface-rail trips per resident per calendar year from
[NTS0318a](https://www.gov.uk/government/statistical-data-sets/nts03-modal-comparisons).
These are published regional reference statistics. They describe neither an
individual's actual journeys nor modelled travel behaviour.

## Outputs and coverage

All three outputs attach to each person through their household's existing
`country` and `region` values:

| Variable | Meaning |
| --- | --- |
| `nts_surface_rail_trips_reference_mean` | The 2025 regional annual trip mean. |
| `nts_surface_rail_reference_available` | Whether the country, region and calculation year have reference coverage. |
| `nts_surface_rail_reference_year` | `2025` when available; otherwise `0`. |

Coverage requires England and one of the nine English regions. A non-English
or unknown country remains unavailable even if the region defaults to London
or is entered inconsistently as London. An unknown or non-English region is
also unavailable. Use accurate geography inputs: existing model geography
defaults are not evidence of a person's residence.

Before 2025 the outputs are `0`, `false` and `0`. From 2025 onward they retain
the fixed, labelled 2025 benchmark; they do not uprate or estimate later-year
travel. Zero with false availability is a missing-coverage sentinel, not an
observed absence of travel. For example, an England/London person has a mean
of about 44.99445 in both 2025 and 2030, with reference year 2025.

The variables use annual definition periods and stock semantics. Asking for a
month retains the annual reference rate and its vintage, rather than dividing
the number of annual trips by twelve. On an existing simulation, calculate
these three variable names just as other Person outputs; consult availability
and reference year alongside the mean.

## Source and interpretation

The [original DfT workbook](https://assets.publishing.service.gov.uk/media/6a9eca63474b8101ece4642f/nts0318.ods)
was updated on 10 September 2026. The parameter table preserves the underlying
numeric values in `NTS0318a_trips`, cells `N249:N257`, rather than their rounded
display values. Column N is Surface Rail; column M is London Underground.
The separate `NTS0318b_stages` sheet measures stages, not trips. England
aggregate rows and other modes are not used.

| Region | 2025 surface-rail trips per resident |
| --- | --- |
| North East | 6.9479525413048799 |
| North West | 10.599598653380401 |
| Yorkshire and the Humber | 9.6956232893024694 |
| East Midlands | 7.3276326377587804 |
| West Midlands | 9.1165214068623808 |
| East of England | 20.0999836584005 |
| London | 44.9944542735428 |
| South East | 24.737731696413601 |
| South West | 7.5558288961235096 |

The NTS weights are designed for national analysis. DfT advises caution with
regional estimates and small samples. Most 2025 diaries were completed
digitally for the first time, a collection-method change associated with a
fall in recorded trips. This fixed reference does not infer trends across
that change.

The source workbook SHA-256 is
`d3bf69e2fd1daad9362caec754e239d12fa366d6b77767021c2d2849e42ed02e`.

This component does not populate observed bus journeys, monetary `rail_usage`,
fares, transport spending or subsidies. It does not impute individual travel
or add an income-decile relationship. The broader travel-imputation issue
remains open.
