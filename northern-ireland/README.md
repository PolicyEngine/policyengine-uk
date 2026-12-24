# Northern Ireland: which file answers what

File names are the legislation.gov.uk path with dashes, then `@date` (in force that day) or `@made`. Dates in between with the same text are in `law/INDEX.tsv`.

## Domestic rates
- **How the bill works.** `nisi-1977-2157-article-6` (regional rate plus district rate), `-9`, `-17`, `-18`, `-25A` (empty homes), `-39` and `-schedule-12` (capital value).
- **Domestic regional rate, pence per pound of capital value.** 2015-16 0.4042 (`nisr-2015-75`), 2016-17 0.4111 (`nisr-2016-16`), 2017-18 0.4177 (`ukpga-2017-24`), 2018-19 0.4365 (`ukpga-2018-6`), 2019-20 0.4574 (`ukpga-2019-13`), the same in 2020-21 (`nisr-2020-59`), 2021-22 (`nisr-2021-110`) and 2022-23 (`nisr-2022-50`), 2023-24 0.4848 (`uksi-2023-198`), 2024-25 0.5042 (`nisr-2024-28`), 2025-26 0.5294 (`nisr-2025-27`), 2026-27 0.5559 (`nisr-2026-19`).
- **Capital value cap.** `nisr-2007-184`: £500,000 from April 2007, £400,000 from 1 April 2009 (`nisr-2009-77`). Social housing uses its own value instead (`nisr-2007-86`, article 23A).
- **Disabled Person's Allowance.** `nisi-1977-2157-article-31A`: 25% off for homes with a facility or wheelchair space that a disabled resident needs.
- **Lone Pensioner Allowance.** `nisr-2008-124`: 20% off at 70 or over, living alone (live-in carers are ignored), worked out after Housing Benefit and rate relief.
- **Help on low income.** Housing Benefit for rates: `nisr-2006-405-regulation-12` and `-69` (20% taper), and `nisr-2006-406` for pension age. Low-income rate relief on top: `nisr-2007-204` and `nisr-2007-203` (12% in the formula). Rate Relief for people on Universal Credit: `nisr-2017-184`, reg 10: full eligible rates less 15% of income above the Universal Credit maximum amount.

## Benefit cap
- Starts 31 May 2016 in Housing Benefit at £350 a week (single) and £500 (others): `nisr-2016-55`. Cut on 7 November 2016 to £13,400 and £20,000 a year: `nisr-2016-375`, `nisr-2016-374`. Raised to £14,753 and £22,020 from April 2023: `nisr-2023-42`, made again by `nisr-2023-147` and `nisr-2024-58`.
- In Universal Credit: `nisr-2016-216-part-7`. Earnings exception: 16 hours a week at the national living wage, `-regulation-82`. In both benefits the higher limit is for couples and for people with children (`single claimant` in `nisr-2006-405-regulation-2`; reg 80A in part 7).

## Universal Credit's start
- 27 September 2017, in listed postcodes only: `nisr-2017-190`. Later areas: `nisr-2017-216`, `nisr-2018-1`, `nisr-2018-97`, `nisr-2018-138` (to December 2018). Mixed-age couples from 15 May 2019: `nisr-2019-4`.

## Welfare supplementary payments
- **Benefit cap.** `nisr-2016-178@made`, from 31 May 2016, for people with children: the cut in Housing Benefit, fixed at its first amount. Reset for the lower cap on 7 November 2016: `nisr-2016-389`.
- **Bedroom tax.** Housing Benefit: `nisr-2017-35`, from 20 February 2017. Universal Credit: `nisr-2025-58`, from March 2025. Powers: `nisi-2015-2006-article-137` and `-137A`.
- **Lost disability benefits, carer payments and premiums.** `nisr-2016-250`, `-253`, `-254`.
- **End dates.** 31 March 2020 as made, 2025 by `nisr-2022-25`, 31 March 2028 by `nisr-2025-59`. The 2022 Act (`nia-2022-22`) removed the end date for bedroom-tax payments. Tax: `uksi-2017-338`.

## Missing or to watch
- **District rates.** The eleven councils set them each year and no legislation prints them. The Department of Finance's site has the tables; we may not copy it. The model holds one set, dated 2022, which must include 2022-23's 0.4574 regional rate.
- `nisr-2022-25` leaves out the time from 31 March 2020 to the day it was made, and `nia-2022-22` rules out bedroom-tax payments under it from 31 March 2020 to April 2022. These texts don't say what was paid in that time or under what power.
- `nisr/2016/389` has no revised text. nidirect and communities-ni pages are not here. The first areas for Universal Credit are in a Department list, not in the order.
- **The model has no Northern Ireland dates for the cap.** `gov/dwp/benefit_cap.yaml` starts on 7 November 2016 for everyone, so the first Northern Ireland cap (31 May to 6 November 2016) is missing. No parameter or formula mentions 27 September 2017.
- We couldn't read issues #3294 to #3297 (no GitHub calls), so nothing here was checked against their wording.
