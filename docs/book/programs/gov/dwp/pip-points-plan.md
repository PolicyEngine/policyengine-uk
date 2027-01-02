# PIP point system

PolicyEngine UK sets the PIP daily living and mobility **award** in
`pip_dl_category` and `pip_m_category` (each `STANDARD | ENHANCED | NONE`)
and multiplies by the published weekly rate. An award can come from:

1. a category given as an input
2. total points given as an input (`pip_dl_points`, `pip_m_points`)
3. activity points entered as numbers (`pip_dl_activity_points`,
   `pip_m_activity_points`) or
4. the descriptor that applies to the person for each of the twelve
   activities in Schedule 1 to [SI 2013/377][si-377].

Points are compared with the 8- and 12-point thresholds. The survey data has
no descriptors, so the descriptor inputs are for the household calculator.
[#1069](https://github.com/PolicyEngine/policyengine-uk/issues/1069) tracks
the work.

## When the award changes

In Northern Ireland, points and descriptors give no PIP before
[20 June 2016](https://www.legislation.gov.uk/nisr/2016/215/article/3).
The model pays 41 complete weeks in 2016–17. Entered payments and
standard or enhanced categories take precedence for that year.

From age 65 or State Pension age, whichever comes later, a new assessment
cannot increase a previous standard mobility award or add mobility to a
daily living award alone.
The model uses each person's earlier categories and assessments. With no
earlier evidence it uses the current assessment. A lower score can reduce
or end an award. Enter the actual category for a pending pre-pension claim
or other exception. The model cannot establish when a claim was made,
the exact date an award ended or whether conditions are related. It links
a previous mobility award if the first assessment ending it was in the
year before the new assessment.
See [PIP regulations 25–27](https://www.legislation.gov.uk/uksi/2013/377/part/6)
and [ADP regulation 25](https://www.legislation.gov.uk/ssi/2022/54/regulation/25).

## Entering descriptors

Each activity has one input, which takes the letter of a Schedule 1
descriptor (`A`, `B` and so on) or `NOT_GIVEN`, the default:

| Activity | Input | Points for descriptors a, b, c ... |
|---|---|---|
| Preparing food | `pip_dl_preparing_food` | 0, 2, 2, 2, 4, 8 |
| Taking nutrition | `pip_dl_taking_nutrition` | 0, 2, 2, 4, 6, 10 |
| Managing therapy or monitoring a health condition | `pip_dl_managing_therapy` | 0, 1, 2, 4, 6, 8 |
| Washing and bathing | `pip_dl_washing_and_bathing` | 0, 2, 2, 2, 3, 4, 8 |
| Managing toilet needs or incontinence | `pip_dl_managing_toilet_needs` | 0, 2, 2, 4, 6, 8 |
| Dressing and undressing | `pip_dl_dressing_and_undressing` | 0, 2, 2, 2, 4, 8 |
| Communicating verbally | `pip_dl_communicating_verbally` | 0, 2, 4, 8, 12 |
| Reading and understanding signs, symbols and words | `pip_dl_reading_and_understanding` | 0, 2, 2, 4, 8 |
| Engaging with other people face to face | `pip_dl_engaging_with_people` | 0, 2, 4, 8 |
| Making budgeting decisions | `pip_dl_making_budgeting_decisions` | 0, 2, 4, 6 |
| Planning and following journeys | `pip_m_planning_and_following_journeys` | 0, 4, 8, 10, 10, 12 |
| Moving around | `pip_m_moving_around` | 0, 4, 8, 10, 12, 12 |

[Regulation 7](https://www.legislation.gov.uk/uksi/2013/377/regulation/7)
says which descriptor applies, and the user enters that one:

- the descriptor met on over half the days of the required period or, if
  there are several, the one that scores the most points;
- if none is, but descriptors that score points together cover over half the
  days, the one met on the most days (on a tie, the one that scores the most).

The model has no PIP rates before April 2015, so enter descriptors for 2015
or later years.

The model doesn't work out the days. Nor does it re-rank descriptors under a
reform: if a change in points would make another descriptor the highest, the
user has to enter that one.

`pip_dl_activity_points` and `pip_m_activity_points` add up the points, which
are parameters in `gov.dwp.pip.{daily_living,mobility}.descriptor_points`:

- An activity with no descriptor scores nothing. A person with neither a
  descriptor for any activity of a component nor activity points entered for it
  has -1 there: not assessed.
- You can also enter these points yourself. They then stand in place of the
  person's descriptors for that and earlier years.
- For a person with descriptors or activity points, the latest year with an
  entry of any kind decides. Within a year, a category of standard or enhanced
  comes first, then total points, then activity points entered, then
  descriptors.
- Each of these entries carries forward to later years until the person has one
  for a later year.
- A category given for one person in a year is stored for everyone in the
  household, with NONE for anyone not given one. The award goes by the person's
  own entries. For a person who has a descriptor or
  activity points for that or an earlier year, an entered NONE also counts as not
  given, and their own latest evidence decides the award. To say that such a person has no
  award, enter total points of 0 for the year, and no standard or enhanced
  category for the same year, which would come first. This goes component by
  component: mobility descriptors do nothing for daily living.
- `pip_dl_category` and `pip_m_category` still read back as NONE for that
  person in a year with a category input. In the same way
  `pip_dl_activity_points` and `pip_m_activity_points` read back as -1 for a
  person left out in a year when they are entered for someone else. `pip_dl`,
  `pip_m`, `adp_daily_living` and `adp_mobility` hold the award.
- A category given for someone else leaves a person's own total points and
  earlier category alone. A dataset column covers everyone, so a NONE in it
  counts as entered.
- A descriptor carries forward to later years until the person has a new one
  for that activity. So a new descriptor for one activity is added to the latest
  ones for the others, also where a total, a category or activity points for a
  year in between had replaced them. The descriptor inputs themselves read
  `NOT_GIVEN` in a year without an entry; the points and the award go on.
- An amount can be entered too, as `pip_dl` or `pip_m`. As with any amount that
  the model works out, one entered for one person is stored as £0 for everyone
  else that year. Enter amounts for everyone or for nobody.

### Adult Disability Payment

Schedule 1 to [SSI 2022/54](https://www.legislation.gov.uk/ssi/2022/54/schedule/1)
gives Scotland's Adult Disability Payment the same activities, descriptor
letters and points, with small differences in wording. The same inputs
therefore serve both. For Adult Disability Payment the user applies
[regulation 10](https://www.legislation.gov.uk/ssi/2022/54/regulation/10) of
SSI 2022/54 instead of regulation 7. It ranks descriptors in the same way, but
has its own test for whether a descriptor is met on a day and its own required
period, so the descriptor that applies can differ.

A person whose award uses the Scottish schedule (`uses_adp`) is scored on
`gov.social_security_scotland.adult_disability_payment.{daily_living,mobility}.descriptor_points`,
so a reform to PIP's points leaves their award alone. The inputs
`adp_daily_living_category` and `adp_mobility_category` follow the rules above
for a person with descriptors or activity points, and come before a PIP category
for the same year. For anyone else they come before a PIP category, whatever
the year, and before total points for the same or an earlier year. Total points
for a later year replace them, so 0 points end the award. An entered `NONE`
stays in place against points for a year after the person reached age 65 or State
Pension age, whichever is later, because a first claim isn't possible from then on
([regulation 22](https://www.legislation.gov.uk/ssi/2022/54/regulation/22)).

```{admonition} Status, December 2026
A first step merged on 21 October 2026 as
[#1661](https://github.com/PolicyEngine/policyengine-uk/pull/1661): total
points inputs (`pip_dl_points`, `pip_m_points`) and the 8- and 12-point
thresholds under `gov.dwp.pip.{daily_living,mobility}.points_thresholds`.
The category is derived from points only when no category is given for the
person for the year. Otherwise the person's
latest assessed points (not -1) for that year or an earlier one set the
category, except that
a category given for an earlier year carries forward unless those points are
for a later year than it; with neither, the category is NONE
(`policyengine_uk/utils/pip.py`). In December 2026 the descriptor inputs above
were added. They follow the same rule: a person's latest points decide,
whether from a total, from descriptors or from activity points. A NONE category
entered for a person hides their total points if they have no descriptors or
activity points
for that component.

Since [microcosm #1550](https://github.com/PolicyEngine/microcosm/pull/1550)
(merged 10 November 2026), a late stage of Microcosm UK's build draws each
recipient's daily-living and mobility points within their stored award, by
age group, from DWP's Pathways to Work evidence pack (chapter 2, Tables 2.9
and 2.10), and the built dataset carries the points instead of the
categories. With the thresholds unchanged, the categories the model derives
from those points equal the stored awards for every recipient. A reform to
the thresholds moves people in microsimulation on a Microcosm UK dataset
built from #1550 on. On an earlier build, the stored categories carried into
every projected year, so the reform moved no one.

The Enhanced FRS from policyengine-uk-data still stores categories. Its
companion PR,
[policyengine-uk-data #408](https://github.com/PolicyEngine/policyengine-uk-data/pull/408)
(points imputed from the observed categories), was closed in June 2026
in the uk-data archive clean-up.
```

## What PIP scoring actually is

The Personal Independence Payment is awarded on a **points-based**
assessment defined in Schedule 1 to [SI 2013/377][si-377] (the Social
Security (Personal Independence Payment) Regulations 2013):

- **Part 2: Daily living activities**: ten activities (preparing food,
  taking nutrition, managing therapy, washing and bathing, managing
  toilet needs, dressing and undressing, communicating verbally,
  reading and understanding signs, symbols and words, engaging with other
  people face-to-face, making budgeting decisions). Each activity has
  a set of descriptors with point values from 0 up to 12; the top
  value varies by activity.
- **Part 3: Mobility activities**: two activities (planning and
  following a journey, moving around), each with descriptors worth up
  to 12 points.

The award rule:

| Total points (per component) | Award |
|-----------------------------|-------|
| 0–7 | None |
| 8–11 | Standard rate |
| 12+ | Enhanced rate |

Daily living and mobility are scored independently, so a claimant can be
on standard daily-living and enhanced mobility, or any other
combination.

## Why categories are enough for most microsimulation

For population-aggregate simulation, the categorical bands are
sufficient because:

- the FRS doesn't capture activity-level point scores at all,
- DWP's regular PIP statistics report the caseload by award level
  (standard / enhanced) rather than activity scores; per-activity figures
  appear only in one-off publications such as the evidence-pack tables
  cited under "Descriptors in the data" below,
- the data (both Microcosm UK, the certified default since October 2026,
  and the Enhanced FRS from policyengine-uk-data, which it replaced) sets
  each recipient's award by comparing the weekly PIP daily-living and
  mobility amounts respondents report in the FRS with the standard and
  enhanced rates. The Enhanced FRS stores the award as `pip_dl_category` and
  `pip_m_category`; a Microcosm UK build from microcosm #1550 on stores
  points drawn within it (see the status note above).

So for headline distributional and fiscal analysis the stored awards are
correct.

## Where the point system would matter

Three kinds of analysis where category inputs fall short:

1. **Activity-level descriptor reform**: a reform to a descriptor's points
   can change the award of a person given descriptors, but moves no one on
   survey data. A new rule about the activities needs its own code. For
   example, the April 2024 green paper consulted on changing the descriptors, and the March 2025 *Pathways to
   Work* green paper proposed requiring at least four points in one
   daily-living activity for the daily-living component. The government
   withdrew the four-point change in July 2025, pending a review of the
   PIP assessment. The model has no four-point rule.
2. **Threshold reform**: changing the band thresholds (for example raising
   the standard-rate floor from 8 to 10 points). The model reads the
   thresholds from parameters, so a reform to them applies to any household
   given points, in the calculator or on a Microcosm UK dataset built from
   microcosm #1550 on. The Enhanced FRS gives categories, so on it the
   reform moves no one.
3. **Targeted analysis by descriptor**: distributional questions like
   "how does the enhanced cohort split between mobility activities" need
   the underlying activity scores.

## Remaining work

### Descriptors in the data

- The FRS provides PIP payment amounts but not descriptor selections.
  The data (Microcosm UK, as the replacement dataset) would need to
  impute descriptor selections per claimant that are consistent with the observed band. The plausible
  approach is to draw descriptor combinations whose total falls in the
  observed band, weighted by the point-score distributions for
  each daily-living activity that DWP published in the
  [Pathways to Work evidence pack](https://www.gov.uk/government/consultations/pathways-to-work-reforming-benefits-and-support-to-get-britain-working-green-paper/pathways-to-work-evidence-pack-chapter-2-reforming-the-structure)
  (chapter 2, Tables 2.27 and 2.28: working-age, normal-rules claimants
  awarded the daily living component in England, Wales and abroad, January
  2025 caseload; the pack has no per-activity mobility table).
- Only this would make descriptor reforms work in microsimulation. In the
  household calculator, users can enter the descriptors.

## Open questions

- DWP's PIP review process distinguishes "ongoing" vs "fixed-term"
  awards. Should the model expose the award duration, or treat all
  current awards as ongoing? (Current model assumes ongoing.)
- The outcome of the PIP assessment review may change descriptors or
  the scoring rule. A change in a descriptor's points is a parameter
  edit; a new descriptor or activity needs a change to the inputs too.

## References

- [The Social Security (Personal Independence Payment) Regulations 2013 (SI 2013/377)][si-377]: Schedule 1, Parts 2 and 3 define the point system.
- DWP, [Personal Independence Payment: Assessment guide][assess-guide].
- DWP, [PIP statistics](https://www.gov.uk/government/collections/personal-independence-payment-statistics): caseload by component and band.
- DWP, [Modernising support for independent living: the health and disability green paper (April 2024)][green-paper]: proposals on the descriptors.
- DWP, [Pathways to Work: Reforming Benefits and Support to Get Britain Working (March 2025)](https://www.gov.uk/government/consultations/pathways-to-work-reforming-benefits-and-support-to-get-britain-working-green-paper): the four-point proposal.
- Issue: [#1069](https://github.com/PolicyEngine/policyengine-uk/issues/1069).
- Model: `pip_dl_category`, `pip_m_category`, `pip_dl_points`, `pip_m_points`, `pip_dl_activity_points`, `pip_m_activity_points`, `pip_dl`, `pip_m`, the descriptor inputs above, and the thresholds under `gov.dwp.pip.{daily_living,mobility}.points_thresholds`.

[si-377]: https://www.legislation.gov.uk/uksi/2013/377
[assess-guide]: https://www.gov.uk/government/publications/personal-independence-payment-assessment-guide-for-assessment-providers
[green-paper]: https://www.gov.uk/government/consultations/modernising-support-for-independent-living-the-health-and-disability-green-paper
